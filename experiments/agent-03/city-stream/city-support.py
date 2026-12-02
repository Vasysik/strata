"""Independent exact natural-triangle audit of A04's actual development city.

No new height generation, authoritative overlay, IDs, WorldId or rail clearance.
"""
import csv
import hashlib
import io
import json
import math
import struct
import sys
import zipfile
from pathlib import Path

WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
TERRAIN_ZIP = "18c8ee70a47a4157d58a4aad0f99053408b01315e8b8328c5ddecfe82dc37c1f"
CITY_ZIP = "43bf8d02e023dd7c287368e219fc64df4343b29060735df3983ae41acd9a2a77"
CITY_SOURCE = "cb8bde8fd83374b3b122d8a8261af069f8cf7ca8"
CITY_SHA = "94f0f42761ae6a3e0b3b259f5785c41c80789dd6f20210d68532fe1655dc994c"


def sha(b):
    return hashlib.sha256(b).hexdigest()


def verify(terrain, city, out):
    assert sha(terrain.read_bytes()) == TERRAIN_ZIP
    assert sha(city.read_bytes()) == CITY_ZIP
    with zipfile.ZipFile(terrain) as t, zipfile.ZipFile(city) as c:
        receipt = json.loads(t.read("hashes.json"))
        assert len(receipt) == 240 and all(sha(t.read(n)) == h for n,h in receipt.items())
        city_receipt = {line.split()[1].removeprefix("./"):line.split()[0] for line in c.read("SHA256SUMS").decode().splitlines()}
        assert len(city_receipt) == 15 and all(sha(c.read(n)) == h for n,h in city_receipt.items())
        assert c.read("forward.tsv") == c.read("reverse.tsv")
        assert c.read("source-sha.txt").decode().strip() == CITY_SOURCE
        strict = c.read("strict-status.tsv").decode()
        assert strict == "history_fmt\t0\nadapter_fmt\t0\n"
        raw = c.read("city.json")
        assert sha(raw) == CITY_SHA
        d = json.loads(raw)
        assert d["source_world"] == WORLD and d["canonical_world"] is False
        assert [f["epoch"] for f in d["frames"]] == list(range(7))
        grid, hashes = {}, {}
        for r in ("west","east"):
            blob = t.read(f"terrain/{r}-0.bin")
            rows = list(csv.DictReader(io.StringIO(t.read(f"terrain/{r}-0.csv").decode())))
            assert len(blob) == 1600*1057 and len(rows) == 1600
            for i,row in enumerate(rows):
                b = blob[i*1057:(i+1)*1057]
                x,z = struct.unpack_from("<qq",b,34)
                h = sha(b"STRATA/record/C1\0\x0a\0"+b)
                assert b[:2] == b"\x01\0" and b[2:34].hex() == WORLD and b[54] == 0
                assert h == row["hash"] and (x,z) == (int(row["cx"]),int(row["cz"]))
                assert (x,z) not in hashes
                hashes[x,z] = h
                for j,y in enumerate(struct.unpack_from("<121q",b,87)):
                    p = (x*10000+(j%11)*1000,z*10000+(j//11)*1000)
                    assert grid.setdefault(p,y) == y
        assert len(hashes) == 3200 and len(grid) == 321201

    def mesh(x,z):
        a,b = x//1000*1000,z//1000*1000
        u,v = x-a,z-b
        A,B,C,D = grid[a,b],grid[a+1000,b],grid[a,b+1000],grid[a+1000,b+1000]
        if u+v <= 1000:
            return (A*(1000-u-v)+B*u+C*v)//1000
        return (B*(1000-v)+C*(1000-u)+D*(u+v-1000))//1000

    def intersecting_cells(rect):
        x0,z0,x1,z1 = rect
        assert x0 < x1 and z0 < z1
        for x in range(x0//1000*1000,(x1-1)//1000*1000+1,1000):
            for z in range(z0//1000*1000,(z1-1)//1000*1000+1,1000):
                yield x,z

    def rect_points(rect):
        # Linear functions attain extrema at clipped triangle polygon vertices.
        x0,z0,x1,z1 = rect
        points = set()
        for x,z in intersecting_cells(rect):
            l,r = max(x,x0),min(x+1000,x1)
            a,b = max(z,z0),min(z+1000,z1)
            points.update((u,v) for u in (l,r) for v in (a,b))
            diag = x+z+1000
            points.update((u,diag-u) for u in (l,r) if a <= diag-u <= b)
            points.update((diag-v,v) for v in (a,b) if l <= diag-v <= r)
        return points

    def strip_bound(rect):
        # Conservative gradient bound: both triangles of every intersected cell.
        m = 0
        for x,z in intersecting_cells(rect):
            a,b,c,d = grid[x,z],grid[x+1000,z],grid[x,z+1000],grid[x+1000,z+1000]
            for dx,dz in ((b-a,c-a),(d-c,d-b)):
                k = dx*dx+dz*dz
                u = math.isqrt(k)
                m = max(m,u+(u*u!=k))
        return m

    def path_check(path,step):
        assert path
        err = max(abs(mesh(x,z)-y) for x,y,z in path)
        slope = 0
        for a,b in zip(path,path[1:]):
            dx,dz = abs(a[0]-b[0]),abs(a[2]-b[2])
            run = dx+dz
            assert 0 < run <= step and (dx == 0 or dz == 0)
            rise = abs(mesh(a[0],a[2])-mesh(b[0],b[2]))
            slope = max(slope,(rise*1000+run-1)//run)
        return len(path),err,slope

    def refs(points):
        keys = {(x//10000,z//10000) for x,z in points}
        all_tiles.update(keys)
        return ";".join(hashes[k] for k in sorted(keys))

    lots,roads = [],[]
    roadids,lotids,rail,all_tiles = set(),set(),set(),set()
    junction = {}
    for f in d["frames"]:
        ep = f["epoch"]
        for town in f["towns"]:
            t = town["town"]
            rd = {r["id"]:r for r in town["streets"]}
            assert len(rd) == len(town["streets"])
            for r in rd.values():
                p = r["path_cm"]
                n,err,slope = path_check(p,1000)
                x0,z0 = r["a_cm"]
                x1,z1 = r["b_cm"]
                w = r["width_cm"]//2
                assert x0 == x1 or z0 == z1
                rect = (x0-w,min(z0,z1),x0+w,max(z0,z1)) if x0==x1 else (min(x0,x1),z0-w,max(x0,x1),z0+w)
                full = strip_bound(rect)
                for x,y,z in p:
                    assert junction.setdefault((ep,x,z),y) == y
                if r["rail_intersection"]:
                    rail.add(r["id"])
                roadids.add(r["id"])
                points = {(x,z) for x,_,z in p} | rect_points(rect)
                roads.append(dict(epoch=ep,town=t,street=r["id"],event=r["event"],samples=n,error_cm=err,max_center_slope_permille=slope,max_strip_slope_permille=full,rail_intersection=r["rail_intersection"],source_tile_hashes=refs(points)))
            for l in town["lots"]:
                assert l["grade_delta_cm"] == 0
                p = l["approach_cm"]
                n,err,slope = path_check(p,100)
                assert p[-1] == l["entrance_cm"]
                x0,z0,x1,z1 = l["footprint_cm"]
                points = rect_points(l["footprint_cm"])
                hs = [mesh(*pt) for pt in points]
                lo,hi = min(hs),max(hs)
                floor = p[-1][1]
                nine = [mesh(x,z) for x in (x0,(x0+x1)//2,x1) for z in (z0,(z0+z1)//2,z1)]
                assert max(nine)-min(nine) == l["pad_relief_cm"]
                r = rd[l["street"]]
                a,b = r["a_cm"],r["b_cm"]
                x,_,z = p[0]
                assert min(a[0],b[0]) <= x <= max(a[0],b[0]) and min(a[1],b[1]) <= z <= max(a[1],b[1])
                # Outward lattice support for prospective pad assessment only.
                padpoints = [(x,z) for x in range(x0//1000*1000,-(-x1//1000)*1000+1,1000) for z in range(z0//1000*1000,-(-z1//1000)*1000+1,1000)]
                padgrid = [grid[pt] for pt in padpoints]
                median = sorted(padgrid)[(len(padgrid)-1)//2]
                lotids.add(l["id"])
                lots.append(dict(epoch=ep,town=t,parcel=l["id"],building=l["building"],event=l["event"],street=l["street"],samples=n,error_cm=err,max_access_slope_permille=slope,declared_relief_cm=l["pad_relief_cm"],full_relief_cm=hi-lo,min_surface_cm=lo,max_surface_cm=hi,entrance_y_cm=floor,max_foundation_offset_cm=max(abs(floor-lo),abs(floor-hi)),extrema_points=len(points),prospective_pad_y_cm=median,prospective_max_cut_cm=max(padgrid)-median,prospective_max_fill_cm=median-min(padgrid),source_tile_hashes=refs(points|set(padpoints)|{(x,z) for x,_,z in p})))
    summary = dict(source_world=WORLD,canonical_world=False,city_sha256=CITY_SHA,city_source_sha=CITY_SOURCE,city_artifact=15557725673,terrain_artifact=15549667377,terrain_receipt=len(receipt),city_receipt=len(city_receipt),strict_city_status=strict,lot_snapshots=len(lots),street_snapshots=len(roads),unique_lots=len(lotids),unique_streets=len(roadids),road_samples=sum(r["samples"] for r in roads),approach_samples=sum(l["samples"] for l in lots),max_path_error_cm=max([r["error_cm"] for r in roads]+[l["error_cm"] for l in lots]),max_road_slope_permille=max(r["max_center_slope_permille"] for r in roads),max_road_strip_slope_bound_permille=max(r["max_strip_slope_permille"] for r in roads),max_approach_slope_permille=max(l["max_access_slope_permille"] for l in lots),max_full_lot_relief_cm=max(l["full_relief_cm"] for l in lots),max_foundation_offset_cm=max(l["max_foundation_offset_cm"] for l in lots),lots_over_100cm_foundation=sum(l["max_foundation_offset_cm"]>100 for l in lots),lots_over_200cm_relief=sum(l["full_relief_cm"]>200 for l in lots),rail_crossings_unresolved=len(rail),source_tiles_touched=len(all_tiles),final_lots=sum(l["epoch"]==6 for l in lots),final_streets=sum(r["epoch"]==6 for r in roads),scope="Read-only natural triangle/footprint audit; prospective pad metrics not an overlay; hydrology quality=0; no rail/physics clearance or release acceptance.")
    out.mkdir(parents=True,exist_ok=False)
    for name,rows in [("lots",lots),("streets",roads)]:
        with (out/f"{name}.csv").open("w",newline="") as f:
            w = csv.DictWriter(f,fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)
    with (out/"source-tiles.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow(["cx","cz","natural_c1_hash"])
        w.writerows((x,z,hashes[x,z]) for x,z in sorted(all_tiles))
    (out/"city.json").write_bytes(raw)
    (out/"terrain-receipt.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps(summary,indent=2))
    assert summary["max_path_error_cm"]==0 and max(summary["max_road_slope_permille"],summary["max_road_strip_slope_bound_permille"],summary["max_approach_slope_permille"])<=120
    assert summary["lots_over_100cm_foundation"]==0 and summary["lots_over_200cm_relief"]==0


if __name__ == "__main__":
    verify(*map(Path,sys.argv[1:]))
