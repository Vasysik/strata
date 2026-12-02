#!/usr/bin/env python3
"""Exact development-only road surfaces, parcel contact geometry and rail conflicts.

Consumes pinned A04 city + A03 natural C1 pages, never generates heights, moves
a lot, modifies terrain, or treats a candidate as an official WorldId.
"""
import csv
import hashlib
import io
import json
import math
import struct
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CITY_ZIP = "43bf8d02e023dd7c287368e219fc64df4343b29060735df3983ae41acd9a2a77"
RUNTIME_ZIP = "ec820a1597d852de4be6ca26aa376c034f0cc35a7aab00d49cf2ea2d443f17d2"
CITY_SHA = "94f0f42761ae6a3e0b3b259f5785c41c80789dd6f20210d68532fe1655dc994c"
CAT_SHA = "36185274197400813378bbf606a11481c72713a43e343abbf6b59f33bb1ab653"
STEP = 1000
TILE = 1057


def sha(b):
    return hashlib.sha256(b).hexdigest()


def dump(path, data):
    path.write_text(json.dumps(data, sort_keys=True, separators=(",", ":"))+"\n")


def ceildiv(a,b):
    return -(-a//b)


def area2(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])


def contains(rect,p):
    return rect[0]<=p[0]<=rect[2] and rect[1]<=p[1]<=rect[3]


def bounds(a,b,half=0):
    assert a!=b and (a[0]==b[0] or a[1]==b[1])
    return (a[0]-half,min(a[1],b[1]),a[0]+half,max(a[1],b[1])) if a[0]==b[0] else (min(a[0],b[0]),a[1]-half,max(a[0],b[0]),a[1]+half)


def clip_segment(a,b,rect):
    """Axis-aligned closed intersection, including touch and overlap."""
    assert a!=b and (a[0]==b[0] or a[1]==b[1])
    axis=1 if a[0]==b[0] else 0
    other=1-axis
    if not rect[other]<=a[other]<=rect[other+2]:
        return None
    lo=max(min(a[axis],b[axis]),rect[axis])
    hi=min(max(a[axis],b[axis]),rect[axis+2])
    if lo>hi:
        return None
    return [[a[0],v] if axis else [v,a[1]] for v in (lo,hi)]


def intersect(a,b,c,d):
    q=clip_segment(c,d,bounds(a,b))
    if q is None:
        return None
    if q[0]!=q[1]:
        return "overlap",q
    return ("touch" if q[0] in [list(a),list(b),list(c),list(d)] else "cross"),q


