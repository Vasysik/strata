"""EWG1: optional fictional electrical graph; no release/runtime/power mutation.
Coordinates in the positive fixture are abstract scene units, not engineering data.
"""
import argparse, collections, gzip, hashlib, io, json, zipfile
from fractions import Fraction as F
from pathlib import Path

HERE = Path(__file__).resolve().parent
WEST = {"cyl": "b692a8c8ab4ea8e1aa6e25112393e5bca2a2c68668ee8a014dbfa9fbd2ae455c",
        "lg": "df01f8875fcc8709cb0d16c4cdeec265f2bf892d5e7981adca62eeb48c906548",
        "pack": "f475c407fbe4197bf1ce852bb1379c621e1b53f2d556f64b5c629c6d4155c52f",
        "house2": "9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89",
        "house1": "6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402",
        "archive": "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17",
        "assign": "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"}
XPORT = "overhead-support"
ROLES = {"utility-source", "dwelling"}
def need(q, why):
    if not q: raise ValueError(why)
def digest(b): return hashlib.sha256(b).hexdigest()
def pinned(b, k):
    need(digest(b) == WEST[k], "wrong source: "+k)
    return b
def whole(v): return type(v) is int
def era(v): return whole(v) and 0 <= v <= 255
def dates(a, b): return era(a) and (b is None or era(b) and a < b)
def inside(p, box): return all(x<=s<=y for s,x,y in zip(p,box[0],box[1]))
def isvec(q): return len(q)==3 and all(whole(x) for x in q)
def isbox(q):
    return len(q)==2 and all(isvec(x) for x in q) and all(a<=b for a,b in zip(*q))
def segment_hits(a,b,box):
    """Closed exact slab test, no sampling at path crossings."""
    enter, leave=F(0),F(1)
    for x,y,lo,hi in zip(a,b,*box):
        if x==y:
            if x<lo or x>hi: return False
            continue
        u,v=sorted([F(lo-x,y-x),F(hi-x,y-x)])
        enter,leave=max(enter,u),min(leave,v)
        if enter>leave: return False
    return True
def inside_epoch(birth, end, now): return birth <= now and (end is None or now < end)
def uniq(records):
    out={x["id"]:x for x in records}
    need(len(out)==len(records) and all(isinstance(k,str) and k for k in out),"duplicate or empty id")
    return out
def line(a,b,drop):
    # This piecewise linear polyline IS the emitted art, not samples of a hidden curve.
    return [[F(x*(8-i)+y*i,8)-(F(drop*i*(8-i),16) if j==1 else 0)
             for j,(x,y) in enumerate(zip(a,b))] for i in range(9)]
def outward(p, toward):
    pt, box, (ax, sign) = p["xyz"],p["support_box"],p["face"]
    return (inside(pt,box) and ax in (0,2) and sign in (-1,1) and
            pt[ax]==box[int(sign==1)][ax] and (toward[ax]-pt[ax])*sign>0)
def valid_anchor(p):
    return isvec(p["xyz"]) and isbox(p["support_box"]) and len(p["face"])==2 and all(whole(x) for x in p["face"])
def evidence(events, event, verb, t, subjects):
    e=events.get(event)
    return (e is not None and era(e["epoch"]) and e["epoch"]==t and e["type"]==verb
            and sorted(e["subjects"])==sorted(subjects))
