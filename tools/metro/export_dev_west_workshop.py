"""On-demand, noncanonical WW1 fitout for the first native western workshop allocation.
No replacement of the city registry, physics runtime, source foundation or admissions.
"""
import argparse
from fractions import Fraction as F
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

from export_dev_exteriors import canonical, positive_overlap
from export_dev_heavy_ensemble import open_ensemble
from export_natural_support import support
from verify_seam_profile import Tile, coords

D=1_000_000
LEDGER="1e8ac43d953737bb572f016aca65521f5561335c663a07864a24079fee3d66f6"
ARCHIVE="1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
ASSIGN="941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
PARCEL="4a692fce4b213225d392c67bd6546b41e800ccd79cc0907819b6056edd7b7ac8"
SHELL="d9469c8b85c9070bbd1e54d4acf7ca802adbe1941f8292dcfa549ee266d5a8e3"
def need(ok,key):
    if not ok: raise ValueError(key)
def sha(b): return hashlib.sha256(b).hexdigest()

def select(raw,assignments,cohort,ledger):
    for b,h,key in ((raw,ARCHIVE,"WEST_ARCHIVE"),(assignments,ASSIGN,"NATIVE_ASSIGNMENTS"),(ledger,LEDGER,"WEST37_LEDGER")):
        need(sha(b)==h,key)
    l=json.loads(ledger)
    need(len(l["parcels"])==37,"WEST_COUNT")
    candidates=[r for r in l["parcels"] if r["purpose"]=="workshop" and r["parcel_id"] in l["cold_shell_parcels"]]
    e={r[2]:r for line in assignments.decode().splitlines()[1:] if (r:=line.split("\t"))}
    def rank(r):
        a=e[r["parcel_id"]];return (int(a[6]),int(a[10]),a[2])
    selected=min(candidates,key=rank)
    p=selected["parcel_id"]
    need(len(candidates)==3 and (p,selected["shell_sha256"])==(PARCEL,SHELL),"WORKSHOP_SELECTION")
    _,_,_,load=open_ensemble(raw,assignments,cohort)
    shell,kind=load(p)
    need(kind==selected["source_form"] and sha(canonical(shell))==SHELL,"GENERATOR_SOURCE")
    dec=shell["decision"]; a=e[p]
    need(a[1]==selected["history"]["actual_assignment_id"]==dec["assignment_id"] and
         a[3]==dec["street_id"] and a[7]==dec["purpose"]=="workshop","NATIVE_USE")
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=[r.split("\t") for r in z.read("-1_0/metro.tsv").decode().splitlines()]
        tile=Tile(z.read("-1_0/nature.bin"),rows[0])
    lot=next(r for r in rows if r[0]=="L" and r[2]==p)
    street=next(r for r in rows if r[0]=="S" and r[2]==a[3])
    others=[list(map(coords,r[7].split(";"))) for r in rows if r[0]=="L" and r[2]!=p]
    return shell,lot,street,tile,others

def poly(rect):
    a,b,c,d=rect
    return [(a,b),(c,b),(c,d),(a,d)]

def bounds(s):
    xy=s["corners_xz_numerator_cm"];dx=s["xz_denominator"]
    xs=[F(p[0],dx) for p in xy]; zs=[F(p[1],dx) for p in xy]
    need(len(set(xs))==len(set(zs))==2,"WORKSHOP_AXIS_FRAME")
    return min(xs),max(zs),max(xs),min(zs)

def prism_mesh(s,material):
    """Same exact, unquantized projected corners for draw and collision (x,z,y)."""
    base=s["corners_xz_numerator_cm"]; lo,hi=s["y_range_cm"]; den=s["xz_denominator"]
    p=[[x/den,z/den,y] for y in (lo,hi) for x,z in base]
    f=[]
    for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
        f.extend(((a,b,c,material),(a,c,d,material)))
    return p,f