def clip_diag(poly,diag,side):
    """Clip an integer rectangle by one source C1 diagonal, exactly."""
    result=[]
    prev=poly[-1]
    fp=side*(prev[0]+prev[1]-diag)
    for cur in poly:
        fc=side*(cur[0]+cur[1]-diag)
        if (fp<0<fc) or (fc<0<fp):
            den=fp-fc
            xn=cur[0]*fp-prev[0]*fc
            zn=cur[1]*fp-prev[1]*fc
            assert xn%den==0 and zn%den==0
            result.append((xn//den,zn//den))
        if fc>=0:
            result.append(cur)
        prev,fp=cur,fc
    return result


class Natural:
    def __init__(self,archive):
        assert sha(archive.read_bytes())==RUNTIME_ZIP
        self.grid={}
        self.hashes={}
        with zipfile.ZipFile(archive) as z:
            receipt=json.loads(z.read("SHA256SUMS.json"))
            assert len(receipt)==277 and set(z.namelist())==set(receipt)|{"SHA256SUMS.json"}
            assert all(sha(z.read(n))==h for n,h in receipt.items())
            raw=z.read("catalog.json")
            assert sha(raw)==CAT_SHA
            cat=json.loads(raw)
            assert cat["world"]==WORLD and cat["epoch"]==6 and cat["bounds"]==[-40,0,40,40]
            assert sha(b"STRATA/world/C1\0"+z.read("manifest.bin"))==WORLD
            expected={(l,x,y):h for l,x,y,h,_ in cat["tiles"]}
            assert len(expected)==6400
            for l,px,pz,n,h in cat["pages"]:
                if l!=0:
                    continue
                page=z.read(f"pages/{l}_{px}_{pz}.bin")
                assert len(page)==n==25*TILE and sha(b"STRATA/a03-page/C1\0"+page)==h
                for i in range(25):
                    b=page[i*TILE:(i+1)*TILE]
                    x,y=px*5+i%5,pz*5+i//5
                    k=(x,y)
                    h=sha(b"STRATA/record/C1\0\x0a\0"+b)
                    assert b[:2]==b"\x01\0" and b[2:34].hex()==WORLD
                    assert struct.unpack_from("<qqIB",b,34)==(x,y,6,0)
                    assert struct.unpack_from("<qqqII",b,55)==(x*10000,0,y*10000,1000,121)
                    assert h==expected[0,x,y] and k not in self.hashes
                    self.hashes[k]=h
                    for j,v in enumerate(struct.unpack_from("<121q",b,87)):
                        pt=(x*10000+j%11*1000,y*10000+j//11*1000)
                        assert self.grid.setdefault(pt,v)==v
            self.city=z.read("city-support/city.json")
        assert len(self.hashes)==3200 and len(self.grid)==321201
        assert sha(self.city)==CITY_SHA

    def numerator(self,x,z):
        """Exact height in 1/1000 cm; C1 path projection floors to cm."""
        a,b=x//STEP*STEP,z//STEP*STEP
        u,v=x-a,z-b
        A,B,C,D=(self.grid[p] for p in ((a,b),(a+STEP,b),(a,b+STEP),(a+STEP,b+STEP)))
        if u+v<=STEP:
            return A*(STEP-u-v)+B*u+C*v
        return B*(STEP-v)+C*(STEP-u)+D*(u+v-STEP)

    def point(self,p):
        x,z=p
        return [x,self.numerator(x,z)//STEP,z]

    def mesh(self,rects,extra=()):
        """Union of rectangles clipped to source triangles.

        Global partition lines at all boundaries/required vertices prevent
        T-junctions at adjoining rectangles and C1 cells. Triangles keep the
        exact original surface plane; not independent collision geometry.
        """
        xs=sorted({v for r in rects.values() for v in (r[0],r[2])}|{p[0] for p in extra})
        zs=sorted({v for r in rects.values() for v in (r[1],r[3])}|{p[1] for p in extra})
        cells=defaultdict(list)
        for key,r in sorted(rects.items()):
            assert r[0]<r[2] and r[1]<r[3]
            for x in range(r[0]//STEP*STEP,ceildiv(r[2],STEP)*STEP,STEP):
                for z in range(r[1]//STEP*STEP,ceildiv(r[3],STEP)*STEP,STEP):
                    cells[x,z].append((key,r))
        vertices=[]; index={}; faces=[]; refs=set(); by_owner=defaultdict(list); total_area=0
        def vertex(p):
            if p not in index:
                index[p]=len(vertices)
                vertices.append([p[0],self.numerator(*p),p[1]])
            return index[p]
        for (x,z),active in sorted(cells.items()):
            xx=[x]+[v for v in xs if x<v<x+STEP]+[x+STEP]
            zz=[z]+[v for v in zs if z<v<z+STEP]+[z+STEP]
            source=self.hashes[x//10000,z//10000]
            for a,b in zip(xx,xx[1:]):
                for c,d in zip(zz,zz[1:]):
                    owners=[key for key,r in active if r[0]<=a and b<=r[2] and r[1]<=c and d<=r[3]]
                    if not owners:
                        continue
                    total_area+=2*(b-a)*(d-c)
                    poly=[(a,c),(a,d),(b,d),(b,c)]  # upward winding
                    for half,side in enumerate((-1,1)):
                        q=clip_diag(poly,x+z+STEP,side)
                        for i in range(1,len(q)-1):
                            tri=[q[0],q[i],q[i+1]]
                            ar=area2(*tri)
                            if ar==0:
                                continue
                            assert ar<0
                            face=len(faces)
                            faces.append({"v":[vertex(p) for p in tri],"tile_hash":source,"cell_cm":[x,z],"half":half,"owners":owners})
                            refs.add(source)
                            for key in owners:
                                by_owner[key].append(face)
        actual=0; edges=Counter(); unique=set()
        for f in faces:
            a,b,c=f["v"]
            assert len({a,b,c})==3
            k=tuple(sorted((a,b,c)))
            assert k not in unique
            unique.add(k)
            pp=[(vertices[i][0],vertices[i][2]) for i in (a,b,c)]
            actual-=area2(*pp)
            for u,v in ((a,b),(b,c),(c,a)):
                edges[tuple(sorted((u,v)))]+=1
            x,z=f["cell_cm"]
            assert all(x<=u<=x+STEP and z<=v<=z+STEP and (u+v<=x+z+STEP if f["half"]==0 else u+v>=x+z+STEP) for u,v in pp)
        assert actual==total_area and all(n in (1,2) for n in edges.values())
        return {"vertices_x_y1000_z_cm":vertices,"faces":faces,"faces_by_owner":dict(by_owner),"source_tile_hashes":sorted(refs),"area_cm2":actual//2},index

    def path(self,points):
        assert len(points)>=2
        for x,y,z in points:
            assert self.numerator(x,z)//STEP==y
        slope=0
        for a,b in zip(points,points[1:]):
            dx,dz=abs(a[0]-b[0]),abs(a[2]-b[2])
            run=dx+dz
            assert run>0 and (dx==0 or dz==0)
            slope=max(slope,ceildiv(abs(self.numerator(a[0],a[2])-self.numerator(b[0],b[2])),run))
        return slope


def read_city(path,natural):
    assert sha(path.read_bytes())==CITY_ZIP
    with zipfile.ZipFile(path) as z:
        receipt={line.split()[1].removeprefix("./"):line.split()[0] for line in z.read("SHA256SUMS").decode().splitlines()}
        assert len(receipt)==15 and all(sha(z.read(n))==h for n,h in receipt.items())
        assert z.read("forward.tsv")==z.read("reverse.tsv")
        assert z.read("strict-status.tsv")==b"history_fmt\t0\nadapter_fmt\t0\n"
        raw=z.read("city.json")
        assert raw==natural.city and sha(raw)==CITY_SHA
    d=json.loads(raw)
    assert d["canonical_world"] is False and d["source_world"]==WORLD
    return d


def generate(city,natural,out,reverse=False):
    towns=city["frames"][-1]["towns"]
    assert city["frames"][-1]["epoch"]==6
    roads={r["id"]:r for t in towns for r in t["streets"]}
    lots={l["id"]:l for t in towns for l in t["lots"]}
    assert len(roads)==50 and len(lots)==63
    rail=list(zip(city["rail_cm"],city["rail_cm"][1:]))
    attachments=defaultdict(list)
    for k,l in sorted(lots.items(),reverse=reverse):
        assert l["grade_delta_cm"]==0 and l["street"] in roads
        p=l["approach_cm"][0]
        r=roads[l["street"]]
        assert contains(bounds(r["a_cm"],r["b_cm"]),(p[0],p[2]))
        assert p==natural.point((p[0],p[2]))
        attachments[l["street"]].append((k,p))
    rects={}; points={}; street_data={}; rail_conflicts=[]
    for k,r in sorted(roads.items(),reverse=reverse):
        a,b=r["a_cm"],r["b_cm"]
        rect=bounds(a,b,r["width_cm"]//2)
        assert r["width_cm"]==800
        rects[k]=rect
        original=r["path_cm"]
        natural.path(original)
        by={(p[0],p[2]):p for p in original}
        for lot,p in attachments[k]:
            assert by.setdefault((p[0],p[2]),p)==p
        ordered=sorted(by.values(),key=lambda p:abs(p[0]-a[0])+abs(p[2]-a[1]))
        assert ordered[0][::2]==a and ordered[-1][::2]==b
        slope=natural.path(ordered)
        points[k]=ordered
        exact=[]; strip=[]
        for i,(c,d) in enumerate(rail):
            hit=intersect(a,b,c,d)
            q=clip_segment(c,d,rect)
            if hit:
                kind,seg=hit
                exact.append({"rail_segment":i,"kind":kind,"xz_cm":seg,"natural_y1000_cm":[natural.numerator(*v) for v in seg]})
            if q:
                strip.append({"rail_segment":i,"xz_cm":q})
        assert bool(exact)==r["rail_intersection"]
        kind="overlap" if any(h["kind"]=="overlap" for h in exact) else "cross" if any(h["kind"]=="cross" for h in exact) else "touch" if exact else "none"
        if strip:
            rail_conflicts.append({"street":k,"kind":kind,"centerline":exact,"strip":strip,"status":"UNRESOLVED_RAIL_CLEARANCE","missing":["track width and railhead profile","crossing/overlap design","A05 geometry and A07 traversal"]})
        street_data[k]={"id":k,"event":r["event"],"points_cm":ordered,"strip_rect_cm":rect,"centerline_slope_permille":slope,"attachments":[{"parcel":l,"point_cm":p} for l,p in sorted(attachments[k])],"rail_status":"UNRESOLVED" if strip else "NO_RAIL_CENTERLINE_CONTACT","rail_kind":kind,"natural_only":True}
    extra=[(p[0],p[2]) for pts in points.values() for p in pts]
    roadmesh,idx=natural.mesh(rects,extra)
    for k,street in street_data.items():
        assert k in roadmesh["faces_by_owner"]
        street["mesh_faces"]=roadmesh["faces_by_owner"][k]
        street["point_vertex_indices"]=[idx[p[0],p[2]] for p in street["points_cm"]]
        for a in street["attachments"]:
            a["road_vertex"]=idx[a["point_cm"][0],a["point_cm"][2]]
        street["source_tile_hashes"]=sorted({roadmesh["faces"][i]["tile_hash"] for i in street["mesh_faces"]})
        # Exact full-width grade bound from each original source triangle.
        maximum=0
        for i in street["mesh_faces"]:
            face=roadmesh["faces"][i]
            x,z=face["cell_cm"]
            a,b,c,d=[natural.grid[v] for v in ((x,z),(x+STEP,z),(x,z+STEP),(x+STEP,z+STEP))]
            dx,dz=(b-a,c-a) if face["half"]==0 else (d-c,d-b)
            sq=dx*dx+dz*dz
            root=math.isqrt(sq)
            maximum=max(maximum,root+(root*root!=sq))
        street["full_width_slope_bound_permille"]=maximum
        assert maximum<=120
    # Exact support surface for each original reserved parcel; not a new
    # foundation solid or an assertion of final A05 design/door placement.
    support=[]; lot_data=[]
    for k,l in sorted(lots.items()):
        rect=l["footprint_cm"]
        x0,z0,x1,z1=rect
        a=l["approach_cm"]
        start,end=a[0],a[-1]
        assert end==l["entrance_cm"] and contains(rect,(end[0],end[2]))
        slope=natural.path(a)
        assert slope<=120
        dx=(end[0]>start[0])-(end[0]<start[0])
        dz=(end[2]>start[2])-(end[2]<start[2])
        assert abs(dx)+abs(dz)==1
        # Current A05 placement convention has a 400cm setback, but no
        # final building geometry yet. Probe it, never assert a real door.
        probe=[natural.point((end[0]+dx*s,end[2]+dz*s)) for s in range(0,401,100)]
        assert all(contains(rect,(p[0],p[2])) for p in probe)
        contact,_=natural.mesh({k:rect},[(p[0],p[2]) for p in probe])
        h=[v[1] for v in contact["vertices_x_y1000_z_cm"]]
        lo,hi=min(h),max(h)
        floor=end[1]*STEP
        anchor=natural.point(((x0+x1)//2,(z0+z1)//2))
        rail_hits=[i for i,(c,d) in enumerate(rail) if clip_segment(c,d,rect)]
        approach_hits=[i for i,(c,d) in enumerate(rail) if intersect(start[::2],end[::2],c,d)]
        source=set(contact["source_tile_hashes"])
        source.update(natural.hashes[p[0]//10000,p[2]//10000] for p in a+probe)
        attachment=idx[start[0],start[2]]
        assert roadmesh["vertices_x_y1000_z_cm"][attachment][1]//STEP==start[1]
        rec={"parcel":k,"building":l["building"],"state_event":l["event"],"street":l["street"],"footprint_cm":rect,"natural_anchor_cm":anchor,"road_attachment_cm":start,"road_attachment_vertex":attachment,"approach_cm":a,"approach_exact_y1000_cm":[natural.numerator(p[0],p[2]) for p in a],"approach_slope_permille":slope,"parcel_entrance_cm":end,"setback_probe_cm":probe,"setback_probe_slope_permille":natural.path(probe),"support_min_y1000_cm":lo,"support_max_y1000_cm":hi,"grade_min_cm":lo//STEP,"grade_max_cm":ceildiv(hi,STEP),"full_relief_ceiling_cm":ceildiv(hi-lo,STEP),"foundation_offset_ceiling_cm":ceildiv(max(abs(floor-lo),abs(floor-hi)),STEP),"boundary_floor_penetration_cm":max(0,ceildiv(hi-floor,STEP)),"boundary_floor_is_above_full_parcel":floor>=hi,"rail_centerline_parcel_segments":rail_hits,"rail_centerline_approach_segments":approach_hits,"grade_delta_cm":0,"support_geometry_index":len(support),"source_tile_hashes":sorted(source),"status":"NATURAL_SUPPORT_VALID_FINAL_BUILDING_PENDING"}
        # A05's proposed floor=max(parcel entrance, conservative site max).
        # Test the straight 4m centerline against the exact plane, at every
        # integer cm, including every grid/diagonal breakpoint (axis-aligned
        # path, integer source grid). Between points clearance is linear.
        # This is engineering feasibility only, not a width/solid/door proof.
        start_height=natural.numerator(end[0],end[2])
        candidate_floor=rec["grade_max_cm"]*STEP
        clearance=[start_height*(400-s)+candidate_floor*s-natural.numerator(end[0]+dx*s,end[2]+dz*s)*400 for s in range(401)]
        rec["threshold_candidate"]={"status":"CENTERLINE_FEASIBILITY_ONLY","candidate_floor_cm":rec["grade_max_cm"],"run_cm":400,"rise_y1000_cm":candidate_floor-start_height,"slope_permille":ceildiv(abs(candidate_floor-start_height),400),"clearance_denominator":400000,"min_clearance_numerator":min(clearance),"max_clearance_numerator":max(clearance),"straight_centerline_clear":min(clearance)>=0,"checked_points":401}
        assert rec["full_relief_ceiling_cm"]<=200 and rec["foundation_offset_ceiling_cm"]<=100
        assert contact["area_cm2"]==(x1-x0)*(z1-z0)
        support.append({"parcel":k,"mesh":contact})
        lot_data.append(rec)
    # Conservative topology: remove street edges with ANY rail-axis contact.
    # This is not a collision test or a proposed demolition of the street.
    graph=defaultdict(set)
    for k,r in roads.items():
        if street_data[k]["rail_status"]=="UNRESOLVED":
            continue
        a,b=tuple(r["a_cm"]),tuple(r["b_cm"])
        graph[a].add(b);graph[b].add(a)
    components=[];remaining=set(graph)
    while remaining:
        seen=set();todo=[min(remaining)]
        while todo:
            q=todo.pop()
            if q in seen:
                continue
            seen.add(q);todo.extend(graph[q]-seen)
        remaining-=seen
        components.append({"nodes":sorted(seen),"street_ids":sorted(k for k,r in roads.items() if street_data[k]["rail_status"]!="UNRESOLVED" and tuple(r["a_cm"]) in seen and tuple(r["b_cm"]) in seen)})
    data={"schema":"strata-a03-city-engineering-development-v2","canonical_world":False,"source_world":WORLD,"source_city_sha256":CITY_SHA,"source_runtime_zip_sha256":RUNTIME_ZIP,"natural_layer":0,"height_denominator":1000,"epoch":6,"roads":sorted(street_data.values(),key=lambda r:r["id"]),"lots":lot_data,"rail_conflicts":sorted(rail_conflicts,key=lambda r:r["street"]),"unresolved_removed_components":components,"policy":"Use exact natural C1 collision. Road mesh is a conforming material surface, not an extra collider. No rail clearance or final foundation acceptance."}
    summary={"roads":len(roads),"lots":len(lots),"road_mesh_vertices":len(roadmesh["vertices_x_y1000_z_cm"]),"road_mesh_triangles":len(roadmesh["faces"]),"road_union_area_cm2":roadmesh["area_cm2"],"support_triangles":sum(len(s["mesh"]["faces"]) for s in support),"support_vertices":sum(len(s["mesh"]["vertices_x_y1000_z_cm"]) for s in support),"attachment_vertices":sum(len(r["attachments"]) for r in street_data.values()),"inserted_centerline_vertices":sum(len(points[k])-len(r["path_cm"]) for k,r in roads.items()),"max_road_slope_permille":max(r["centerline_slope_permille"] for r in street_data.values()),"max_access_slope_permille":max(l["approach_slope_permille"] for l in lot_data),"max_setback_probe_slope_permille":max(l["setback_probe_slope_permille"] for l in lot_data),"max_full_relief_cm":max(l["full_relief_ceiling_cm"] for l in lot_data),"max_foundation_offset_cm":max(l["foundation_offset_ceiling_cm"] for l in lot_data),"boundary_floor_below_full_parcel":sum(not l["boundary_floor_is_above_full_parcel"] for l in lot_data),"max_boundary_floor_penetration_cm":max(l["boundary_floor_penetration_cm"] for l in lot_data),"rail_centerline_kinds":dict(Counter(r["rail_kind"] for r in street_data.values())),"rail_strip_conflicts":len(rail_conflicts),"rail_parcel_conflicts":sum(bool(l["rail_centerline_parcel_segments"]) for l in lot_data),"rail_approach_conflicts":sum(bool(l["rail_centerline_approach_segments"]) for l in lot_data),"rail_removed_components":len(components),"lots_on_rail_conflict_streets":sum(street_data[l["street"]]["rail_status"]=="UNRESOLVED" for l in lot_data),"natural_grade_changes":0,"final_foundation_solids_verified":0,"final_crossings_verified":0}
    summary.update(max_full_road_strip_slope_permille=max(r["full_width_slope_bound_permille"] for r in street_data.values()),threshold_candidate_centerlines_clear=sum(l["threshold_candidate"]["straight_centerline_clear"] for l in lot_data),threshold_candidate_points=sum(l["threshold_candidate"]["checked_points"] for l in lot_data),max_threshold_candidate_rise_y1000_cm=max(l["threshold_candidate"]["rise_y1000_cm"] for l in lot_data),max_threshold_candidate_slope_permille=max(l["threshold_candidate"]["slope_permille"] for l in lot_data))
    assert summary["threshold_candidate_centerlines_clear"]==63 and summary["max_threshold_candidate_slope_permille"]<=120
    out.mkdir(parents=True,exist_ok=False)
    with (out/"threshold-probe.csv").open("w",newline="") as f:
        rows=[{"parcel":l["parcel"],"building":l["building"],"street":l["street"],"road_attachment_vertex":l["road_attachment_vertex"],**l["threshold_candidate"]} for l in lot_data]
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    dump(out/"engineering.json",data)
    dump(out/"road-surface.json",roadmesh)
    dump(out/"parcel-support.json",support)
    dump(out/"summary.json",summary)
    dump(out/"SHA256SUMS.json",{p.name:sha(p.read_bytes()) for p in sorted(out.iterdir())})
    print(json.dumps(summary,indent=2,sort_keys=True))


def main():
    city_path,runtime,out=map(Path,sys.argv[1:4])
    natural=Natural(runtime)
    city=read_city(city_path,natural)
    generate(city,natural,out,"--reverse" in sys.argv[4:])


if __name__=="__main__":
    main()
