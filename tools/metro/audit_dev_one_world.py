"""Read-only spatial preflight of exact western AGD5/AGC3, HEN3 and HCL1 sources.

A source route/collision fixture, never a fused A07 scene or controller proof.
The standalone releases and original 004 remain exactly unchanged.
"""
import argparse
import base64
from fractions import Fraction
import hashlib
import heapq
import importlib
import json
import math
from pathlib import Path
import struct
import sys
from zipfile import ZipFile
from collections import defaultdict

from export_dev_exteriors import canonical, digest
from export_dev_heavy_ensemble import DEN, open_ensemble
from export_dev_local_alignment import Source, cells, positive, swept
from export_dev_rational_street import build as build_street
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import coords

SCHEMA="STRATA_A00_WEST_COMBINED_GEOMETRIC_PREFLIGHT_V1"
START=(-100000,51249)
AUTHORED_START=(-100000,51250)
HILL=(-87500,51250)
ROAD_PIN="dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c"
PLAN="93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0"
WORLD="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f"
CARRIER="67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c"
ARCHIVE="1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
ASSIGN="941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
EN="188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
BASE08="0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb"
HOUSE08="319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32"
CUT="c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9"
LOWER="0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b"
UPPER="fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305"


def sha(p):
    return hashlib.sha256(p).hexdigest()


