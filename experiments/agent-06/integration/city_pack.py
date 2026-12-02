"""Material handoff for actual A04 development export, never a C1 world."""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import tempfile


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ident(s):
    if not isinstance(s, str) or not re.fullmatch(r"[a-f0-9]{64}", s):
        raise ValueError("invalid development ID")
    return s


def main():
    p = argparse.ArgumentParser()
    p.add_argument("genesis", type=pathlib.Path)
    p.add_argument("city", type=pathlib.Path)
    p.add_argument("native", type=pathlib.Path)
    p.add_argument("out", type=pathlib.Path)
    p.add_argument("--exposure", type=int, required=True)
    p.add_argument("--reverse", action="store_true")
    args = p.parse_args()
    raw = args.city.read_bytes()
    d = json.loads(raw)
    world = sha(b"STRATA/world/C1\0" + (args.genesis / "manifest.bin").read_bytes())
    assert d["schema"] == "strata-urban-development-v1"
    assert d["canonical_world"] is False and d["source_world"] == world
    assert 0 <= args.exposure <= 1000
    events = {ident(e["id"]): e for e in d["events"]}
    assert len(events) == len(d["events"])
    for e in events.values():
        assert all(x in events for x in e["predecessors"])
    frames = d["frames"]
    assert [f["epoch"] for f in frames] == list(range(len(frames)))
    histories = {}
    final = {}
    roads = {}
    for f in frames:
        seen = set()
        for t in f["towns"]:
            for lot in t["lots"]:
                i, b = ident(lot["id"]), ident(lot["building"])
                assert i not in seen
                seen.add(i)
                event = events[ident(lot["event"])]
                assert event["subject"] == b and event["epoch"] <= f["epoch"]
                assert 0 <= lot["maintenance"] <= 1000 and type(lot["abandoned"]) is bool
                histories.setdefault((i, b), []).append((f["epoch"], lot))
                if f is frames[-1]:
                    final[i] = lot
            if f is frames[-1]:
                for road in t["streets"]:
                    i = ident(road["id"])
                    assert i not in roads
                    assert events[ident(road["event"])]["subject"] == i
                    roads[i] = {k: road[k] for k in ("id", "event", "born", "path_cm", "width_cm", "rail_intersection")}
                    roads[i]["proposed_material"] = 3
                    roads[i]["maintenance"] = None
    assert 0 < len(final) <= 64
    rows = []
    for i, lot in sorted(final.items(), reverse=args.reverse):
        h = histories[(i, lot["building"])]
        build_epoch = lot["building_epoch"]
        assert h[0][0] == build_epoch and h[-1][0] == frames[-1]["epoch"]
        construction = [e for e in events.values() if e["subject"] == lot["building"]
                        and e["epoch"] == build_epoch and e["kind"] in ("construction", "replacement")]
        assert len(construction) == 1
        a, c, z, w = lot["footprint_cm"]
        assert a < z and c < w
        assert lot["street"] in roads
        samples = [h[0], h[-2] if len(h) > 1 else h[0], h[-1]]
        rows.append([i, lot["building"], lot["event"], construction[0]["id"],
                     (a + z) // 2, (c + w) // 2,
                     *[e for e, _ in samples],
                     *[l["maintenance"] for _, l in samples],
                     *[int(l["abandoned"]) for _, l in samples]])
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as t:
        table = pathlib.Path(t) / "lots.tsv"
        table.write_text("".join("\t".join(map(str, r)) + "\n" for r in rows))
        subprocess.run([str(args.native.resolve()), "city", str(args.genesis / "manifest.bin"),
                        str(args.genesis / "generator.txt"), str(args.genesis / "params.txt"),
                        str(args.city), str(table), str(args.out / "lots"), str(args.exposure)], check=True)
    profiles = []
    for row in sorted(rows):
        i = row[0]
        path = args.out / "lots" / i
        profile = json.loads((path / "profile.json").read_bytes())
        assert profile["canonical_world"] is False
        assert profile["source_world"] == world and profile["source_city_sha256"] == sha(raw)
        assert [profile[k] for k in ("parcel", "building", "history", "build_event")] == row[:4]
        assert profile["center_cm"] == row[4:6]
        assert profile["maintenance"] == row[11] and profile["abandoned"] == bool(row[14])
        assert profile["birth_epoch"] == row[6]
        for name, key, size in (("albedo.rgba", "albedo_sha256", 332928), ("roughness.r8", "roughness_sha256", 83232)):
            data = (path / name).read_bytes()
            assert len(data) == size and sha(data) == profile[key]
        profile["use"] = final[i]["use"]
        profile["lot_birth_epoch"] = final[i]["born"]
        profile["street"] = final[i]["street"]
        profile["occupancy"] = final[i]["occupancy"]
        profiles.append(profile)
    result = {"schema": "strata-a06-city-development-materials-v1", "canonical_world": False,
              "source_world": world, "source_city_sha256": sha(raw), "profiles": profiles,
              "roads": sorted(roads.values(), key=lambda r: r["id"]), "bindings": [],
              "visual_calendar": "provisional: source 004 epoch labels, not successor official dates",
              "exposure": args.exposure, "exposure_status": "proposed noncanonical visual input",
              "geometry_status": "requires actual successor A05 plan binding; no generated geometry",
              "road_status": "actual A04 paths; proposed asphalt palette only; maintenance unknown",
              "width": 408, "height": 204}
    (args.out / "city-materials.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print("actual A04 lots", len(profiles), "streets", len(roads), "source", sha(raw))


if __name__ == "__main__":
    main()
