"""Fixed review cameras derived from actual passed A05/A07 phase traces."""
import csv
import hashlib
import json
import math
from pathlib import Path


def route_views(directory, decoded):
    root = Path(directory)
    source = json.loads((root / "renderer-sources-native.json").read_text())
    tiles = {",".join(map(str, t["chunk"])): t["source_hash"]
             for t in decoded["terrain_tiles"]}
    if (source["worldId"] != decoded["world"] or source["planHash"] != decoded["source_hash"]
            or source["tileHashes"] != tiles):
        raise ValueError("A05 route uses different plan or terrain sources")
    meta = dict(line.split("=", 1) for line in (root / "metadata.txt").read_text().splitlines()
                if "=" in line)
    if any(meta[key] != decoded[key] for key in ("world", "building", "parcel", "history", "source_hash")):
        raise ValueError("A05 route metadata identity mismatch")
    status = (root / "route-status.txt").read_text()
    phases = ("entry", "stairs", "apartment")
    for phase in ("street", *phases, "return"):
        if not any(line.startswith(phase + ": PASS ") for line in status.splitlines()):
            raise ValueError("A07 has not passed mandatory route phase " + phase)
    trace = root / "a07-trace.csv"
    if trace.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("route trace byte limit")
    origin = decoded["origin_cm"]
    chosen = {}
    with trace.open(newline="") as stream:
        for row in csv.DictReader(stream):
            phase = row["phase"]
            if phase not in phases or row["grounded"] != "true":
                continue
            point = [float(row[k]) for k in ("x_m", "y_m", "z_m")]
            target = [float(row[k]) for k in ("target_x", "target_y", "target_z")]
            if not all(math.isfinite(v) and abs(v) <= 10000 for v in point + target):
                raise ValueError("invalid A07 trace position")
            dx, dy, dz = (target[i] - point[i] for i in range(3))
            distance = math.hypot(dx, dz)
            if distance < .20 or distance > 10:
                continue
            # Pick a grounded actual sample facing its next physical waypoint;
            # stair review favors a rising target, not a camera inside the tread.
            score = (dy if phase == "stairs" else 0, min(distance, 2))
            if phase in chosen and score <= chosen[phase][0]:
                continue
            eye = [origin[i] + round(point[i]*100) for i in range(3)]
            eye[1] += 170
            yaw = round(math.degrees(math.atan2(dx, -dz))*100)
            pitch = round(math.degrees(math.atan2(dy, distance))*100)
            camera = dict(worldId=decoded["world"], eyeCm=eye,
                          yawCd=(yaw+18000)%36000-18000, pitchCd=max(-8000,min(8000,pitch)))
            chosen[phase] = (score, dict(name=phase, camera=camera,
                                        tick=int(row["tick"]), waypoint=int(row["waypoint"])))
    if set(chosen) != set(phases):
        raise ValueError("no grounded trace camera for every interior phase")
    return [chosen[p][1] for p in phases], hashlib.sha256(trace.read_bytes()).hexdigest()
