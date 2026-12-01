"""Verify the actual Rust graph before creating a browser artifact."""
import json
import re
import sys
from pathlib import Path

g = json.loads(Path(sys.argv[1]).read_text())
assert g["schema"] == "a04-s1-v2"
assert re.fullmatch(r"[a-f0-9]{64}", g["world"])
assert re.fullmatch(r"[a-f0-9]{64}", g["edge"])
assert len(g["epochs"]) == 7
events = {}
for e in g["events"]:
    assert re.fullmatch(r"[a-f0-9]{64}", e["id"]) and e["id"] not in events
    assert all(events[p]["epoch"] < e["epoch"] for p in e["predecessors"])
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
print("Verified Rust graph: epoch sequence, DAG, crossings, parcel bounds, identity, resource and freight conservation")
