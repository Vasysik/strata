"""Diagnostic only: an evidence-gated fictional metro seam, not a route permit."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
from heapq import heappop, heappush
from io import BytesIO
import json
from math import isqrt
from pathlib import Path
import struct
from zipfile import ZipFile

PIN = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
REGION, CELL, SIDE = 400_000, 10_000, 41
RADIUS_CM = 30_000  # report a walk-distance catchment, not a zoning designation


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def point(s):
    return tuple(map(int, s.split(",")))


def points(s):
    return list(map(point, s.split(";")))


def length(a, b):
    return isqrt(sum((x-y)**2 for x, y in zip(a, b)))


class Tile:
    def __init__(self, raw, head):
        self.raw = raw
        self.origin = (int(head[3]) * REGION, int(head[4]) * REGION)
        require(len(raw) == 68+SIDE*SIDE*32 and raw[:8] == b"STRNATD1"
                and raw[8:40].hex() == head[1] and sha256(raw).hexdigest() == head[8],
                "terrain commitment or format mismatch")
        require(struct.unpack_from("<HHqqIHH", raw, 40)
                == (0, SIDE, *self.origin, CELL, 32, 0), "invalid terrain frame")

    def record(self, x, z):
        start = 68 + (z*SIDE+x)*32
        return self.raw[start:start+32]

    def ground(self, p):
        gx, u = divmod(p[0]-self.origin[0], CELL)
        gz, v = divmod(p[1]-self.origin[1], CELL)
        require(0 <= gx < SIDE-1 and 0 <= gz < SIDE-1, "sample outside source tile")
        if u+v <= CELL:
            controls = ((gx, gz, CELL-u-v), (gx+1, gz, u), (gx, gz+1, v))
        else:
            controls = ((gx+1, gz, CELL-v), (gx, gz+1, CELL-u), (gx+1, gz+1, u+v-CELL))
        heights, water, wet = 0, set(), False
        for x, z, weight in controls:
            r = self.record(x, z)
            h, w = struct.unpack_from("<ii", r)
            flood = struct.unpack_from("<H", r, 16)[0]
            kind, flags = r[30:32]
            require(abs(h) <= 1_000_000 and 0 <= kind <= 4 and flood <= 1000
                    and not flags & 16, "invalid source terrain record")
            if kind in (1, 4):
                require(h <= w <= 1_000_000, "invalid water elevation")
                if h < w:
                    water.add((w, kind))
            heights += h*weight
            wet |= kind in (2, 3) or bool(flags & 2) or flood >= 800
        require(len(water) <= 1, "multiple water bodies in sample triangle")
        wet |= bool(water and heights < next(iter(water))[0] * CELL)
        return heights // CELL, wet


def gather(raw):
    require(sha256(raw).hexdigest() == PIN, "source archive SHA256 mismatch")
    with ZipFile(BytesIO(raw)) as archive:
        require(len(set(archive.namelist())) == len(archive.namelist()), "duplicate archive member")
        for prefix in ("-1_0/", "0_0/"):
            checks = dict((line.split()[1], line.split()[0])
                          for line in archive.read(prefix+"SHA256SUMS").decode().splitlines())
            require(set(checks) == {"metro.tsv", "nature.bin", "water.json", "metrics.json"},
                    "incomplete region manifest")
            members = {n: archive.read(prefix+n) for n in checks}
            require(all(sha256(v).hexdigest() == checks[n] for n, v in members.items()),
                    "region manifest mismatch")
            rows = defaultdict(list)
            for line in members["metro.tsv"].decode().splitlines():
                cols = line.split("\t")
                rows[cols[0]].append(cols)
            head, = rows["H"]
            require(head[6] == "SCENARIO_NOT_CANONICAL", "unexpected scenario")
            yield rows, Tile(members["nature.bin"], head), json.loads(members["metrics.json"])


def catchment(rows, center, district, epoch):
    """Shortest distance over source street graph plus source lot approach."""
    roads, adj = {}, defaultdict(list)
    for _, d, sid, born, _, segment in rows["S"]:
        if int(d) != district or int(born) > epoch:
            continue
        a, b = points(segment)
        roads[sid] = a, b
        n = length(a, b)
        require(n > 0, "source street zero length")
        adj[a].append((b, n))
        adj[b].append((a, n))
    require(center in adj, "proposed catchment misses source streets")
    distances, queue = {center: 0}, [(0, center)]
    while queue:
        cost, a = heappop(queue)
        if distances[a] != cost:
            continue
        for b, step in adj[a]:
            n = cost+step
            if n < distances.get(b, RADIUS_CM+1):
                distances[b] = n
                heappush(queue, (n, b))
    counts, ids, codes = Counter(), [], Counter()
    for _, d, lid, sid, born, use, capacity, _, access in rows["L"]:
        if int(d) != district or int(born) > epoch:
            continue
        require(sid in roads, "source lot misses street at selected epoch")
        a, b = roads[sid]
        attach, door = points(access)
        # Source rotated attachments may be rounded in cm. Retain the single
        # source street ID; verify no inferred edge or inter-district shortcut.
        tolerance = 2
        require(min(a[0], b[0])-tolerance <= attach[0] <= max(a[0], b[0])+tolerance
                and min(a[1], b[1])-tolerance <= attach[1] <= max(a[1], b[1])+tolerance
                and abs((attach[0]-a[0])*(b[1]-a[1])-(attach[1]-a[1])*(b[0]-a[0]))
                    <= tolerance * length(a,b), "source attachment off its street")
        cost = min(distances.get(a, RADIUS_CM+1)+length(a, attach),
                   distances.get(b, RADIUS_CM+1)+length(b, attach)) + length(attach, door)
        if cost <= RADIUS_CM:
            counts[use] += 1
            codes[use] += int(capacity)
            ids.append(lid)
    require(len(ids) == len(set(ids)) and counts["housing"] > 0, "no distinct housing catchment")
    frame, = [r for r in rows["F"] if (int(r[1]), int(r[2])) == (district, epoch)]
    return dict(anchor_xz_cm=center, district=district, epoch=epoch, walk_radius_cm=RADIUS_CM,
                source_lot_counts=dict(counts), source_lot_capacity_raw=dict(codes),
                source_lot_ids=sorted(ids), district_frame_raw=frame,
                zone_housed_and_trip_counts=None)


def profiles(ground, path, step_cm, half_width, hypothetical_cover_cm=None):
    """Bounded samples only; no swept corridor or interpolated engineering proof."""
    values, wet, centers, max_grade = [], 0, 0, 0
    cover = []
    a, b = path[0], path[-1]
    crown_a = ground(a)[0] - (hypothetical_cover_cm or 0)
    crown_b = ground(b)[0] - (hypothetical_cover_cm or 0)
    for a, b in zip(path, path[1:]):
        n = length(a, b)
        require(n > 0, "zero-length proposal segment")
        steps = (n+step_cm-1)//step_cm
        dx, dz = b[0]-a[0], b[1]-a[1]
        previous = None
        for i in range(steps+1):
            x, z = a[0]+dx*i//steps, a[1]+dz*i//steps
            for offset in (-half_width, -half_width//2, 0, half_width//2, half_width):
                y, is_wet = ground((x-dz*offset//n, z+dx*offset//n))
                values.append(y)
                wet += is_wet
                if hypothetical_cover_cm is not None:
                    cover.append(y - (crown_a+(crown_b-crown_a)*i//steps))
                if offset == 0:
                    centers += is_wet
                    if previous is not None:
                        p, py = previous
                        run = length(p, (x,z))
                        require(run > 0, "duplicate center sample")
                        max_grade = max(max_grade, (abs(y-py)*1000+run-1)//run)
                    previous = ((x,z), y)
    result = dict(length_cm=sum(length(a,b) for a,b in zip(path,path[1:])),
                  sampled_ground_cm=[min(values), max(values)], sample_count=len(values),
                  max_center_ground_grade_permille=max_grade, wet_or_flood_source_samples=wet,
                  wet_or_flood_center_samples=centers, step_limit_cm=step_cm, half_width_cm=half_width)
    if cover:
        result.update(hypothetical_end_crown_below_ground_cm=hypothetical_cover_cm,
                      line_grade_permille_ceil=(abs(crown_a-crown_b)*1000+length(*path)-1)//length(*path),
                      sample_overburden_cm=[min(cover), max(cover)])
    return result


def audit(raw):
    (west, terrain_w, mw), (east, terrain_e, me) = gather(raw)
    require(west["H"][0][1:3] == east["H"][0][1:3], "mismatched world context")
    require(all(terrain_w.record(SIDE-1, i) == terrain_e.record(0, i) for i in range(SIDE)),
            "unaligned actual source seam")
    require(not mw["official_world"] and not me["official_world"], "unexpected world scope")
    w, = [r for r in west["P"] if r[1] == "1"]
    e, = [r for r in east["P"] if r[1] == "0"]
    wp, ep = points(w[5]), points(e[5])
    wg = dict((r[1], point(r[2])) for r in west["G"])["1"]
    eg = dict((r[1], point(r[2])) for r in east["G"])["0"]
    require(wp[-1] == ep[-1] == wg == eg and wp.count(wg) == ep.count(eg) == 1,
            "surface approach gate changed")
    for rows, approach, path in [(west,w,wp), (east,e,ep)]:
        require(path[0] == dict((r[1],point(r[2])) for r in rows["D"])[approach[2]],
                "approach start is not the original district anchor")
    ground = lambda p: (terrain_w if p[0] < 0 else terrain_e).ground(p)
    surface = profiles(ground, wp+ep[-2::-1], 100, 250)
    diagonal = profiles(ground, [wp[0],ep[0]], 1000, 350, 1000)
    require(not mw["proposed_rail"] and not me["proposed_rail"], "rail source evidence changed")
    require(not mw["physical_transport_accepted"] and not me["physical_transport_accepted"],
            "surface transport scope changed")
    return dict(schema="STRATA-DEV-METRO-FEASIBILITY-1", archive_sha256=PIN,
                planning_context=west["H"][0][2], status="REJECTED_NO_ADMITTED_METRO",
                catchments=[catchment(rows,p,int(a[2]),5)
                            for rows,p,a in [(west,wp[0],w),(east,ep[0],e)]],
                surface_gate_xz_cm=wg, surface_source_path_xz_cm=wp+ep[-2::-1],
                surface_proposal={**surface, "status": "BLOCKED_WET_MARGIN" if surface["wet_or_flood_source_samples"] else "SAMPLED_ONLY"},
                straight_tunnel_diagnostic_only=diagonal,
                reasons=["NO_SIGNED_PASSENGER_ORIGIN_DESTINATION_BY_EPOCH",
                         "NO_SOURCE_STATION_SITE_OR_RAIL_PROPOSAL",
                         "NO_ADMITTED_SURFACE_BASELINE_OR_DEMAND_COMPARISON",
                         "NO_SUBSURFACE_WATER_SUPPORT_OR_EGRESS_DESIGN"] +
                        (["STRAIGHT_REFERENCE_CROWN_BREACH"] if diagonal["sample_overburden_cm"][0] < 0 else []),
                rail_grade_comparator_permille=35,
                declared_surface_proposals_only=True, official_world=False,
                untested=["station dimensions", "curves and transitions", "bore geology and groundwater",
                          "platforms, access and emergency egress", "operating demand"],
                runtime_admitted=False, geometry_emitted=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.archive.read_bytes()), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