def model(s,lot,street,tile,others):
    need(sha(canonical(s))==SHELL,"SHELL_BYTES")
    dec=s["decision"]; y=dec["sill_cm"]; solids=s["raw_development_collision_solids"]
    slab=next(q for q in solids if q["role"]=="base-slab")
    x,z,x1,z1=bounds(slab)
    need(slab["y_range_cm"]==[y-10,y] and dec["levels"]==1,"SOURCE_SLAB")
    W=x1-x;H=z-z1
    foots=[r for r in solids if r["role"]=="terrain-bearing-pier"]
    need(len(foots)==4,"SOURCE_BEARINGS")
    for foot in foots:
        lo,hi,wet,_=support(tile,[(F(a,D),F(b,D)) for a,b in foot["corners_xz_numerator_cm"]])
        need(not wet and foot["y_range_cm"][0]<=lo<=hi<=foot["y_range_cm"][1]==y-10,"PIER_GROUND")
    def xyz(u,v):return (x+u,z-v)
    def std(r):
        a,b,c,d=bounds(r);return (a-x,z-b,c-x,z-d)
    def solid(i,rect,h0,h1,role,m):
        need(rect[0]<rect[2] and rect[1]<rect[3] and h0<h1,"EMPTY_PART:"+i)
        card=[[a*D,b*D] for a,b in [xyz(u,v) for u,v in poly(rect)]]
        need(all(c==int(c) for p in card for c in p),"COORDINATE_PRECISION")
        return {"id":i,"role":role,"kind":"extruded-quad-xzy","material":m,
                "corners_xz_numerator_cm":[list(map(int,p)) for p in card],
                "xz_denominator":D,"y_range_cm":[int(y+h0),int(y+h1)]}
    fixed=[]; doors={}; wells=[]; source_visual=[]
    def add(i,r,h0,h1,role,m):
        v=solid(i,r,h0,h1,role,m);fixed.append(v);return v
    def aperture_wall(i,r,role,m):
        source_visual.append(dict(r,id=i,material=m))
    def wall(k,a,b,c,d,y0,y1):return add(k,(a,b,c,d),y0,y1,"non-loadbearing-partition","dusty-lime-render")
    # Derive all exterior lights and gate opening from the original split wall solids;
    # panels below 140 cm indicate a window, unlike the floor-to-lintel gate.
    walls=[q for q in solids if q["role"]=="wall"]
    for i,r in enumerate(walls):
        aperture_wall("shell-wall-%02d"%i,r,"source-shell-wall","weathered-panel")
    lights=[]
    for r in walls:
        r0,r1=r["y_range_cm"]
        if (r0,r1)!=(y,y+140):continue
        a,b,c,d=std(r)
        lights.append((a,b,c,d))
    tops=[r for r in walls if r["y_range_cm"]==[y+390,y+520]]
    gates=[std(q) for q in tops if std(q) not in lights]
    need(len(gates)==1 and len(lights)==9,"NATIVE_APERTURES")
    gl,front,gr,thick=gates[0]
    need(front==0 and 350<gr-gl<365 and 18<=thick<=21,"SOURCE_GATE")
    # Steel frames/glass installed within the preserved source reveals; nine genuine bays.
    for n,(a,b,c,d) in enumerate(lights):
        horiz=(c-a>d-b);t0,t1=(a,c) if horiz else (b,d)
        mid=((b+d) if horiz else (a+c))/2
        def win(k0,k1,rad):
            return (k0,mid-rad,k1,mid+rad) if horiz else (mid-rad,k0,mid+rad,k1)
        def rail(tag,k0,k1,h0,h1,rad=3,m="oxidised-window-steel"):
            add("bay-%d-%s"%(n,tag),win(k0,k1,rad),h0,h1,"window-frame" if m!="dusty-glass" else "sealed-glazing",m)
        rail("left",t0,t0+5,140,390);rail("right",t1-5,t1,140,390)
        rail("sill",t0+5,t1-5,140,145);rail("head",t0+5,t1-5,385,390)
        midt=(t0+t1)/2
        rail("mullion",midt-2,midt+2,145,385)
        rail("glass-a",t0+5,midt-2,145,385,F(1,2),"dusty-glass")
        rail("glass-b",midt+2,t1-5,145,385,F(1,2),"dusty-glass")
        wells.append({"source_opening_xz_range_local_cm":[float(i) for i in [a,b,c,d]],"sill_cm":140,"head_cm":390})
    # Two explicitly moving, top-hung loading leaves clear the actual jambs.
    center=(gl+gr)/2; v0=math.ceil(thick)+5
    add("gate-track",(gl-185,v0-1,gr+185,v0+10),391,400,"door-support","oxidised-window-steel")
    def sliding(key,states):
        doors[key]={state:[solid(key+"-"+str(i),r,h0,h1,"stateful-door-leaf",m)
                          for i,(r,h0,h1,m) in enumerate(rows)] for state,rows in states.items()}
    w=(gr-gl)/2
    def gate(l,r):return ((l,v0,r,v0+7),0,390,"oxidised-loading-door")
    sliding("loading",{"closed":[gate(gl,center),gate(center,gr)],"open":[gate(gl-w,gl),gate(gr,gr+w)]})
    # Rear bay carries a store and an enclosed service counter. Partition stops under
    # actual slab soffit. Circulation is independent: no back room through another.
    cut=610; wd=16; divide=1140
    side_piers=[std(q) for q in walls if q["y_range_cm"]==[y,y+520]]
    left=next(c for a,b,c,d in side_piers if a==0 and b<=cut<cut+wd<=d)
    right=next(a for a,b,c,d in side_piers if c==W and b<=cut<cut+wd<=d)
    back=next(b for a,b,c,d in side_piers if d==H and a<=divide<divide+wd<=c)
    # interior clear widths: 112 cm; door panels slide across plain wall, not into a shelf.
    for a,c,k in [(left,330,"a"),(442,530,"b"),(710,1190,"c"),(1302,right,"d")]:
        wall("partition-"+k,a,cut,c,cut+wd,0,520)
    # Genuine pass-window to service; fixed glass, with physical breast and lintel.
    wall("counter-breast",530,cut,710,cut+wd,0,105);wall("counter-head",530,cut,710,cut+wd,226,520)
    add("counter-light",(530,cut+7,710,cut+9),105,226,"sealed-glazing","dusty-glass")
    for door,l,h in (("service",330,442),("store",1190,1302)):
        wall(door+"-header",l,cut,h,cut+wd,222,520)
        add(door+"-track",(l-112,cut+17,h,cut+24),223,230,"door-support","oxidised-window-steel")
        def leaf(a,b):return ((a,cut+18,b,cut+23),0,222,"worn-service-timber")
        sliding(door,{"closed":[leaf(l,h)],"open":[leaf(l-112,l)]})
    wall("back-room-divider",divide,cut+wd,divide+wd,back,0,520)
    def fixture(i,r,b,t,role,m): return add(i,r,b,t,role,m)
    # A single repair bench belongs under the daylight bay; a ticket counter
    # and empty shelves express the goods/receipt sequence, with no invented residents.
    def table(i,r,top):
        a,b,c,d=r; fixture(i+"-surface",r,top-5,top,"work-surface","oiled-wood")
        for j,(u,v) in enumerate(((a+3,b+3),(a+3,d-9),(c-9,b+3),(c-9,d-9))):
            fixture(i+"-leg"+str(j),(u,v,u+6,v+6),0,top-5,"furniture-bearing","dull-iron")
    table("daylight-repair-bench",(48,155,128,384),88)
    table("receipt-counter",(530,cut+wd+3,710,cut+wd+53),100)
    for i,(b,d) in enumerate(((708,817),(864,980))):
        for j,(u,v) in enumerate(((1640,b),(1700,b),(1640,d-5),(1700,d-5))):
            fixture("rack%d-post%d"%(i,j),(u,v,u+5,v+5),0,198,"rack-post","dull-iron")
        for h in (24,81,138,192):
            for k in (b,d-5):
                fixture("rack%d-rail%d-%d"%(i,h,k),(1645,k,1700,k+5),h-4,h,"storage-rack-rail","dull-iron")
            fixture("rack%d-tray%d"%(i,h),(1645,b,1700,d),h,h+3,"storage-shelf","oxidised-window-steel")
    # Fixed ordinary shop objects belong to an operation, not a random debris pass.
    # This vice stands on the worktop; the two captive jaws leave a visible throat.
    fixture("vice-base",(64,302,94,334),88,93,"bench-vice","chipped-mill-green")
    fixture("vice-body",(69,307,89,325),93,100,"bench-vice","chipped-mill-green")
    for zn in (307,321):
        fixture("vice-jaw-"+str(zn),(65,zn,93,zn+4),100,106,"bench-vice","oiled-iron")
    # Ticket rail faces the shop (not the service clerk); one faded work slip remains.
    fixture("receipt-board",(718,cut-3,785,cut),125,194,"work-ticket-board","dark-fibreboard")
    fixture("receipt-clip-rail",(723,cut-5,780,cut-3),176,181,"work-ticket-clip","dull-iron")
    fixture("uncollected-ticket",(735,cut-6,753,cut-5),149,178,"work-ticket","yellowed-paper")
    for i,uw in enumerate((12,9,10)):
        fixture("ticket-mark-"+str(i),(738,cut-7,738+uw,cut-6),169-i*5,170-i*5,"work-ticket-ink","faded-indigo")
    # A stock bin sits on the low shelf, open at the top; no phantom solid filling it.
    fixture("stock-bin-base",(1650,728,1695,786),27,30,"stock-bin","old-plywood")
    for tag,r in (("l",(1650,728,1653,786)),("r",(1692,728,1695,786)),
                  ("n",(1653,728,1692,731)),("s",(1653,783,1692,786))):
        fixture("stock-bin-"+tag,r,30,57,"stock-bin","old-plywood")
    # Source geometry has no accepted foot route. Retain the natural public approach
    # until the very last 2m. Build two dry, bearing treads outside the through street.
    ax,ent=map(coords,lot[8].split(";")); a,b=map(coords,street[5].split(";")); roadw=int(street[4])
    need(a[1]==b[1]==ax[1] and min(a[0],b[0])<ax[0]<max(a[0],b[0]) and
         abs(x+center-ent[0])<3 and ax[0]==ent[0] and abs(z-ent[1])<120,"STREET_TO_GATE")
    lane=F(ax[0])-x; footwidth=160
    natural_toe=-200
    tread=[]
    for i,(u0,u1,h) in enumerate(((natural_toe,-100,-7),(-100,0,0))):
        rect=(lane-footwidth//2,u0,lane+footwidth//2,u1)
        card=[xyz(u,v) for u,v in poly(rect)]
        lo,hi,wet,area=support(tile,card)
        need(area>0 and not wet and hi<y+h,"TREAD_NOT_DRY_ABOVE_GROUND")
        need(min(abs(zp-a[1]) for xp,zp in card)>roadw//2,"TREAD_IN_STREET")
        need(not any(positive_overlap(card,other) for other in others),"TREAD_IN_FOREIGN_LOT")
        if i==0: need(0<y+h-lo<=18,"FIRST_RISE")
        add("entry-tread-"+str(i),rect,math.floor(lo)-y-4,h,"ground-bearing-front-tread","scoured-concrete")
        tread.append({"top_cm":y+h,"dry_extrema_cm":[str(lo),str(hi)],"run_cm":u1-u0})
    roadedge=int(z-ax[1]+roadw//2)
    need(roadedge<natural_toe,"NATURAL_STREET_APPROACH")
    card=[xyz(u,v) for u,v in poly((lane-35,roadedge,lane+35,natural_toe))]
    lo,hi,wet,area=support(tile,card);need(area>0 and not wet,"APPROACH_NOT_DRY")
    # Sample the original grid, not a fictional road-surface elevation. Report grade.
    max_grade=F(0); first=None
    for v in range(roadedge,natural_toe+1,20):
        heights=[tile.ground(*xyz(lane+k,v))[0] for k in (-35,0,35)]
        if first is not None:max_grade=max(max_grade,max(abs(q-p) for p,q in zip(first,heights))*F(1000,20))
        first=heights
    need(max_grade<=100,"NATURAL_APPROACH_GRADE")
    # Original plinth/weathered exterior, thin roof and monitor remain where sourced.
    # Only replace weathered-panel triangles with watertight faces of same exact native solids.
    pos=list(s["positions_xzy_cm"]); faces=[t for t in s["triangles_with_material"] if t[3]!="weathered-panel"]
    def append(mesh_p,mesh_f):
        off=len(pos);pos.extend(mesh_p);faces.extend([a+off,b+off,c+off,m] for a,b,c,m in mesh_f)
    for r in source_visual+fixed:append(*prism_mesh(r,r["material"]))
    # The source records base collision without a floor draw and top-only roof.
    for r,high,m in ((slab,True,"scoured-concrete"),(next(q for q in solids if q["role"]=="roof-slab"),False,"soffit-concrete")):
        q=[(a/D,b/D,r["y_range_cm"][int(high)]) for a,b in r["corners_xz_numerator_cm"]]
        append(q,[(0,1,2,m),(0,2,3,m)] if high else [(0,2,1,m),(0,3,2,m)])
    route={"dock":[[round(lane),roadedge],[round(lane),-200],[round(lane),-100],[round(lane),90],[round(lane),420]],
           "bench":[[round(lane),420],[209,420],[209,250]],
           "service":[[round(lane),420],[386,420],[386,795],[577,795]],
           "store":[[round(lane),420],[1246,420],[1246,850],[1495,850]]}
    leafmesh={k:{state:[dict(positions_xzy_cm=p,triangles_with_material=t) for r in records
             for p,t in [prism_mesh(r,r["material"])]] for state,records in states.items()} for k,states in doors.items()}
    ret={"schema":"STRATA_A05_WEST_WORKSHOP_WW1","parcel_id":PARCEL,"ledger_sha256":LEDGER,"source_shell_sha256":SHELL,
         "source_archive_sha256":ARCHIVE,"native_assignments_sha256":ASSIGN,"source_decision_id":dec["decision_id"],
         "native_allocation":{"observed_epoch":dec["source_epoch"],"added_capacity_units":dec["raw_capacity_added"],
                              "assignment_id":dec["assignment_id"],"purpose":dec["purpose"],"street_id":dec["street_id"]},
         "authored_interpretation":"Neighborhood repair workshop: daylight workbench, receipt window, sealed service room, used bench vice, a single uncollected work ticket and one stock bin. Functional conjecture, not observed employment, damage or occupancy history.",
         "room_bounds_local_uv_cm":{"shop_floor":[float(left),30,float(right),cut],"service":[float(left),cut+wd,divide,float(back)],"stock":[divide+wd,cut+wd,float(right),float(back)]},
         "frame":{"origin_xz_cm":[str(x),str(z)],"u_axis":"+x","v_axis":"-z","finished_floor_y_cm":y},
         "route_centers_local_uv_cm":route,"treads":tread,"frontage":{"street_width_cm":roadw,"dry_approach_sampled_max_grade_permille":int(max_grade),
         "basis":"archived continuous terrain to street edge; no rendered carriageway/character-controller admission"},
         "apertures":wells,"doors":doors,"door_state_mesh":leafmesh,"static_mesh":{"positions_xzy_cm":pos,"triangles_with_material":faces,"draw_double_sided":True},
         "material_render":{"dusty-glass":{"transparent":True,"opacity":0.23,"depth_write":False,"pass":"after opaque"}},
         "source_collision":"keep all native solids once; append only fixed_solids + current leaf state",
         "source_draw":"replace selected shell draw with static_mesh; do not overlay original exterior",
         "fixed_solids":fixed,"admissions":{"runtime":False,"controller":False,"history":False,"code_compliance":False}}
    return ret

def inputs(args):
    return [Path(p).read_bytes() for p in args]
def build(*args):
    return model(*select(*args))
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("archive");p.add_argument("assignments");p.add_argument("cohort");p.add_argument("ledger")
    p.add_argument("--out",required=True);a=p.parse_args()
    b=canonical(build(*inputs((a.archive,a.assignments,a.cohort,a.ledger))))
    Path(a.out).write_bytes(b);print(sha(b))

