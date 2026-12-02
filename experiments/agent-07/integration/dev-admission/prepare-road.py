"""Actual A04/A03 road-only regression. No synthetic buildings or terrain."""
import hashlib
import json
import struct
import sys
from pathlib import Path

actual, city, context, out = map(Path, sys.argv[1:])
out.mkdir(parents=True, exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
world="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
hashes=json.loads((actual/"hashes.json").read_text())
assert len(hashes)==220
for name,h in hashes.items():
    assert sha((actual/name).read_bytes())==h,name
receipt=(city/"SHA256SUMS").read_text().splitlines()
assert len(receipt)==18
for line in receipt:
    h,name=line.split(maxsplit=1)
    assert sha((city/name.removeprefix("./")).read_bytes())==h,name
raw=(city/"city.json").read_bytes()
assert sha(raw)=="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
meta=json.loads((context/"development.json").read_text())
assert meta["canonical_world"] is False and meta["source_world"]==world
assert meta["source_city_sha256"]==sha(raw)
assert (context/"context.bin").read_bytes()[8:168]==(actual/"genesis/manifest.bin").read_bytes()
tiles={}
for name in ["east-0.bin","west-0.bin"]:
    b=(actual/"terrain"/name).read_bytes()
    assert len(b)==1600*1057
    for i in range(0,len(b),1057):
        t=b[i:i+1057]
        assert t[:34]==b"\x01\x00"+bytes.fromhex(world)
        x,z,epoch,layer=struct.unpack_from("<qqIB",t,34)
        assert epoch==6 and layer==0 and (x,z) not in tiles
        tiles[x,z]=(sha(b"STRATA/record/C1\0"+b"\x0a\x00"+t),t)
assert len(tiles)==3200
roads=json.loads((city/"engineering.json").read_text())["roads"]
assert len(roads)==50
# Choose a connected route from real no-rail centerlines. Each road endpoint
# and intermediate point is retained exactly (not a generated waypoint).
edges={}
for road in roads:
    if road["rail_kind"]!="none":
        continue
    pts=[tuple(p) for p in road["points_cm"]]
    if len(pts)<2:
        continue
    for p,q,seq in [(pts[0],pts[-1],pts),(pts[-1],pts[0],pts[::-1])]:
        edges.setdefault(p,[]).append((q,seq,road["id"]))
def center(p):
    return p[0]//10000,p[2]//10000
def near(c):
    x,z=c
    return {(x+dx,z+dz) for dx in range(-2,3) for dz in range(-2,3)}
def safe(pts):
    return all(near(center(p))<=tiles.keys() for p in pts)
best=None
for start in sorted(edges):
    def visit(p,pts,ids,seen):
        global best
        if len(ids)>=2 and len({center(q) for q in pts})>=3 and safe(pts):
            score=(len(ids),len({center(q) for q in pts}),len(pts))
            if best is None or score>best[0]:
                best=(score,pts,ids)
        if len(ids)==3:
            return
        for q,seq,rid in sorted(edges.get(p,[])):
            if q not in seen and rid not in ids:
                visit(q,pts+seq[1:],ids+[rid],seen|{q})
    visit(start,[start],[],{start})
assert best is not None,"no actual connected road route"
_,points,ids=best
# Verify actual centerline surface source hashes against the original archive.
road_by_id={r["id"]:r for r in roads}
all_hashes={h for h,_ in tiles.values()}
for rid in ids:
    assert set(road_by_id[rid]["source_tile_hashes"])<=all_hashes
# Include neighbor chunks around each route point for the verified window.
wanted=set().union(*(near(center(p)) for p in points))
# Account for quantized pose on either side of exact chunk boundaries.
for x,z in list(wanted):
    for dx,dz in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
        if (x+dx,z+dz) in tiles:
            wanted.add((x+dx,z+dz))
(out/"tiles").mkdir()
index={}
for x,z in sorted(wanted):
    h,b=tiles[x,z]
    name=f"{x}_{z}.c1"
    (out/"tiles"/name).write_bytes(b)
    index[f"{x},{z}"]={"hash":h,"file":"tiles/"+name}
(out/"context.bin").write_bytes((context/"context.bin").read_bytes())
(out/"route.tsv").write_text("".join("\t".join(map(str,p))+"\n" for p in points))
(out/"route.json").write_text(json.dumps({"canonicalWorld":False,"contextId":meta["context_id"],
    "sourceWorld":world,"origin":points[0],"spawn":points[0],"points":points,
    "roads":ids,"tiles":index,"scope":"actual natural road only, no A05 buildings, CPU source receipt not live GPU"},indent=2)+"\n")
print("actual roads",ids,"points",len(points),"source tiles",len(wanted))
