"""Produce one coherent actual street surface for the #47 local connector.

No relabeling of nature or collision changes. Geometry consists of lifted,
exact rational fragments of the authentic A03 terrain triangles.
"""
import argparse
import hashlib
import io
import math
import zipfile
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from export_dev_exteriors import canonical, digest
from export_dev_heavy_ensemble import open_ensemble, INDEX
from export_dev_local_alignment import Source, build_local, cells, hull, positive
from export_natural_support import clip, area2
from verify_seam_approaches import require
from verify_seam_profile import coords

DEN=1000000
LINK="6379521e93e47de722177893dcdb5b091ebedbbe6eb726c7aca51bdd4ffb3e1e"
SIDEWALK_CM=120
ALIGNED_WIDTH_CM=500
STUB_RUN_CM=650
MATERIAL={
    "connector":"patched-asphalt-connector-v1",
    "junction":"worn-asphalt-frontage-junction-v1",
    "walk":"flush-aged-concrete-walkway-v1",
}


def subtract(a,b):
    # Convex exact CCW pieces partition A \\ B, no area overlap.
    pieces=[]
    remaining=a
    for p,q in zip(b,b[1:]+b[:1]):
        outside=clip(remaining,q,p)
        if len(outside)>=3 and area2(outside):
            pieces.append(outside)
        remaining=clip(remaining,p,q)
        if len(remaining)<3 or not area2(remaining):
            break
    return pieces


def union_parts(inputs):
    disjoint=[]
    for paint,p in inputs:
        pieces=[p]
        for _,previous in disjoint:
            nxt=[]
            for piece in pieces:
                nxt.extend(subtract(piece,previous) if positive(piece,previous) else [piece])
            pieces=nxt
        disjoint.extend((paint,s) for s in pieces)
    return disjoint


def normal(a,b):
    dx,dz=b[0]-a[0],b[1]-a[1]
    length2=Fraction(dx*dx+dz*dz)
    run=math.isqrt(length2.numerator//length2.denominator)
    require(run>0,"zero length authored route segment")
    return Fraction(-dz,run),Fraction(dx,run)


def line_strip(a,b,lo,hi):
    n=normal(a,b)
    return hull([tuple(Fraction(x)+u*n[i] for i,x in enumerate(p)) for p in (a,b) for u in (lo,hi)])


def at_segment(a,b,length_cm):
    d=math.isqrt((a[0]-b[0])**2+(a[1]-b[1])**2)
    require(d>=length_cm>0,"trusted endpoint stub leaves original centerline")
    return tuple(Fraction(x)+Fraction((y-x)*length_cm,d) for x,y in zip(a,b))


def signed_area2(poly):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))


def proof_triangle(poly,t):
    result=poly
    for a,b in zip(t,t[1:]+t[:1]):
        result=clip(result,a,b)
        if len(result)<3:
            return []
    return result if area2(result)>0 else []


def ground(source,poly,axes):
    measured=[]
    covered=0
    handled=set()
    for key in cells(poly):
        triangles=source.triangles(key)
        require(triangles is not None,"surface leaves authenticated terrain")
        for p,lot in source.lots.get(key,()):
            if p not in handled:
                require(not positive(poly,lot),"surface overlaps a source lot")
                handled.add(p)
        for corners,y,gx,gz,wet in triangles:
            patch=proof_triangle(poly,corners)
            if not patch:
                continue
            require(not wet,"surface includes unresolved or high-risk water")
            for dx,dz in axes:
                l2=dx*dx+dz*dz
                require(l2 and (gx*dx+gz*dz)**2*1000**2 <= (120*10000)**2*l2
                        and (gx*dz-gz*dx)**2*1000**2 <= (250*10000)**2*l2,
                        "surface longitudinal or cross grade exceeds source clearance")
            covered+=area2(patch)
            measured.append((patch,corners[0],y,gx,gz))
    require(covered==area2(poly)>0,"exact terrain patch coverage incomplete")
    return measured