def model(doc,now):
    need(era(now) and doc["scope"]=="TEST-ONLY/fictional", "untrusted scenario scope or epoch")
    hosts, ports, edges, events=map(uniq,[doc["hosts"],doc["ports"],doc["edges"],doc["events"]])
    for h in hosts.values():
        need(h["role"] in ROLES and dates(h["born"],h["removed"]) and
           evidence(events,h["birth_event"],"host-built",h["born"],[h["id"]]),"host role/birth")
        if h["removed"] is not None:
            need(evidence(events,h.get("removal_event"),"host-removed",h["removed"],[h["id"]]),"host removal")
    for p in ports.values():
        h=hosts.get(p["host"])
        need(h is not None and dates(p["born"],p["removed"]) and
             inside_epoch(h["born"],h["removed"],p["born"]) and valid_anchor(p) and
             evidence(events,p["install_event"],"support-installed",p["born"],[p["id"],h["id"]]),"support identity/geometry")
        if p["removed"] is not None:
            need(evidence(events,p.get("removal_event"),"support-removed",p["removed"],[p["id"]]),"support removal")
    survey=doc["survey"]; need(isbox(survey["volume"]) and all(isbox(x["box"]) for x in survey["avoid"]),"survey geometry")
    boxes=uniq(survey["avoid"]); admitted=[]; denied={}; active=[]; segments={}
    def decline(key,msg): denied[key]=msg
    for i,e in sorted(edges.items()):
        a,b=ports.get(e["from"]),ports.get(e["to"])
        if a is None or b is None: decline(i,"missing-port"); continue
        A,B=hosts[a["host"]],hosts[b["host"]]; hs=[A["id"],B["id"]]
        born,retired,removed=e["built"],e["retired"],e["removed"]
        if not (dates(born,retired) and dates(born,removed) and
                (retired is None or removed is None or retired<=removed) and
                evidence(events,e["project"],"shared-frontage-lighting",born,[i,*hs]) and
                evidence(events,e["construction"],"span-attached",born,[i,a["id"],b["id"]]) and
                (retired is None or evidence(events,e.get("retirement"),"service-ended",retired,[i])) and
                (removed is None or evidence(events,e.get("removal"),"span-removed",removed,[i]))):
            decline(i,"missing-dated-purpose-or-construction"); continue
        if not inside_epoch(born,removed,now): decline(i,"not-built-or-removed"); continue
        if not (A!=B and B["role"]=="dwelling" and type(B["demand"]) is int and B["demand"]>0
                and all(p["role"]==XPORT for p in (a,b))):
            decline(i,"incompatible-demand-or-anchor-role"); continue
        if not all(inside_epoch(o["born"],o["removed"],t) for o in (a,b,A,B) for t in (born,now)):
            decline(i,"host-or-anchor-unavailable"); continue
        if not (survey.get("completeness")=="bounded-complete" and survey.get("dry") is True
                and dates(survey["from"],survey["until"]) and inside_epoch(survey["from"],survey["until"],now)):
            decline(i,"wet-unknown-or-stale-survey"); continue
        if not whole(e["art_drop"]) or e["art_drop"]<0 or not outward(a,b["xyz"]) or not outward(b,a["xyz"]):
            decline(i,"no-outward-span"); continue
        path=line(a["xyz"],b["xyz"],e["art_drop"])
        if not all(inside(v,survey["volume"]) for v in path): decline(i,"outside-survey"); continue
        hits=[key for key,v in sorted(boxes.items()) if any(segment_hits(c,d,v["box"]) for c,d in zip(path,path[1:]))]
        if hits: decline(i,"blocked:"+",".join(hits)); continue
        hist=retired is not None and now>=retired
        admitted.append({"id":i,"from":A["id"],"to":B["id"],"phase":"retired-attached" if hist else "attached",
                         "construction":e["construction"],"purpose":e["project"]})
        segments[i]=[[str(x) for x in v] for v in path]
        if not hist: active.append((a["id"],b["id"]))
    # Directed graph reachability: closed cycles or disconnected edges do not invent supply.
    # A building is not an implicit bus: crossing between two of its supports or
    # reaching its lamp requires its own contemporaneous internal-service event.
    loads=[]
    for f in doc["services"]:
        h=hosts.get(f["host"]); ps=[ports.get(i) for i in f["ports"]]; birth,end=f["born"],f["closed"]
        if not (h and h["role"]=="dwelling" and f["role"] in ("load","through") and
                len(ps)==(1 if f["role"]=="load" else 2) and len(set(f["ports"]))==len(ps) and
                all(x and x["host"]==h["id"] and x["role"]==XPORT for x in ps) and
                dates(birth,end) and inside_epoch(birth,end,now) and
                all(inside_epoch(o["born"],o["removed"],t) for o in [*ps,h] for t in (birth,now)) and
                evidence(events,f["event"],"bind-"+f["role"],birth,[h["id"],*f["ports"]]) and
                (end is None or evidence(events,f.get("closure"),"end-"+f["role"],end,[h["id"],*f["ports"]]))): continue
        if f["role"]=="load": loads.append((ps[0]["id"],h["id"]))
        else: active.append(tuple(f["ports"]))
    seeds=set()
    for s in doc["sources"]:
        h=hosts.get(s["host"]); p=ports.get(s["port"]); on,off=s["on"],s["off"]
        if not (h and p and p["host"]==h["id"] and p["role"]==XPORT and h["role"]=="utility-source" and dates(on,off) and
                all(inside_epoch(o["born"],o["removed"],t) for o in (h,p) for t in (on,now)) and
                evidence(events,s["commission"],"source-commissioned",on,[h["id"],p["id"]]) and
                (off is None or evidence(events,s.get("shutdown"),"source-closed",off,[h["id"],p["id"]])) and
                inside_epoch(on,off,now)): continue
        seeds.add(p["id"])
    todo=list(sorted(seeds)); reachable=set(todo)
    while todo:
        here=todo.pop()
        for src,dst in active:
            if src==here and dst not in reachable: reachable.add(dst); todo.append(dst)
    eligible=sorted({h for p,h in loads if p in reachable})
    return {"schema":"STRATA_DEV_EWG1","scope":doc["scope"],"epoch":now,"model_spans":admitted,
            "refused":denied,"polyline_xyz_exact":segments,"scenario_supplied_dwellings":eligible,
            "runtime_light_emission":0,"runtime_meshes":0,"world_mutated":False}
