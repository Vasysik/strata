"""Read A04/A05 S1 review exports. No independent canonical encoder or generator."""
import csv
import hashlib
import io
import re
import struct

ID = re.compile(r"[0-9a-f]{64}")
COLUMNS = ["component", "role", "material", "min_x", "min_y", "min_z",
           "max_x", "max_y", "max_z"]


def id_text(value):
    if not isinstance(value, str) or not ID.fullmatch(value) or value == "0"*64:
        raise ValueError("invalid C1 ID")
    return value


def match_history(data, world, parcel_id, history_id, moisture, exposure):
    if data["schema"] != "a04-s1-v2" or data["world"] != world:
        raise ValueError("unsupported A04 schema or world mismatch")
    id_text(world)
    id_text(parcel_id)
    id_text(history_id)
    epochs = data["epochs"]
    if not 3 <= len(epochs) <= 1024:
        raise ValueError("invalid epoch count")
    ids = {e["id"]: e for e in data["events"]}
    if len(ids) != len(data["events"]):
        raise ValueError("duplicate event ID")
    frames = []
    last_epoch = -1
    for epoch in epochs:
        ordinal = epoch["epoch"]
        if ordinal <= last_epoch:
            raise ValueError("non-increasing epoch")
        last_epoch = ordinal
        matches = [p for p in epoch["parcels"] if p["id"] == parcel_id]
        if len(matches) > 1:
            raise ValueError("duplicate parcel")
        if not matches or matches[0]["c1_typology"] != 1:
            continue
        p = matches[0]
        e = ids[id_text(p["history"])]
        if e["parcel"] != parcel_id or e["epoch"] > ordinal:
            raise ValueError("history/parcel mismatch")
        if e["maintenance"] != p["maintenance"] or e["abandoned"] != p["abandoned"]:
            raise ValueError("history/snapshot mismatch")
        if (not 0 <= p["age_years"] <= 300 or not 0 <= p["maintenance"] <= 1000
                or type(p["abandoned"]) is not bool):
            raise ValueError("invalid history exposure")
        frames.append((ordinal, p))
    if len(frames) < 3 or frames[-1][0] != last_epoch:
        raise ValueError("missing final panel-nine operation history")
    if frames[-1][1]["history"] != history_id or not frames[-1][1]["abandoned"]:
        raise ValueError("building plan is not the final abandoned parcel")
    # Verify a real history lineage back to the build event. Nonparcel parents
    # are allowed before the build, not as a substitute for this parcel.
    e = ids[history_id]
    visited = set()
    while e["kind"] != 6:
        if e["id"] in visited or len(e["predecessors"]) != 1:
            raise ValueError("missing or cyclic parcel lineage")
        visited.add(e["id"])
        previous = ids[id_text(e["predecessors"][0])]
        if previous["parcel"] != parcel_id or previous["epoch"] >= e["epoch"]:
            raise ValueError("invalid predecessor")
        e = previous
    if e["parcel"] != parcel_id:
        raise ValueError("missing build event")
    if frames[0][0] != e["epoch"]:
        raise ValueError("missing first construction snapshot")
    selected = [frames[0], frames[-2], frames[-1]]
    ages = [p["age_years"] for _, p in selected]
    if not ages[0] < ages[1] < ages[2]:
        raise ValueError("non-increasing building ages")
    rows = [[p["age_years"], moisture, exposure, p["maintenance"], int(p["abandoned"])]
            for _, p in selected]
    labels = [f"Epoch {epoch} · age {p['age_years']} y · maintenance {p['maintenance']}/1000"
              for epoch, p in selected]
    return rows, labels, history_id


def source_components(record, csv_bytes, metadata):
    # Audit the producer's fixed header and component prefix only. The rest of
    # the record (rooms, portals) is opaque; A05/A07 own semantic validation.
    if len(record) < 210 or record[:2] != b"\x01\x00":
        raise ValueError("invalid A05 type-4 header")
    world, building, parcel, history = [id_text(record[i:i+32].hex())
                                       for i in (2, 34, 66, 98)]
    typology, floors, count = struct.unpack_from("<HHI", record, 202)
    if typology != 1 or floors != 9 or not 1 <= count <= 8192:
        raise ValueError("unsupported A05 plan or art-viewer component limit (8192)")
    if len(record) < 210 + 84*count:
        raise ValueError("truncated component records")
    fields = dict(line.split("=", 1) for line in metadata.splitlines() if "=" in line)
    source = hashlib.sha256(b"STRATA/record/C1\0" + b"\x04\x00" + record).hexdigest()
    if fields.get("source_hash") != source or fields.get("building") != building:
        raise ValueError("A05 source hash/metadata mismatch")
    reader = csv.DictReader(io.StringIO(csv_bytes.decode("utf-8")))
    if reader.fieldnames != COLUMNS:
        raise ValueError("unexpected A05 mesh source columns")
    components = []
    last = ""
    for i, row in enumerate(reader):
        if i >= count or None in row:
            raise ValueError("invalid component count")
        comp = id_text(row["component"])
        role, material, *bounds = [int(row[k]) for k in COLUMNS[1:]]
        if comp <= last or not 1 <= role <= 6 or not 1 <= material <= 6:
            raise ValueError("invalid ID order, role or C1 material")
        last = comp
        if any(abs(x) > 10_000_000 for x in bounds) or any(
                bounds[j] >= bounds[j+3] for j in range(3)):
            raise ValueError("invalid component bounds")
        actual_id, actual_role, actual_material, *actual_bounds = struct.unpack_from(
            "<32sHH6q", record, 210 + 84*i)
        if (actual_id.hex(), actual_role, actual_material, actual_bounds) != (
                comp, role, material, bounds):
            raise ValueError("CSV differs from A05 source record")
        components.append((material, bounds))
    if len(components) != count:
        raise ValueError("component count mismatch")
    return world, parcel, history, source, components


def triangles(components):
    # Display only, direct extrusion of A05's exact C1 local AABB solids.
    # No new openings, portal state, world geometry or physics is authored here.
    points, packed = [], []
    faces = [
        ((0, 3, 2, 1), (0, 0, -1)), ((4, 5, 6, 7), (0, 0, 1)),
        ((0, 4, 7, 3), (-1, 0, 0)), ((1, 2, 6, 5), (1, 0, 0)),
        ((0, 1, 5, 4), (0, -1, 0)), ((3, 7, 6, 2), (0, 1, 0)),
    ]
    for material, bounds in components:
        x, y, z, a, b, c = [v/100 for v in bounds]
        v = [(x,y,z),(a,y,z),(a,b,z),(x,b,z),
             (x,y,c),(a,y,c),(a,b,c),(x,b,c)]
        points.extend(v)
        for corners, normal in faces:
            i,j,k,l = corners
            for index in (i,j,k,i,k,l):
                packed.extend((*v[index], *normal, material))
    return points, packed