def street_rows(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows=[s.split("\t") for s in archive.read("-1_0/metro.tsv").decode().splitlines()]
    return {r[2]:r for r in rows if r[0]=="S" and r[1]=="1"}


def check_collision_polygons(polys,solids):
    boxes=[]
    for s in solids:
        pts=[(Fraction(x,DEN),Fraction(z,DEN)) for x,z in s["corners_xz_numerator_cm"]]
        bounds=(min(x for x,_ in pts),min(z for _,z in pts),max(x for x,_ in pts),max(z for _,z in pts))
        boxes.append((pts,bounds))
    for poly in polys:
        a,b,c,d=min(x for x,_ in poly),min(z for _,z in poly),max(x for x,_ in poly),max(z for _,z in poly)
        for pts,(e,f,g,h) in boxes:
            if a<g and e<c and b<h and f<d:
                require(not positive(poly,pts),"street surface overlaps an actual architecture/approach prism")


def boxpoly(points):
    return (min(x for x,_ in points),min(z for _,z in points),max(x for x,_ in points),max(z for _,z in points))


def tessellate(patches):
    # Split every collinear face edge at all rational vertices before any
    # triangles exist; intersections of A03 diagonals and parcel proofs
    # cannot produce one-sided T-junctions.
    original={p for _,ring,*_ in patches for p in ring}
    all_xyz={}
    vertices=[]
    faces=[]
    surface_area=0
    for material,ring,ref,y,gx,gz in patches:
        if signed_area2(ring)<0:
            ring=list(reversed(ring))
        full=[]
        for a,b in zip(ring,ring[1:]+ring[:1]):
            dx,dz=b[0]-a[0],b[1]-a[1]
            if not (dx or dz):continue
            span=dx*dx+dz*dz
            edge=[]
            for p in original:
                u,v=p[0]-a[0],p[1]-a[1]
                along=u*dx+v*dz
                if dx*v==dz*u and 0<=along<span:
                    edge.append((along,p))
            full.extend(p for _,p in sorted(edge))
        require(area2(full)==area2(ring),"reconciling edges changed source polygon")
        center=tuple(Fraction(sum(p[i] for p in full),len(full)) for i in (0,1))
        def vertex(p):
            x,z=p
            py=y+Fraction(gx*(x-ref[0])+gz*(z-ref[1]),10000)
            if p in all_xyz:
                idx,old=all_xyz[p]
                require(old==py,"reconciled neighbors disagree about height")
                return idx
            idx=len(vertices)
            vertices.append([str(x),str(py),str(z)])
            all_xyz[p]=(idx,py)
            return idx
        c=vertex(center)
        for a,b in zip(full,full[1:]+full[:1]):
            signed=signed_area2((center,a,b))
            require(signed>0,"degenerate polygon triangle")
            # X/Y/Z output with up normal (terrain uses X/Z clockwise order).
            faces.append([c,vertex(b),vertex(a),material])
            surface_area+=signed
    edges=defaultdict(list)
    for i,(a,b,c,_) in enumerate(faces):
        for p,q in ((a,b),(b,c),(c,a)):edges[tuple(sorted((p,q)))].append(i)
    adjacency=defaultdict(set)
    border=defaultdict(set)
    for (a,b),ids in edges.items():
        require(len(ids) in (1,2),"nonmanifold terrain patch seam")
        if len(ids)==2:
            adjacency[ids[0]].add(ids[1]);adjacency[ids[1]].add(ids[0])
        else:
            border[a].add(b);border[b].add(a)
    seen=set()
    q=[0]
    while q:
        i=q.pop()
        if i not in seen:
            seen.add(i);q.extend(adjacency[i]-seen)
    require(len(seen)==len(faces),"surface has disconnected patches")
    def components(groups):
        waiting=set(groups)
        portions=[]
        while waiting:
            a=min(waiting); walking=[a]; taken=set()
            while walking:
                q=walking.pop()
                if q in waiting:
                    waiting.remove(q);taken.add(q);walking.extend(adjacency[q]&waiting)
            portions.append(taken)
        return portions
    walkway={i for i,f in enumerate(faces) if f[3]==MATERIAL["walk"]}
    asphalt=set(range(len(faces)))-walkway
    walk_components=components(walkway)
    require(asphalt and len(components(asphalt))==1,"junction asphalt lacks guaranteed corridor continuity")
    require(all(any(adjacency[i]&asphalt for i in c) for c in walk_components),
            "sidewalk disconnected from physical street")
    require(border and all(len(v)==2 for v in border.values()),"surface outline has unmatched edge or corner")
    border_seen=set()
    frontier=[next(iter(border))]
    while frontier:
        node=frontier.pop()
        if node not in border_seen:
            border_seen.add(node);frontier.extend(border[node]-border_seen)
    require(len(border_seen)==len(border),"unexpected disconnected outline or hole")
    require(surface_area==sum(area2(p[1]) for p in patches),"triangles do not cover whole exact union")
    return vertices,faces,{"unique_surface_vertices":len(vertices),"internal_shared_edges":len(edges)-len(border),
                           "boundary_edges":sum(len(x) for x in border.values())//2,
                           "flush_walkway_components":len(walk_components),
                           "all_walkway_components_join_asphalt":True,
                           "footprint_area_cm2_exact":str(Fraction(surface_area,2))}


def build(raw,ar,index_bytes):
    source=Source(raw,(-1,0),(0,0))
    aligned=build_local(raw)
    require(hashlib.sha256(canonical(aligned)).hexdigest()==LINK,"untrusted revised route")
    path=aligned["centerline_xz_cm"]
    streets=street_rows(raw)
    parts=[]
    routes=[]
    junctions=[]
    def add(tag,poly,axes):
        ground(source,poly,axes)
        parts.append((MATERIAL[tag],poly))
    for e in aligned["endpoints"]:
        street=streets[e["street_id"]]
        a,b=map(coords,street[5].split(";"))
        mid=e["attachment_xz_cm"]
        low,high=at_segment(mid,a,STUB_RUN_CM),at_segment(mid,b,STUB_RUN_CM)
        width=int(street[4])
        require(width in (500,800),"unsupported source frontage width")
        axes=[(b[0]-a[0],b[1]-a[1])]
        add("junction",line_strip(low,high,-width//2,width//2),axes)
        routes.append({"street_id":e["street_id"],"lot_id":e["lot_id"],"attachment_xz_cm":mid,
                       "source_width_cm":width,"stub_each_direction_cm":STUB_RUN_CM,
                       "end_stations_xz_cm":[[str(x) for x in low],[str(x) for x in high]]})
    road_width=ALIGNED_WIDTH_CM//2
    for a,b in zip(path,path[1:]):
        add("connector",line_strip(a,b,-road_width,road_width),[(b[0]-a[0],b[1]-a[1])])
    for a,b,c in zip(path,path[1:],path[2:]):
        normals=(normal(a,b),normal(b,c))
        needed=hull([(Fraction(b[0])+sign*road_width*n[0],
                      Fraction(b[1])+sign*road_width*n[1])
                     for sign in (-1,1) for n in normals]+[b])
        add("connector",needed,[(b[0]-a[0],b[1]-a[1]),(c[0]-b[0],c[1]-b[1])])

    meta,roster,old,load=open_ensemble(raw,ar,index_bytes)
    relevant=[]
    for parcel in roster:
        p=old(parcel)
        q,_=load(parcel)
        relevant.extend(p["raw_development_collision_solids"])
        relevant.extend(q["raw_development_collision_solids"])
    check_collision_polygons([p for _,p in parts],relevant)

    # Flush annex sidewalks only when the full width is proved and it
    # shares the complete edge of the road strip. No invented off-end
    # sidewalk, raised curb collider, or hydraulic outlet in this revision.
    checked_sidewalks=set()
    for i,(a,b) in enumerate(zip(path,path[1:])):
        axes=[(b[0]-a[0],b[1]-a[1])]
        accepted=[]
        for side in (-1,1):
            offsets=sorted((side*road_width,side*(road_width+SIDEWALK_CM)))
            piece=line_strip(a,b,*offsets)
            try:
                ground(source,piece,axes)
                check_collision_polygons([piece],relevant)
                # Omit an isolated strip at a road bend unless the exact
                # shared-edge geometry survives partitioning.
                accepted.append(side)
                add("walk",piece,axes)
            except ValueError as ex:
                junctions.append({"segment":i,"side":side,"status":"shared-surface-fallback","reason":str(ex)})
        for side in accepted:
            checked_sidewalks.add((i,side))
            junctions.append({"segment":i,"side":side,"status":"proved-flush-sidewalk","width_cm":SIDEWALK_CM})
    for i,(a,b,c) in enumerate(zip(path,path[1:],path[2:])):
        axes=[(b[0]-a[0],b[1]-a[1]),(c[0]-b[0],c[1]-b[1])]
        for side in (-1,1):
            if (i,side) not in checked_sidewalks or (i+1,side) not in checked_sidewalks:
                junctions.append({"bend":i,"side":side,"status":"break-at-unproved-segment"})
                continue
            edge=hull([(Fraction(b[0])+side*w*n[0],Fraction(b[1])+side*w*n[1])
                       for w in (road_width,road_width+SIDEWALK_CM) for n in (normal(a,b),normal(b,c))])
            try:
                require(area2(edge)>0,"no independent corner area")
                ground(source,edge,axes)
                check_collision_polygons([edge],relevant)
                add("walk",edge,axes)
                junctions.append({"bend":i,"side":side,"status":"proved-flush-bend-join"})
            except ValueError as ex:
                junctions.append({"bend":i,"side":side,"status":"shared-surface-fallback","reason":str(ex)})

    disjoint=union_parts(parts)
    require(disjoint,"empty street union")
    exact_patches=[]
    for material,poly in disjoint:
        for patch,corner,y,gx,gz in ground(source,poly,[]):
            exact_patches.append((material,patch,corner,y,gx,gz))
    v,f,stats=tessellate(exact_patches)
    area={}
    for paint in sorted({t[3] for t in f}):
        area[paint]=sum(t[3]==paint for t in f)
    stats["triangles_per_material"]=area
    xy=[(Fraction(p[0]),Fraction(p[2])) for p in v]
    lx,lz,hx,hz=boxpoly(xy)
    require(-110000<lx<hx<-70000 and 40000<lz<hz<60000,
            "surface leaves verified closed C1 coverage")
    required=[[cx,cz] for cx in range(lx//10000,hx//10000+1)
              for cz in range(lz//10000,hz//10000+1)]
    heights=[Fraction(p[1]) for p in v]
    stats["source_elevation_extrema_cm_exact"]=[str(min(heights)),str(max(heights))]
    stats["total_triangles"]=len(f)
    package={
       "schema":"STRATA_A00_DEV_RATIONAL_STREET_V1","source_alignment_sha256":LINK,
       "source_ZIP_sha256":aligned["source_ZIP_sha256"],
       "source_tile_sha256":aligned["source_tile_sha256"],"source_index_sha256":INDEX,
       "terrain_carrier_content_sha256":"b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896",
       "required_closed_terrain_chunks":required,
       "coordinate_units":"exact signed rational centimeters X/Y/Z",
       "terrain_carrier_integration":"exact A03 natural heights; render as decal with depth bias over the integer-centimeter C1 carrier, no terrain displacement",
       "centerline_xz_cm":path,"source_frontage_junctions":routes,
       "sidewalk_segments":junctions,"material_roles":MATERIAL,
       "sidewalk_network_scope":"flush components each join an asphalt edge; no claim of separate protected crossings at the frontages",
       "architecture_overlap_checked":"all actual original/new source shapes, including literal civic and tower aprons",
       "natural_terrain_unchanged":True,"controller_accepted":False,"has_new_collision":False,
       "retaining_and_runoff":"no unsupported curb, cut/fill, drain, or outlet",
       "positions_xyz_rational_cm":v,"triangles_with_material":f,"counts":stats,
    }
    package["content_sha256"]=digest(b"STRATA/a00-dev-rational-street/v1",package)
    return package


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("assignments",type=Path)
    p.add_argument("--source-index",type=Path,default=Path(__file__).with_name("agc2-cluster-index.json"))
    args=p.parse_args()
    print(canonical(build(args.archive.read_bytes(),args.assignments.read_bytes(),
                         args.source_index.read_bytes())).decode())