def xz(s): return [tuple(map(int,t.split(","))) for t in s.split(";")]
def west(cyl,lg,pack,second):
    c=json.loads(pinned(cyl,"cyl")); g=json.loads(pinned(lg,"lg"))
    with zipfile.ZipFile(io.BytesIO(pinned(pack,"pack"))) as f:
        one=json.loads(pinned(f.read("agw2-house-b481.json"),"house1"))
        ass=pinned(f.read("assignments.tsv"),"assign").decode().splitlines()
        archive=pinned(f.read("source47.zip"),"archive")
    with zipfile.ZipFile(io.BytesIO(archive)) as f: rows=[x.split("\t") for x in f.read("-1_0/metro.tsv").decode().splitlines()]
    H,=[r for r in rows if r[0]=="H"]; lots={r[2]:r for r in rows if r[0]=="L"}
    assign={r[2]:r for l in ass if (r:=l.split("\t"))[0]=="A"}
    two=json.loads(pinned(second,"house2")); hs=[]
    need(c["plan_context"]==g["source"]["planning_context"]==H[2] and
        c["parcel"]==one["parcel_id"] and c["event"]==one["assignment_id"] and
        all(not g[k] for k in ["physical_admission","world_mutated","public_network"]), "context mismatch")
    for h in (one,two):
        lot=lots[h["parcel_id"]]; a=assign[lot[2]]
        need(h["assignment_id"]==a[1] and h["source_street_id"]==a[3]==lot[3] and
              lot[5]==a[7]=="housing" and a[11]==lot[6] and int(lot[4])==int(a[6])==h["source_epoch"],"binding")
        roles=collections.Counter(o["role"] for o in h["raw_development_collision_solids"])
        door,=[d for d in h["doors"] if d["name"]=="entry-building"]
        hs.append({"parcel":lot[2],"historic_demand_slots":int(lot[6]),"birth_epoch":int(lot[4]),
            "housing_event":a[1],"street":lot[3],"door":door["door_id"],"fixed_entry_reveals":roles["external-door-fixed-reveal"],
            "overhead_support_records":roles[XPORT],"mouth_xz_cm":list(xz(lot[-1])[-1])})
    lamp,=[item for item in c["objects"] if item["role"]=="door-luminaire"]
    need(lamp["operation"]=="off" and lamp["supply"]=="unverified","CYL1 authority changed")
    a,b=[h["mouth_xz_cm"] for h in hs]
    overlap=[]
    for lid,lot in sorted(lots.items()):
        if lid in [h["parcel"] for h in hs]: continue
        p=xz(lot[7]); bb=[tuple(fn(t[k] for t in p) for k in range(2)) for fn in (min,max)]
        if segment_hits(a,b,bb): overlap.append(lid)
    def cross(a,b,p): return (b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
    def intersect(a,b,c,d):
        return all(max(min(a[k],b[k]),min(c[k],d[k]))<=min(max(a[k],b[k]),max(c[k],d[k])) for k in (0,1)) and (cross(a,b,c)*cross(a,b,d)<=0 and cross(c,d,a)*cross(c,d,b)<=0)
    streets=sorted(r[2] for r in rows if r[0]=="S" and
                   any(intersect(a,b,u,v) for u,v in zip(xz(r[5]),xz(r[5])[1:])))
    return {"schema":"STRATA_DEV_EWG1_WEST","scope":"two specific west housing exports only","pins":WEST,
            "planning_context":H[2],"houses":hs,"west_lot_roles":dict(sorted(collections.Counter(r[5] for r in lots.values()).items())),
            "straight_mouth_to_mouth_lot_envelope_screen":overlap,
            "straight_mouth_to_mouth_crossed_street_centrelines":streets,
            "screen_scope":"XZ conservative lot envelopes and exact planned street centrelines only; not a cable, solid, 3D clearance or approved route",
            "modelled_fixture":{"id":lamp["id"],"host":c["parcel"],"operation":lamp["operation"],"supply":lamp["supply"]},
            "lg1_machine_state_observed":g["present_abandoned_world"]["machine_state_observed"],
            "missing":["two compatible overhead supports","dated shared purpose and observed attachment",
                       "dry clear 3D span survey","dated supply source"],
            "west_spans":[],"verified_energized_sites":[],"runtime_light_emission":0,"runtime_meshes":0,"world_mutated":False}
def run_west():
    return west((HERE.parent/"cyl1/west-frontage-receipt.json").read_bytes(),
                (HERE/"west-lg1-receipt.json").read_bytes(),(HERE.parent/"cyl1/fixture-cyl1.zip").read_bytes(),
                gzip.decompress((HERE/"house-736c.json.gz").read_bytes()))
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("--test-epoch",type=int)
    args=p.parse_args()
    o=run_west() if args.test_epoch is None else model(json.loads((HERE/"test-courtyard.json").read_bytes()),args.test_epoch)
    print(json.dumps(o,indent=2,sort_keys=True))
