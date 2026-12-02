"""Lazy authentic #47 district sites and alternate dry inter-region link.

A03/A04 development source only. No construction receipt, player admission,
or mutation of the authored approach/gate; no fallback terrain.
"""
import argparse
from collections import Counter
from functools import lru_cache
import hashlib
import io
from pathlib import Path
import zipfile

from export_dev_local_alignment import Source, cells, positive, route, smooth, swept
from export_dev_terrain_c1 import build as c1, canonical, digest, producer_hash
from export_natural_support import support
from export_neighborhood_intake import exactly_on_segment
from verify_seam_approaches import parse, require
from verify_seam_profile import REGION, TILE_STEP, Tile, coords

ARCHIVE_SHA = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
SCOPE = "STRATA_A00_DEV_ADJACENT_SOURCE_V1"


class World:
    def __init__(self, raw):
        require(hashlib.sha256(raw).hexdigest() == ARCHIVE_SHA, "untrusted exact #47 archive")
        self.raw = raw
        self.archive = zipfile.ZipFile(io.BytesIO(raw))
        require(len(set(self.archive.namelist())) == len(self.archive.namelist()), "duplicate member")

    @lru_cache(maxsize=8)
    def region(self, rx, rz):
        prefix = f"{rx}_{rz}/"
        require(prefix+"metro.tsv" in self.archive.namelist(), "requested region is absent")
        checks = dict(line.split()[::-1] for line in
                      self.archive.read(prefix+"SHA256SUMS").decode().splitlines())
        require(set(checks) == {"metro.tsv", "nature.bin", "metrics.json", "water.json"},
                "invalid source manifest")
        raw = {key: self.archive.read(prefix+key) for key in checks}
        require(all(hashlib.sha256(value).hexdigest() == checks[key] for key,value in raw.items()),
                "region checksum mismatch")
        key, context, gates, _, rows = parse(raw["metro.tsv"])
        require(key == (rx,rz), "signed region does not match request")
        tile = Tile(raw["nature.bin"],rows["H"][0])
        streets = {r[2]: r for r in rows["S"]}
        lots = {r[2]: r for r in rows["L"]}
        require(len(streets) == len(rows["S"]) and len(lots) == len(rows["L"]), "duplicate source ID")
        anchors = {int(r[1]): coords(r[2]) for r in rows["D"]}
        buckets = {}
        for lot in lots.values():
            dst = coords(lot[8].split(";")[1])
            require((dst[0]//REGION,dst[1]//REGION) == key, "lot entrance escapes signed region")
            require(lot[1] == streets[lot[3]][1] and int(lot[1]) in anchors,
                    "source lot street/district mismatch")
            chunk = tuple(coord//TILE_STEP for coord in dst)
            buckets.setdefault(chunk,[]).append(lot)
        metrics = {}
        for d in anchors:
            own = [r for r in lots.values() if int(r[1]) == d]
            metric = {
                "anchor_xz_cm": anchors[d], "source_lot_count": len(own),
                "purpose_count": dict(Counter(r[5] for r in own)),
                "width_cm_count": dict(Counter(r[4] for r in streets.values() if int(r[1])==d)),
                "street_heading_count": dict(Counter(heading(r) for r in streets.values() if int(r[1])==d)),
                "raw_capacity_by_purpose": {p: sum(int(r[6]) for r in own if r[5]==p)
                                            for p in sorted({r[5] for r in own})},
            }
            metrics[d] = metric
        return tile, context, checks["metro.tsv"], streets, buckets, metrics, gates

    def sites(self, cx, cz):
        """Stable half-open home chunk by authentic entrance; bounds remain world coordinates."""
        region = (cx//40,cz//40)
        tile,context,plan,streets,buckets,metrics,_ = self.region(*region)
        lots = []
        for row in sorted(buckets.get((cx,cz),()),key=lambda r:r[2]):
            _,d,parcel,street,born,use,capacity,polygon,access = row
            poly = list(map(coords,polygon.split(";")))
            attachment,entrance = map(coords,access.split(";"))
            a,b = map(coords,streets[street][5].split(";"))
            require(len(poly) == len(set(poly)) == 4 and use in {"housing","workshop","public"}
                    and int(capacity)>0, "invalid organic program")
            reason = None
            if any((x//REGION,z//REGION)!=region for x,z in poly):
                reason, floor, wet = "cross_region_support_not_yet_admitted", None, None
            else:
                low,high,wet,_ = support(tile,poly)
                floor = [str(low),str(high)]
                if wet:
                    reason = "wet_or_high_risk_support"
            if not exactly_on_segment(attachment,a,b):
                reason = "attachment_not_on_exact_street"
            lots.append({
                "parcel_id": parcel, "street_id": street, "district": int(d),
                "parcel_birth_epoch": int(born), "organic_purpose": use, "organic_capacity_raw": int(capacity),
                "ordered_corners_xz_cm": poly, "road_attachment_xz_cm": attachment,
                "entrance_xz_cm": entrance, "street_endpoints_xz_cm": [a,b],
                "street_width_cm": int(streets[street][4]), "natural_floor_extrema_cm": floor,
                "natural_wetness": wet, "support_blocker": reason,
            })
        result = {"schema": SCOPE, "source_archive_sha256": ARCHIVE_SHA, "region_xz": region,
                  "chunk_xz": [cx,cz], "planning_context": context, "plan_sha256": plan,
                  "nature_sha256": tile.sha, "districts": metrics, "sites": lots,
                  "buildings_accepted": False, "physics_accepted": False}
        result["content_sha256"] = digest(b"STRATA/a00-adjacent-site-chunk/v1",result)
        return result

    def ground_chunk(self, cx, cz, code_sha):
        """Same exact C1 source identity/bytes as frozen A00 carrier for common keys."""
        self.region(cx//40,cz//40)
        return c1(self.raw,[cx,cz,cx,cz],code_sha)


def heading(row):
    a,b = map(coords,row[5].split(";"))
    dx,dz = b[0]-a[0],b[1]-a[1]
    return "axis" if not dx or not dz else "diagonal_45" if abs(dx)==abs(dz) else "other"


def alternate(world, west, east):
    require(east == (west[0]+1,west[1]), "only consecutive west-east source regions")
    source = Source(world.raw,west,east)
    for i in range(41):
        a,b = [source.tiles[k].raw for k in (west,east)]
        ai,bi=68+(41*i+40)*32,68+41*i*32
        require(a[ai:ai+32] == b[bi:bi+32], "split full source seam")
    gate = coords(source.seam["gate_cm"])
    # Existing deterministic A* has a half-plane around x=0. Do not silently reuse
    # it for another boundary; the signed site layer itself is not restricted.
    require(gate[0]==0, "alternate solver currently scoped to x=0")
    probes=[]
    for off in sorted(range(-30000,30001,5000),key=lambda v:(abs(v),v)):
        target=(0,gate[1]+off)
        cross=[(-500,target[1]),(500,target[1])]
        rejected=source.deny(*cross)
        item={"crossing_xz_cm": target, "cross_section_blocker": rejected, "expanded_nodes": []}
        probes.append(item)
        if rejected:
            continue
        paths=[]
        for is_west,end in zip((True,False),source.endpoints):
            start=end["anchor_xz_cm"]
            path,count=route(source,start,target,is_west,
                             (min(start[1],target[1])-30000,max(start[1],target[1])+30000),
                             (min(start[0],0)-5000,max(start[0],0)+5000),2500,4500)
            item["expanded_nodes"].append(count)
            if not path:
                break
            paths.append(smooth(source,path))
        if len(paths)==2:
            center=paths[0]+list(reversed(paths[1][:-1]))
            require(center.count(target)==1, "incorrect joined crossing")
            segments=[source.segment(a,b) for a,b in zip(center,center[1:])]
            keys=set()
            for a,b in zip(center,center[1:]):
                envelope=swept(a,b)
                for cx,cz in cells(envelope):
                    x,z=cx*TILE_STEP,cz*TILE_STEP
                    t=TILE_STEP
                    if positive(envelope,[(x,z),(x+t,z),(x+t,z+t),(x,z+t)]):
                        keys.add((cx,cz))
            result={"schema": SCOPE, "status": "strict_source_alignment_not_player_admitted",
                    "regions": [west,east], "source_archive_sha256": ARCHIVE_SHA,
                    "planning_context": source.receipt["planning_context"],
                    "nature_tiles_sha256":[source.tiles[k].sha for k in (west,east)],
                    "historic_gate_xz_cm": gate, "crossing_xz_cm": target,
                    "source_gate_modified": False, "centimeter_centerline_xz": center,
                    "authored_district_endpoints": source.endpoints, "segments": segments,
                    "swept_candidate_chunks_xz": sorted(keys), "probes": probes,
                    "physical_transport_accepted": False}
            result["content_sha256"]=digest(b"STRATA/a00-adjacent-alternate/v1",result)
            return result
    return {"schema":SCOPE,"status":"blocked_bounded_search_no_continuous_support",
            "historic_gate_xz_cm":gate,"probes":probes,"physical_transport_accepted":False}


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("mode",choices=("sites","ground","alternate"))
    parser.add_argument("coordinates",type=int,nargs="+")
    args=parser.parse_args()
    world=World(args.archive.read_bytes())
    xy=args.coordinates
    if args.mode=="alternate":
        if len(xy)!=4:
            parser.error("alternate needs WEST_X WEST_Z EAST_X EAST_Z")
        value=alternate(world,tuple(xy[:2]),tuple(xy[2:]))
    else:
        if len(xy)!=2:
            parser.error("chunk mode needs CX CZ")
        value=world.sites(*xy) if args.mode=="sites" else world.ground_chunk(*xy,producer_hash(Path(__file__).parent))
    print(canonical(value).decode())
