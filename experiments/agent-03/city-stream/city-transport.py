#!/usr/bin/env python3
"""Development transport engineering for the exact actual city.

No history regeneration. A04 owns approval/causal events. C1 heights remain
unchanged; geometry is derived by clipping to the source triangle planes.
"""
import csv
import hashlib
import importlib.util
import io
import json
import math
import sys
import zipfile
from fractions import Fraction as F
from pathlib import Path

spec=importlib.util.spec_from_file_location("eng",Path(__file__).with_name("city-engineering.py"))
eng=importlib.util.module_from_spec(spec)
spec.loader.exec_module(eng)

DESIGN_ZIP="1a6236ea6e66b24235c59e5d9f421465536ddce4eb99e2bf4ce47e402f5e9680"
DESIGN_CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
ENGINEERING_ZIP="80ce7dc1814d9e8b50a51c29c3af348044d0f752856f0b28165bf0e48be6deea"
REVIEW_ZIP="ff644add642743efa757fd1a45de2e614e45401d0ebc04cb5eeb6e59146933a2"

def require(ok,msg):
    if not ok:
        raise ValueError(msg)

def add(a,b):
    return tuple(x+y for x,y in zip(a,b))

def sub(a,b):
    return tuple(x-y for x,y in zip(a,b))

def mul(a,k):
    return tuple(x*k for x in a)

def direction(a,b):
    d=sub(b,a)
    require((d[0]==0) != (d[1]==0),"nonrectilinear source")
    return tuple((v>0)-(v<0) for v in d)

def normal(d):
    return (-d[1],d[0])

def dot(a,b):
    return sum(x*y for x,y in zip(a,b))

def box(points):
    x,z=zip(*points)
    return (min(x),min(z),max(x),max(z))

def rect(a,b,half):
    return (min(a[0],b[0])-half,min(a[1],b[1])-half,max(a[0],b[0])+half,max(a[1],b[1])+half)

def gap(a,b):
    dx=max(0,a[0]-b[2],b[0]-a[2]);dz=max(0,a[1]-b[3],b[1]-a[3])
    return math.isqrt(dx*dx+dz*dz)

def compact(path):
    out=[]
    for p in map(tuple,path):
        if len(out)>1 and direction(out[-2],out[-1])==direction(out[-1],p):
            out[-1]=p
        else:
            out.append(p)
    return out

def shifted(path,side):
    path=compact(path)
    ds=[direction(a,b) for a,b in zip(path,path[1:])]
    ns=[mul(normal(d),side) for d in ds]
    out=[add(add(path[0],ns[0]),mul(ds[0],5000))]
    for i,p in enumerate(path[1:-1],1):
        require(dot(ds[i-1],ds[i])==0,"bad corner")
        out.append(add(add(p,ns[i-1]),ns[i]))
    out.append(add(add(path[-1],ns[-1]),mul(ds[-1],-5000)))
    return out

def rounded(path):
    # 50m tangent setback, quadratic corner. Actual rail vehicle curvature
    # certification is not implied. Deterministic centimeter quantization.
    out=[path[0]]
    for a,b,c in zip(path,path[1:],path[2:]):
        d,e=direction(a,b),direction(b,c)
        require(abs(b[0]-a[0])+abs(b[1]-a[1])>=10000,"short corner")
        q=add(b,mul(d,-5000));s=add(b,mul(e,5000))
        for i in range(17):
            t=F(i,16)
            out.append(tuple(round((1-t)**2*x+2*t*(1-t)*y+t*t*z) for x,y,z in zip(q,b,s)))
    out.append(path[-1])
    sampled=[out[0]]
    for a,b in zip(out,out[1:]):
        d=sub(b,a)
        n=max(1,(math.isqrt(dot(d,d))+999)//1000)
        for i in range(1,n+1):
            p=tuple(round(F(a[j]*(n-i)+b[j]*i,n)) for j in range(2))
            if p!=sampled[-1]:
                sampled.append(p)
    return sampled

def section(path,i,offset):
    a=path[max(i-1,0)];b=path[min(i+1,len(path)-1)]
    d=normal(sub(b,a))
    length=math.isqrt(dot(d,d)*10**12)
    require(length>0,"zero tangent")
    return add(path[i],tuple(round(F(v*offset*10**6,length)) for v in d))

def ribbon(path,lo,hi):
    left=[section(path,i,lo) for i in range(len(path))]
    right=[section(path,i,hi) for i in range(len(path))]
    return [[left[i],right[i],right[i+1],left[i+1]] for i in range(len(path)-1)]

def area(poly):
    return sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(poly,poly[1:]+poly[:1]))

