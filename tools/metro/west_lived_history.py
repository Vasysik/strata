#!/usr/bin/env python3
"""Bind inspect-only fictional traces to exact West source, never to inferred occupancy."""
from hashlib import sha256
from pathlib import Path
from fractions import Fraction as F
import json
import sys

D=1_000_000
CASES={
    "b481": ("acad7fe785e0b06024b200b4c3613303267b594fc345762cf8afd6088b2b35da",
             "6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402",
             "broad-separated-wet-two-room", "01-kitchen", 137,
             "sink-worktop-and-stove-run", 0, "Рабочие смены",
             "На торце столешницы карандашом выведены дни недели и время. В строке за четверг: «Термос у двери. Вторая смена»."),
    "736c": ("b33c86c168dd7d34921499a32d296a2436748dd00379dc435b7a4a7d9e833597",
             "9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89",
             "deep-two-room-with-pantry", "01-pantry", 140,
             "dry-service-shelving", 1, "Отложить до зимы",
             "К краю полки приклеены бумажные ярлыки от банок: «крыжовник», «смородина», «не открывать до зимы». Последняя надпись повторена уже другим почерком."),
}

def require(condition, reason):
    if not condition:
        raise ValueError(reason)

def canonical(value):
    return json.dumps(value,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode()

def digest(content):
    return sha256(content).hexdigest()

def box(p):
    require(p["xz_denominator"] == D, "unexpected-rational-scale")
    xs,zs=zip(*p["corners_xz_numerator_cm"])
    y,Y=p["y_range_cm"]; x,z,X,Z=min(xs),min(zs),max(xs),max(zs)
    # These are genuine rectangular prisms, not a proof from approximate mesh bounds.
    require(set(zip(xs,zs))=={(x,z),(x,Z),(X,z),(X,Z)}, "nonrectangular-prism")
    return F(x,D),F(z,D),F(y),F(X,D),F(Z,D),F(Y)

def overlaps(a,b):
    return all(a[i]<b[i+3] and a[i+3]>b[i] for i in range(3))

def ray_hit(eye,target,b):
    lo,hi=F(0),F(1)
    for i,(p,q) in enumerate(zip(eye,target)):
        if p==q:
            if not b[i]<=p<=b[i+3]:
                return False
            continue
        a,c=sorted(((b[i]-p)/(q-p),(b[i+3]-p)/(q-p)))
        lo,hi=max(a,lo),min(c,hi)
    return lo<=hi

def numerator(p):
    require(all((i*D).denominator==1 for i in p), "coordinate-rounding")
    return [int(i*D) for i in p]

def bind(short,base_raw,overlay_raw):
    base_pin,overlay_pin,mode,room,fixture_i,fixture_role,side,title,body=CASES[short]
    require(digest(base_raw)==base_pin, "base-authentication")
    require(digest(overlay_raw)==overlay_pin, "overlay-authentication")
    base,h=json.loads(base_raw),json.loads(overlay_raw)
    d=base["decision"]; parcel=base["parcel_id"]
    require(parcel.startswith(short) and parcel==h["parcel_id"] and
            h["base_raw_sha256"]==base_pin and h["mode"]==mode and
            h["assignment_id"]==d["assignment_id"] and h["base_decision_id"]==d["decision_id"] and
            h["source_street_id"]==d["street_id"] and h["source_nature_sha256"]==d["source_nature_sha256"] and
            h["source_epoch"]==d["source_epoch"]==2 and d["purpose"]=="housing",
            "source-provenance")
    remove=set(h["removed_collider_record_sha256"])
    old=[(digest(canonical(p)),p) for p in base["raw_development_collision_solids"]]
    require(len(remove)==4 and remove<=set(k for k,_ in old), "superseded-collider-provenance")
    own=h["raw_development_collision_solids"]
    fixture=own[fixture_i]
    require(fixture["role"]==fixture_role, "fixture-affordance")
    all_solids=(own+[p for k,p in old if k not in remove]+
           [p for door in h["doors"] for p in door["state_payloads"]["open"]["raw_development_collision_solids"]])
    bounds=[box(p) for p in all_solids]
    rx,rz,y,kind=h["apartment_routes"][1][room][-1]
    require(kind=="room-entry", "missing-room-route")
    px,pz=F(rx,D),F(rz,D)
    x,z,y0,X,Z,Y=bounds[fixture_i]
    require(y0==y and x<=px+30 and X>=px-30, "fixture-story-floor")
    stance=(px,z-75 if side==0 else Z+75,F(y))
    swept=(px-30,min(pz,stance[1])-30,y,px+30,max(pz,stance[1])+30,y+205)
    require(not any(overlaps(swept,b) for b in bounds), "standing-or-approach-obstructed")
    support=[i for i,b in enumerate(bounds[:len(own)]) if
        own[i]["role"]=="bearing-deck-with-framed-core" and b[5]==y and
        all(b[j]<=swept[j] and b[j+3]>=swept[j+3] for j in (0,1))]
    require(len(support)==1, "continuous-support-missing")
    anchor=((x+X)/2,z+4 if side==0 else Z-4,Y)
    eye=(stance[0],stance[1],stance[2]+163)
    require(sum((p-q)**2 for p,q in zip(eye,anchor))<=160**2, "reach-exceeded")
    require([i for i,b in enumerate(bounds) if ray_hit(eye,anchor,b)]==[fixture_i], "anchor-occluded")
    room_leaf=[p for p in h["doors"] if p["name"]==room]
    require(len(room_leaf)==1,"room-leaf-not-unique")
    closed=[box(p) for p in room_leaf[0]["state_payloads"]["closed"]["raw_development_collision_solids"]]
    require(not any(overlaps(swept,b) for b in closed), "closed-leaf-inspection-zone-overlap")
    ax,az,ay,_=h["apartment_routes"][1][room][-2]
    ax,az=F(ax,D),F(az,D)
    require(ay==y and (ax==px or az==pz),"room-door-crossing-not-axis")
    ingress=(min(ax,px)-30,min(az,pz)-30,y,max(ax,px)+30,max(az,pz)+30,y+205)
    require(any(overlaps(ingress,b) for b in closed),"closed-leaf-does-not-gate-room-ingress")
    return {
        "inspection_id":digest(canonical(["WEST_LIVED_INSPECTIONS_V1",parcel,room,fixture_role])),
        "parcel_id":parcel,"source": {"assignment":h["assignment_id"],"decision":d["decision_id"],
            "nature_sha256":d["source_nature_sha256"],"street":d["street_id"],
            "base_sha256":base_pin,"overlay_sha256":overlay_pin,"epoch":d["source_epoch"],"use":d["purpose"]},
        "fictional_trace":{"title_ru":title,"text_ru":body,"historical_occupant_claim":False},
        "placement":{"floor":1,"room_id":room,"fixture_role":fixture_role,"fixture_index":fixture_i,
            "fixture_sha256":digest(canonical(fixture)),"deck_index":support[0],
            "anchor_xzy_numerator_cm":numerator(anchor),"stance_xzy_numerator_cm":numerator(stance),
            "route_end_xzy_numerator_cm":numerator((px,pz,F(y))),"denominator":D,
            "room_door_id":room_leaf[0]["door_id"]},
        "requirements":["matching-render-physics-revision","same-room-and-floor","real-reachable-inspection",
                        "no-interaction-through-closed-leaf"],
        "runtime_admitted":False,"adds_collision_or_state":False,
    }

if __name__=="__main__":
    check=sys.argv[-1:]==["--verify-tamper"]
    if check: sys.argv.pop()
    if len(sys.argv)!=5: raise SystemExit("usage: west_lived_history.py B481_BASE B481_OVERLAY 736C_BASE 736C_OVERLAY")
    data=[Path(p).read_bytes() for p in sys.argv[1:]]
    if check:
        for name,(b,o) in zip(CASES,(data[:2],data[2:])):
            for i,(base,overlay) in enumerate(((b+b" ",o),(b,o+b" "))):
                try: bind(name,base,overlay)
                except ValueError as exc:
                    require(str(exc)==("base-authentication","overlay-authentication")[i],"tamper-wrong-failure")
                else: raise ValueError("tamper-accepted")
        print("PASS four byte tamper controls",file=sys.stderr)
    print(canonical({"schema":"WEST_LIVED_INSPECTIONS_V1","inspections":[
        bind("b481",*data[:2]),bind("736c",*data[2:])]}).decode())