def solid(r):
    n=r["xz_denominator"]
    require(n>0 and DEN%n==0,"unsupported collider scale")
    return ([(x*(DEN//n),z*(DEN//n)) for x,z in r["corners_xz_numerator_cm"]],*r["y_range_cm"])


def bbox(p):
    x,z=zip(*p)
    return min(x),min(z),max(x),max(z)


def fast_intersects(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])


def cached(solids):
    return [(bbox(p),p,lo,hi) for r in solids for p,lo,hi in [solid(r)]]


def disjoint(a,b):
    for bb,p,lo,hi in a:
        for cc,q,l,h in b:
            require(not (lo<h and l<hi and fast_intersects(bb,cc) and positive(p,q)),
                    "new atom intersects untouched verified collider")


def point_on(a,b,p):
    x,z=b[0]-a[0],b[1]-a[1]
    u,v=p[0]-a[0],p[1]-a[1]
    return x*v==z*u and 0<=x*u+z*v<=x*x+z*z


def authoritative_shortest(rows):
    streets={r[2]:(*map(coords,r[5].split(";")),int(r[4])) for r in rows if r[:2]==["S","1"]}
    graph=defaultdict(list)
    for key,(a,b,w) in streets.items():
        pts=sorted({a,b,*(p for p in (AUTHORED_START,HILL) if point_on(a,b,p))})
        for u,v in zip(pts,pts[1:]):
            if all(-110000<=x<=-80000 and 40000<=z<=60000 for x,z in (u,v)):
                length=math.isqrt((u[0]-v[0])**2+(u[1]-v[1])**2)
                graph[u].append((length,v,key))
                graph[v].append((length,u,key))
    todo=[(0,AUTHORED_START,())]
    seen=set()
    while todo:
        length,p,trail=heapq.heappop(todo)
        if p in seen:continue
        seen.add(p)
        if p==HILL:
            return streets,[(AUTHORED_START,None),*trail],length
        for cost,q,k in graph[p]:
            if q not in seen:heapq.heappush(todo,(length+cost,q,(*trail,(q,k))))
    raise ValueError("no authored street chain within original retained C1 rectangle")


def physical_corridor(a,b,source,tiles,obstacles,cut_poly,street=None):
    poly=swept(a,b,60)
    # Bind a walked segment to its authored road envelope without pretending a
    # runtime pavement/sidewalk asset already exists along the whole route.
    if street:
        u,v,w=street
        corridor=swept(u,v,w//2)
        require(all(not outside(corridor,p) for p in poly),"witness leaves authored road strip")
    x,z=b[0]-a[0],b[1]-a[1]
    ll=x*x+z*z
    require(ll>0,"degenerate route edge")
    low,high,wet,_=support(source.tiles[-1,0],poly)
    require(not wet,"natural water/flood in candidate strip")
    for key in cells(poly):
        cx,cz=key
        coverage=[(cx*10000,cz*10000),((cx+1)*10000,cz*10000),
                  ((cx+1)*10000,(cz+1)*10000),(cx*10000,(cz+1)*10000)]
        if not positive(poly,coverage):continue
        require(key in tiles,"witness leaves inherited C1 window")
        require(not any(positive(poly,p) for _,p in source.lots.get(key,())),"witness cuts authored lot")
        for p,_y,gx,gz,wet in source.triangles(key):
            if not positive(poly,p):continue
            require(not wet and (gx*x+gz*z)**2*1000**2 <= (120*10000)**2*ll and
                    (gx*z-gz*x)**2*1000**2 <= (250*10000)**2*ll,"route slope outside preflight")
    require(not positive(poly,cut_poly),"street witness enters authored terrain cut")
    pp=[(u*DEN,v*DEN) for u,v in poly]
    rr=bbox(pp)
    for box,key,l,h in obstacles:
        require(not (low-1<h and l<high+212 and fast_intersects(rr,box) and positive(pp,key)),
                "street corridor obstructed by exact geometry")
    return {"source_ground_range_cm":[str(low),str(high)]}


def outside(poly,p):
    sign=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        sign.append((b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0]))
    return min(sign)<0<max(sign)


def c1_height(point,tiles):
    x,z=point
    key=(x//10000,z//10000)
    record=tiles[key]
    raw=base64.b64decode(record["record_b64"],validate=True)
    require(len(raw)==1057 and struct.unpack_from("<qq",raw,34)==key,"wrong C1 height carrier")
    ix,u=divmod(x-key[0]*10000,1000)
    iz,v=divmod(z-key[1]*10000,1000)
    y=struct.unpack_from("<121q",raw,87)
    k=int(iz)*11+int(ix)
    a,b,c,d=y[k],y[k+1],y[k+11],y[k+12]
    if u+v<=1000:
        return Fraction(a*(1000-u-v)+b*u+c*v,1000)
    return Fraction(b*(1000-v)+c*(1000-u)+d*(u+v-1000),1000)


def read_pins(historic,hillzip,raw,assign,cohort,carrier):
    # Use unchanged exact portable source producers; generated bytes authenticated
    # before any geometry is used. Don't read cookies, state or alter releases.
    sys.path.insert(0,str(historic/"source/metro"))
    try:
        shell,house=importlib.import_module("export_bound_historic_entry").build(raw,assign,cohort)
    finally:
        sys.path.pop(0)
    with ZipFile(hillzip) as pack:
        for sub,role in (("upper","export_dev_hillside_living_floor"),("cut","export_dev_hillside_excavation")):
            member=next(p for p in pack.namelist() if p.endswith(f"/source/{sub}/{role}.py"))
            sys.path.insert(0,str(hillzip.absolute())+"/"+member.rsplit("/",1)[0])
            try:
                prov=importlib.import_module("export_dev_hillside_podval")
                if sub=="upper":
                    lower=prov.build(raw,assign,carrier)
                    upper=importlib.import_module(role).build(raw,assign,carrier)
                else:
                    cut=importlib.import_module(role).build(raw,assign,carrier)
            finally:
                sys.path.pop(0)
    require([sha(canonical(v)) for v in (shell,house,lower,upper,cut)]==[BASE08,HOUSE08,LOWER,UPPER,CUT],
            "active specialized input hash mismatch")
    return shell,house,lower,upper,cut


def run(west,historic,hillzip):
    src=west/"source"
    inp=west/"player/successor-input"
    raw=(src/"source47.zip").read_bytes()
    ar=(src/"assignments.tsv").read_bytes()
    cohort=(src/"tools/metro/agc2-cluster-index.json").read_bytes()
    en=(inp/"agc3-ensemble-index.json").read_bytes()
    carrier=(inp/"dev-terrain.json").read_bytes()
    require([sha(p) for p in (raw,ar,en,carrier)]==[ARCHIVE,ASSIGN,EN,CARRIER],"wrong exact city source")
    require((historic/"player/successor-input/dev-terrain.json").read_bytes()==carrier,"HEN3 carrier differs")
    with ZipFile(hillzip) as h:
        file=next(x for x in h.namelist() if x.endswith("/hillside/player/successor-input/dev-terrain.json"))
        require(h.read(file)==carrier,"HCL1 carrier differs")
    shell,house,lower,upper,cut=read_pins(historic,hillzip,raw,ar,cohort,carrier)
    ci=json.loads(carrier)
    ei=json.loads(en)
    require(ci["experimental_source_world_id"]==ei["terrain_source_world_id"]==WORLD and ei["planning_context"]==PLAN,
            "not same develop-outside main plan/WorldId")
    tiles={tuple(c["chunk"]):c for c in ci["chunks"]}
    require(len(tiles)==8 and all(sha(base64.b64decode(x["record_b64"]))==x["raw_sha256"] for x in tiles.values()),
            "untrusted inherited C1 records")
    ckey=tuple(cut["target_chunk"])
    require(ckey==(-9,5) and tiles[ckey]["raw_sha256"]==cut["immutable_target_natural_record_sha256"],
            "wrong original terrain cut tile")
    mask=lower["terrain_cut_requirement"]["cut_mask_xz_cm"]
    cut_poly=[tuple(p) for p in mask]
    _,_,_,load=open_ensemble(raw,ar,cohort)
    neighbor=[]
    exact08=None
    for record in ei["parcels"]:
        p=record["parcel_id"]
        shape,_=load(p)
        require(sha(canonical(shape))==record["raw_sha256"],"foreign baseline parcel")
        shape=shape.get("civic",shape)
        s=shape["raw_development_collision_solids"]
        if p==house["parcel_id"]:
            exact08=s
            require(record["raw_sha256"]==BASE08,"HEN3 isn't exactly same parcel base")
        else:
            require(p!=upper["parcel_id"],"doubled hillside parcel")
            neighbor.extend(s)
    require(exact08==shell["raw_development_collision_solids"],"different 08da source base")
    removed=house["removed_collider_record_sha256"]
    retained=[s for s in exact08 if sha(canonical(s)) not in removed]
    require(len(exact08)-len(retained)==2 and len(house["doors"])==16,"unexpected same parcel replacement")
    henstatic=retained+house["raw_development_collision_solids"]
    leaves=[s for d in house["doors"] for state in ("open","closed")
            for s in d["state_payloads"][state]["raw_development_collision_solids"]]
    bank_static=lower["raw_development_collision_solids"]+upper["raw_development_collision_solids"]
    n=cached(neighbor)
    h=cached(henstatic+leaves)
    b=cached(bank_static)
    disjoint(h,n);disjoint(b,n);disjoint(h,b)
    cutnum=[(x*DEN,z*DEN) for x,z in cut_poly]
    cbb=bbox(cutnum)
    require(not any(fast_intersects(cbb,bb) and positive(cutnum,p) for bb,p,*_ in [*n,*h]),
            "terrain cut crosses another source building footprint")
    road=build_street(raw,ar,cohort)
    require(sha(canonical(road))==ROAD_PIN,"wrong western street mesh")
    fine=[(Fraction(p[0]),Fraction(p[2])) for p in road["positions_xyz_rational_cm"]]
    require(not any(positive(cut_poly,[fine[i],fine[j],fine[k]]) for i,j,k,_ in road["triangles_with_material"]),
            "hillside cut intersects exact rendered west street")
    with ZipFile(src/"source47.zip") as zz:
        rows=[r.split("\t") for r in zz.read("-1_0/metro.tsv").decode().splitlines()]
    streets,authored,original=authoritative_shortest(rows)
    witness=[(x,min(z,59900)) for (x,z),_ in authored]
    witness[0]=START
    base=Source(raw,(-1,0),(0,0))
    obstacles=n+h+b
    route_proof=[]
    for a,b,(_,key) in zip(witness,witness[1:],authored[1:]):
        route_proof.append({"a_xz_cm":a,"b_xz_cm":b,"authored_street_id":key,
                            **physical_corridor(a,b,base,tiles,obstacles,cut_poly,streets[key])})
    # Verified west pavement centerline segment 0 intersects x=-100000
    # at z=49062.5. Its 9.375m continuation to authored junction is explicitly
    # natural, not burned into a fictitious street record.
    w0=(-100000,Fraction(98125,2))
    join=(-100000,50000)
    require(any(positive(swept(w0,join,1),[fine[i],fine[j],fine[k]])
                for i,j,k,_ in road["triangles_with_material"]),"west cap not on exact paved mesh")
    approach_key=authored[1][1]
    physical_corridor(w0,join,base,tiles,obstacles,cut_poly)
    physical_corridor(join,START,base,tiles,obstacles,cut_poly,streets[approach_key])
    short_points=[START,join,(-97500,50000),(-95000,50000),(-92500,47500),
                  (-92500,50000),(-87500,50000),HILL]
    short=[]
    for a,b in zip(short_points,short_points[1:]):
        if (a,b)==((-92500,50000),(-87500,50000)):
            key=None
        else:
            key=min(key for key,(u,v,w) in streets.items() if all(point_on(u,v,p) for p in (a,b)))
        short.append({"a_xz_cm":a,"b_xz_cm":b,"authored_street_id":key,
                      **physical_corridor(a,b,base,tiles,obstacles,cut_poly,streets.get(key))})
    out={"schema":SCHEMA,"source_planning_context":PLAN,"immutable_source_world_id":WORLD,
         "natural_carrier_raw_sha256":CARRIER,"retained_original_c1_hashes":{str(k):t["c1_record_hash"] for k,t in sorted(tiles.items())},
         "same_world_separate_runtime":True,"runtime_or_traversal_accepted":False,
         "placement":{"untouched_verified_parcels":len(ei["parcels"])-1,"same_08da_by_base_raw":BASE08,
                      "HEN3_geometry_sha256":HOUSE08,"HEN3_removed_exact_decks":len(exact08)-len(retained),
                      "HEN3_added_static":len(house["raw_development_collision_solids"]),
                      "HEN3_added_doors_per_state":len(house["doors"]),
                      "HCL1_source":{"cut_sha256":CUT,"upper_sha256":UPPER,"lower_sha256":LOWER,
                                     "target_c1_chunk":ckey,"original_tile_to_replace_once":tiles[ckey]["raw_sha256"]},
                      "geometry_overlap_across_packages":False},
         "exact_west_mesh":ROAD_PIN,"west_to_HEN3_natural_connector":{"start_xz_cm":[str(x) for x in w0],
            "join_xz_cm":join,"HEN3_street_xz_cm":START,"length_plan_cm":"4373/2","first_part":"natural path, not pavement"},
         "HEN3_to_HCL1_existing_street_chain_length_before_north_offset_cm":original,
         "HEN3_to_HCL1_total_witness_length_cm":sum(math.isqrt((a[0]-b[0])**2+(a[1]-b[1])**2)
                                                 for a,b in zip(witness,witness[1:])),
         "HEN3_to_HCL1_witness":route_proof,
         "retained_C1_center_witness_xzy_cm":[[x,z,str(c1_height((x,z),tiles))] for x,z in witness],
         "shorter_natural_alternate_planar_length_cm":sum(math.isqrt((a[0]-b[0])**2+(a[1]-b[1])**2)
                                                       for a,b in zip(short_points,short_points[1:])),
         "shorter_natural_alternate_segments":short,
         "scope":"authored planning street IDs and exact surveyed dry natural support, not proof that the full 285 m currently has rendered pavement",
         "runtime_blockers":["atomic tile surface replacement once in (-9,5), retained original edge identity",
                             "HEN3 remove original 2 exact decks, never duplicate 08da; leaves transactional",
                             "independently verified old mid count 3516 +126 HEN3 > 3600 limit even before HCL1",
                             "bounded window re-partition + same-pose controller and browser traversal still required"]}
    out["content_sha256"]=digest(b"STRATA/west-same-world-geometry-preflight/dev1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("west_portable_root","historic_front_root","hillside_portable_zip"):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(canonical(run(a.west_portable_root,a.historic_front_root,a.hillside_portable_zip)).decode())
