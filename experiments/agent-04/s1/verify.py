"""Verify the actual Rust graph before creating a browser artifact."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

if len(sys.argv) not in (2, 3):
    raise SystemExit("usage: verify.py HISTORY_JSON [RECORDS_DIR]")
graph_path = Path(sys.argv[1]).resolve()
root = Path(sys.argv[2]).resolve() if len(sys.argv) == 3 else graph_path.parent
g = json.loads(graph_path.read_text())
manifest = (root / "manifest.bin").read_bytes()
assert len(manifest) == 160 and manifest.hex() == g["manifest"]
assert hashlib.sha256(b"STRATA/world/C1\0" + manifest).hexdigest() == g["world"]
records = json.loads((root / "records.json").read_text())
handoff = json.loads((root / "handoff.json").read_text())
assert g["world"] == records["world"] == handoff["world"]
assert g["manifest"] == handoff["manifest"]
assert g["selected_parcel"] == records["selected_parcel"] == handoff["parcel"]
assert g["selected_history"] == records["selected_history"] == handoff["history"]

def check_record(file, tag, digest):
    blob = (root / file).read_bytes()
    assert blob[:2] == b"\x01\x00" and blob[2:34] == bytes.fromhex(g["world"])
    assert hashlib.sha256(b"STRATA/record/C1\0" + tag.to_bytes(2, "little") + blob).hexdigest() == digest

for graph in records["graphs"]:
    check_record(graph["file"], 2, graph["hash"])
check_record("selected-parcel.bin", 3, records["parcel_hash"])
check_record("selected-terrain-query.bin", 1, records["terrain_query_hash"])
for grade in records["grade_bodies"]:
    blob = (root / grade["file"]).read_bytes()
    assert len(blob) == 72 and hashlib.sha256(blob).hexdigest() == grade["sha256"]
for tile in records["tiles"]:
    check_record(tile["file"], 10, tile["hash"])
assert g["schema"] == "a04-s1-v2"
assert re.fullmatch(r"[a-f0-9]{64}", g["world"])
assert re.fullmatch(r"[a-f0-9]{64}", g["edge"])
assert len(g["epochs"]) == 7
events = {}
for e in g["events"]:
    assert re.fullmatch(r"[a-f0-9]{64}", e["id"]) and e["id"] not in events
    assert e["predecessors"] == sorted(set(e["predecessors"]))
    assert all((events[p]["epoch"], events[p]["stage"]) < (e["epoch"], e["stage"]) for p in e["predecessors"])
    events[e["id"]] = e
terrain = {(x, z): (y, land) for x, z, y, land, *_ in g["terrain"]}
for name in ("trunk", "rail"):
    cells = g[name]["cells"]
    assert cells[0] == g["sites"][0] and cells[-1] == g["sites"][1]
    assert all(terrain[tuple(p)][1] for p in cells)
    assert any(p[0] == 0 for p in cells)
    assert all(abs(a[0]-b[0])+abs(a[1]-b[1]) == 1 for a,b in zip(cells,cells[1:]))
prev = None
birth = {}
for i, frame in enumerate(g["epochs"]):
    assert frame["epoch"] == i
    seen = set()
    for p in frame["parcels"]:
        assert p["id"] not in seen
        seen.add(p["id"])
        assert p["history"] in events and events[p["history"]]["epoch"] <= i
        assert events[p["history"]]["parcel"] == p["id"]
        lo, hi = p["footprint"]
        assert all(a < b for a,b in zip(lo,hi))
        x,y,z = p["entrance"]
        assert lo[0] <= x <= hi[0] and lo[2] <= z <= hi[2]
        assert x in (lo[0], hi[0]) or z in (lo[2], hi[2])
        assert y == lo[1] and abs(p["grade_delta_cm"]) <= 100
        assert p["c1_typology"] == (1 if p["typology"] == 1 else None)
        assert 0 <= p["maintenance"] <= 1000
        identity = (p["birth_epoch"], p["footprint"], p["road"])
        assert birth.setdefault(p["id"], identity) == identity
    for a in frame["parcels"]:
        for b in frame["parcels"]:
            if a["id"] >= b["id"]:
                continue
            al, ah = a["footprint"]
            bl, bh = b["footprint"]
            assert ah[0] <= bl[0] or bh[0] <= al[0] or ah[2] <= bl[2] or bh[2] <= al[2]
    econ = frame["economy"]
    assert econ[0]["exported"] == econ[1]["imported"]
    for j,e in enumerate(econ):
        assert 0 <= e["jobs"] <= e["population"] <= e["housing"]
        if prev is not None:
            old = prev[j]
            assert old["deposit"] == e["deposit"] + e["mined"]
            assert old["ore_stock"] + e["mined"] + e["imported"] == e["ore_stock"] + e["exported"] + e["consumed"]
            assert e["migration"] == e["population"] - old["population"]
    prev = econ
assert any(p["c1_typology"] == 1 for p in g["epochs"][3]["parcels"])
assert all(p["abandoned"] for p in g["epochs"][-1]["parcels"])
selected = next(p for p in g["epochs"][6]["parcels"] if p["id"] == handoff["parcel"])
assert selected["c1_typology"] == 1 and selected["history"] == handoff["history"]
assert selected["entrance"] == handoff["entrance"] and selected["road"] == handoff["road"]
# Exact selected natural query (type 1) must bind the same center, epoch,
# layer and natural height as the selected plan. Rust shared codec already
# round-tripped the record; independently check the exchange projection.
lo, hi = selected["footprint"]
cx, cz = (lo[0]+hi[0])//2, (lo[2]+hi[2])//2
q = (root / "selected-terrain-query.bin").read_bytes()
qx, qz, epoch, layer, natural_y, surface_y = struct.unpack_from("<qqIBqq", q, 34)
assert (qx, qz, epoch, layer) == (cx, cz, 6, 0)
assert surface_y == natural_y == terrain[(cx//25000,cz//25000)][0]
assert natural_y + selected["grade_delta_cm"] == selected["entrance"][1]
# Grade body hashes, actual contents and final historical lineage agree.
parcels = {p["id"]: p for p in g["epochs"][6]["parcels"]}
patches = []
for item in records["grade_bodies"]:
    pid, min_x, min_z, max_x, max_z, epoch, delta = struct.unpack("<32sqqqqIi", (root/item["file"]).read_bytes())
    pid = pid.hex()
    p = parcels[pid]
    assert item["parcel"] == pid and item["history"] == p["history"] and item["epoch"] == epoch
    lo, hi = p["footprint"]
    assert (min_x,min_z,max_x,max_z,epoch,delta) == (lo[0],lo[2],hi[0],hi[2],p["birth_epoch"],p["grade_delta_cm"])
    patches.append(dict(parcel=pid,min_x=min_x,min_z=min_z,max_x=max_x,max_z=max_z,epoch=epoch,delta_cm=delta))
assert patches == handoff["grade_patches"]
assert [(p["parcel"],p["epoch"]) for p in patches] == sorted(set((p["parcel"],p["epoch"]) for p in patches))
assert handoff["approach"][0] == selected["road_anchor"]
end = handoff["approach"][-1]
assert (end[0], end[2]) == (selected["entrance"][0], selected["entrance"][2])
assert abs(end[1] - selected["entrance"][1]) <= 5
for a, b in zip(handoff["approach"], handoff["approach"][1:]):
    run = abs(a[0]-b[0]) + abs(a[2]-b[2])
    assert 0 < run <= 100 and abs(a[1]-b[1])*1000 <= run*120
# Grade body has no record tag: exact manifest/WorldId in records.json binds the bundle.
tiles = {(tuple(t["chunk"]), layer): t[key] for t in handoff["engineered_tiles"] for layer,key in ((0,"natural"),(1,"surface"))}
assert len(tiles) == 2*len(handoff["engineered_tiles"])
assert all(len(v) == 121 for v in tiles.values())
seen_tiles = set()
for item in records["tiles"]:
    blob = (root/item["file"]).read_bytes()
    cx,cz,epoch,layer = struct.unpack_from("<qqIB", blob, 34)
    key = ((cx,cz),layer)
    assert epoch == 6 and key not in seen_tiles and key in tiles
    seen_tiles.add(key)
    assert list(struct.unpack_from("<121q",blob,87)) == tiles[key]
assert seen_tiles == set(tiles)
assert all(((x//10000,z//10000),1) in seen_tiles for x,y,z in handoff["approach"])
for graph in records["graphs"]:
    assert all(p in events and events[p]["region"] != graph["region"] for p in graph["external_event_ids"])
print("Verified S1 bundle: exact manifest, common record hashes, DAG, identity joins, resource conservation and sampled approach")