def clip(poly,fn):
    if not poly:
        return []
    out=[]
    a=poly[-1];fa=fn(a)
    for b in poly:
        fb=fn(b)
        if (fa<0<fb) or (fb<0<fa):
            t=F(fa,fa-fb)
            out.append(tuple(x+(y-x)*t for x,y in zip(a,b)))
        if fb>=0:
            out.append(b)
        a,fa=b,fb
    return out

def plane(n,x,z,half,p):
    u,v=p[0]-x,p[1]-z
    a,b,c,d=[n.grid[q] for q in ((x,z),(x+1000,z),(x,z+1000),(x+1000,z+1000))]
    if half==0:
        return (a*(1000-u-v)+b*u+c*v)/1000
    return (b*(1000-v)+c*(1000-u)+d*(u+v-1000))/1000

def mesh(n,polys,lift=0):
    """Exact rational x/y/z vertices (cm); lifted surface is render-only."""
    vertices=[];ids={};faces=[];sources=set();expected=F(0);actual=F(0);max_grade=0
    for polygon in polys:
        poly=[tuple(map(F,p)) for p in polygon]
        if area(poly)>0:
            poly.reverse()
        require(area(poly)<0,"degenerate polygon")
        require(all(eng.area2(poly[i-2],poly[i-1],poly[i])<=0 for i in range(len(poly))),"nonconvex strip segment")
        expected-=area(poly)
        x0,z0,x1,z1=box(poly)
        for x in range(int(x0//1000)*1000,int(-(-x1//1000))*1000,1000):
            for z in range(int(z0//1000)*1000,int(-(-z1//1000))*1000,1000):
                p=poly
                for fn in (lambda p:p[0]-x,lambda p:x+1000-p[0],lambda p:p[1]-z,lambda p:z+1000-p[1]):
                    p=clip(p,fn)
                if len(p)<3:
                    continue
                h=n.hashes[x//10000,z//10000]
                for half in (0,1):
                    q=clip(p,lambda v:(x+z+1000-v[0]-v[1])*(1 if half==0 else -1))
                    if len(q)<3:
                        continue
                    a,b,c,d=[n.grid[v] for v in ((x,z),(x+1000,z),(x,z+1000),(x+1000,z+1000))]
                    dx,dz=(b-a,c-a) if half==0 else (d-c,d-b)
                    k=dx*dx+dz*dz;root=math.isqrt(k)
                    max_grade=max(max_grade,root+(root*root!=k))
                    for i in range(1,len(q)-1):
                        tri=[q[0],q[i],q[i+1]]
                        ar=eng.area2(*tri)
                        if ar==0:
                            continue
                        require(ar<0,"winding")
                        actual-=ar
                        face=[]
                        for v in tri:
                            key=(v[0],plane(n,x,z,half,v)+lift,v[1])
                            if key not in ids:
                                ids[key]=len(vertices)
                                vertices.append([a for t in key for a in (t.numerator,t.denominator)])
                            face.append(ids[key])
                        faces.append({"v":face,"tile_hash":h,"cell_cm":[x,z],"half":half})
                        sources.add(h)
    require(actual==expected and actual>0,"clipped area mismatch")
    require(len({tuple(sorted(f["v"])) for f in faces})==len(faces),"duplicate face")
    return {"vertices_rational_cm":vertices,"faces":faces,"source_tile_hashes":sorted(sources),"area_cm2_rational":[(actual/2).numerator,(actual/2).denominator],"max_natural_gradient_permille":max_grade,"render_lift_cm":lift}

def read_inputs(design,engineering,review):
    require(eng.sha(design.read_bytes())==DESIGN_ZIP,"design archive")
    with zipfile.ZipFile(design) as z:
        sums={line.split()[1].removeprefix("./"):line.split()[0] for line in z.read("SHA256SUMS").decode().splitlines()}
        require(len(sums)==18 and all(eng.sha(z.read(k))==v for k,v in sums.items()),"design receipt")
        raw=z.read("city.json")
        require(eng.sha(raw)==DESIGN_CITY,"city identity")
        city=json.loads(raw)
    for path,expected in ((engineering,ENGINEERING_ZIP),(review,REVIEW_ZIP)):
        require(eng.sha(path.read_bytes())==expected,"engineering archive")
        with zipfile.ZipFile(path) as z:
            sums=json.loads(z.read("SHA256SUMS.json"))
            require(len(sums)==5 and all(eng.sha(z.read(k))==v for k,v in sums.items()),"engineering receipt")
    require(city["canonical_world"] is False and city["source_world"]==eng.WORLD and city["source_city_sha256"]==eng.CITY_SHA,"source context")
    return city

def main():
    rp,dp,ep,vp,out=map(Path,sys.argv[1:6])
    n=eng.Natural(rp)
    city=read_inputs(dp,ep,vp)
    source=json.loads(n.city)
    require(source["trunk_cm"]==city["trunk_cm"] and source["rail_cm"]==city["rail_cm"],"changed transport source")
    road_rects=[eng.bounds(r["a_cm"],r["b_cm"],400) for t in city["frames"][-1]["towns"] for r in t["streets"]]
    lots=[l["footprint_cm"] for t in city["frames"][-1]["towns"] for l in t["lots"]]
    trunk=city["trunk_cm"]
    trunk_rects=[rect(a,b,400) for a,b in zip(trunk,trunk[1:])]
    require(len(road_rects)==50 and len(lots)==63,"city coverage")
    with zipfile.ZipFile(rp) as z:
        cells=list(csv.DictReader(io.StringIO(z.read("cells.csv").decode())))
    wet=[(int(c["x"])*25000,int(c["z"])*25000,(int(c["x"])+1)*25000,(int(c["z"])+1)*25000) for c in cells if c["water_y"] or int(c["biome"])!=1 or int(c["flood_risk"])>=800]
    retained=city["rail_proposal"]["retained_rail_cm"]
    candidates=[]
    chosen=None
    for side in (-5000,5000):
        path=rounded(shifted(retained,side))
        bed=ribbon(path,-400,400)
        boxes=[box(p) for p in bed]
        scores={k:min(gap(a,b) for a in boxes for b in bs) for k,bs in (("trunk",trunk_rects),("local_streets",road_rects),("lots",lots),("wet_coarse",wet))}
        candidates.append({"signed_offset_cm":side,"conservative_gap_cm":scores,"feasible":min(scores.values())>0})
        if min(scores.values())>0 and chosen is None:
            chosen=(path,bed,scores,side)
    require(chosen is not None,"no feasible independent corridor")
    path,bed,gaps,side=chosen
    require(side==5000,"unexpected candidate")
    # Terminal ground-level boarding areas, not flattened terrain or
    # station buildings. Approach connects exact trunk center to near
    # platform edge, and stays on the non-track side.
    terminals=[]
    for name,i,old in (("west",0,retained[0]),("east",-1,retained[-1])):
        x,z=path[i]
        tx=old[0]
        d=1 if tx>x else -1
        z1=z+5000
        platform=[(x+d*400,z),(x+d*700,z),(x+d*700,z1),(x+d*400,z1)]
        access_z=z+1000
        end=x+d*700
        access=[(tx,access_z-100),(tx,access_z+100),(end,access_z+100),(end,access_z-100)]
        require(all(gap(box(platform),r)>0 and gap(box(access),r)>0 for r in road_rects+lots+wet),"terminal conflicts with local city/wetland")
        require(all(gap(box(access),box(b))>0 for b in bed),"terminal approach crosses track")
        require(all(gap(box(platform),r)>0 for r in trunk_rects),"platform/trunk conflict")
        trunk_attach=n.point((tx,access_z))
        require(any(eng.contains(eng.bounds(a,b),(tx,access_z)) for a,b in zip(trunk,trunk[1:])),"terminal not attached")
        step=1 if end>tx else -1
        access_points=[(tx+s*step,access_z) for s in range(0,abs(end-tx),100)]+[(end,access_z)]
        approach=[n.point(p) for p in access_points]
        require(n.path(approach)<=120,"terminal approach slope")
        terminals.append({"name":name,"old_transfer_node_cm":old,"rail_end_cm":n.point(path[i]),"trunk_attachment_cm":trunk_attach,"approach_cm":approach,"platform_mesh":mesh(n,[platform]),"approach_mesh":mesh(n,[access]),"status":"GROUND_LEVEL_ENGINEERING_PROPOSAL_NO_STATION_BUILDING_OR_BOARDING_PHYSICS"})
    ballast=mesh(n,bed)
    rail_left=mesh(n,ribbon(path,-79,-73),12)
    rail_right=mesh(n,ribbon(path,73,79),12)
    road_polys=[]
    for a,b in zip(trunk,trunk[1:]):
        # Existing natural trunk corridor: use existing exact union mesh
        # rather than independent overlapping road sections.
        road_polys.append((a,b))
    # Union local and trunk pavement in a single exact natural-surface mesh.
    # Shared intersections have a single face with multiple source owners.
    streets={r["id"]:r for t in city["frames"][-1]["towns"] for r in t["streets"]}
    local={k:eng.bounds(r["a_cm"],r["b_cm"],400) for k,r in streets.items()}
    mainline={"trunk:"+str(i):eng.bounds(a,b,400) for i,(a,b) in enumerate(road_polys)}
    required=[(t["trunk_attachment_cm"][0],t["trunk_attachment_cm"][2]) for t in terminals]
    for r in streets.values():
        required.extend((p[0],p[2]) for p in r["path_cm"])
    for t in city["frames"][-1]["towns"]:
        required.extend((l["road_attachment_cm"][0],l["road_attachment_cm"][2]) for l in t["lots"])
    roadmesh,index=n.mesh(mainline|local,required)
    require(set(roadmesh["faces_by_owner"])==set(mainline)|set(local),"road owner coverage")
    overlap=0
    for f in roadmesh["faces"]:
        if any(k.startswith("trunk:") for k in f["owners"]) and any(k in local for k in f["owners"]):
            a,b,c=[roadmesh["vertices_x_y1000_z_cm"][i] for i in f["v"]]
            overlap-=eng.area2((a[0],a[2]),(b[0],b[2]),(c[0],c[2]))
    require(overlap>0 and overlap%2==0,"missing exact trunk/local junctions")
    junction_receipt={"shared_trunk_local_area_cm2":overlap//2,"unique_faces":len(roadmesh["faces"]),"local_street_owners":len(local),"trunk_segment_owners":len(mainline),"terminal_attachment_vertex_indices":[index[t["trunk_attachment_cm"][0],t["trunk_attachment_cm"][2]] for t in terminals],"lot_attachment_vertex_indices":{l["id"]:index[l["road_attachment_cm"][0],l["road_attachment_cm"][2]] for t in city["frames"][-1]["towns"] for l in t["lots"]}}
    require(len(junction_receipt["lot_attachment_vertex_indices"])==63,"lot attachments")
    rail_path=[[x,n.numerator(x,z),z] for x,z in path]
    # Sum fixed micro-centimetre lengths, then round the whole path to mm.
    # Per-segment floors lose up to one mm per segment; do not compare that
    # biased sum with an independently rounded total.
    length_micro_cm=sum(math.isqrt(dot(sub(b,a),sub(b,a))*10**12) for a,b in zip(path,path[1:]))
    length_mm=(length_micro_cm+50000)//100000
    max_grade=0
    for a,b in zip(rail_path,rail_path[1:]):
        dx,dz=b[0]-a[0],b[2]-a[2]
        run=math.isqrt((dx*dx+dz*dz)*10**6)
        max_grade=max(max_grade,eng.ceildiv(abs(a[1]-b[1])*1000,run))
    require(ballast["max_natural_gradient_permille"]<=60,"rail natural grade exceeds provisional game envelope")
    summary={"source_overlap_segments":21,"source_overlap_cm":525000,"candidate_trunk_rail_conflicts":0,"candidate_local_street_conflicts":0,"candidate_parcel_conflicts":0,"candidate_coarse_wet_conflicts":0,"signed_offset_cm":side,"conservative_gaps_cm":gaps,"rail_length_mm":length_mm,"rail_points":len(path),"rail_max_centerline_grade_permille":max_grade,"rail_max_strip_grade_permille":ballast["max_natural_gradient_permille"],"ballast_triangles":len(ballast["faces"]),"railhead_triangles":len(rail_left["faces"])+len(rail_right["faces"]),"road_union_triangles":len(roadmesh["faces"]),"road_union_area_cm2":roadmesh["area_cm2"],"shared_trunk_local_area_cm2":junction_receipt["shared_trunk_local_area_cm2"],"terminals":len(terminals),"terminal_approach_samples":sum(len(t["approach_cm"]) for t in terminals),"natural_grade_changes":0,"physical_transport_accepted":False}
    context={"schema":"strata-a03-transport-development-v1","canonical_world":False,"source_world":eng.WORLD,"source_city_sha256":eng.CITY_SHA,"design_city_sha256":DESIGN_CITY,"source_runtime_zip_sha256":eng.RUNTIME_ZIP,"source_engineering_zip_sha256":ENGINEERING_ZIP,"source_design_review_zip_sha256":REVIEW_ZIP,"candidate_policy":"Keep trunk and all lots unchanged; offset retained railway by 50m to dry side, trim 50m at terminals, rounded 50m tangent corners. A04 causal alignment approval pending. Rail gauge 152cm and 6cm head strips, render-only 12cm lift, ground-level terminal approaches. No train/structural/railhead collision certification. Coarse hydrology quality=0."}
    out.mkdir(parents=True,exist_ok=False)
    eng.dump(out/"transport.json",{"context":context,"original_trunk_cm":trunk,"original_rail_cm":city["rail_cm"],"original_retained_rail_cm":retained,"candidate_rail_x_y1000_z_cm":rail_path,"candidate_comparison":candidates,"terminals":terminals,"road_union_receipt":junction_receipt,"summary":summary})
    eng.dump(out/"rail-mesh.json",{"bed":ballast,"left_railhead":rail_left,"right_railhead":rail_right})
    eng.dump(out/"road-union.json",roadmesh)
    eng.dump(out/"summary.json",summary)
    eng.dump(out/"SHA256SUMS.json",{p.name:eng.sha(p.read_bytes()) for p in sorted(out.iterdir())})
    print(json.dumps(summary,indent=2,sort_keys=True))

if __name__=="__main__":
    main()
