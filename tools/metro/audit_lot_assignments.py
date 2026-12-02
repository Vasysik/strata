"""Independently verify and source-bind actual dev lot assignment receipts."""
import argparse
import hashlib
import struct
from collections import defaultdict
from pathlib import Path


def require(ok, message):
    if not ok:
        raise ValueError(message)


def table(file):
    return [s.split("\t") for s in file.read_text().splitlines()]


def event_hash(context, row):
    _, _, lot, street, parent, town, epoch, use, pop, need, before, added, side, lo, hi, width = row
    raw = bytes.fromhex(context) + struct.pack("<BI", int(town), int(epoch))
    raw += bytes.fromhex(lot) + bytes.fromhex(street)
    raw += bytes([bool(parent)]) + (bytes.fromhex(parent) if parent else bytes(32))
    raw += bytes([{"housing": 0, "workshop": 1, "public": 2}[use]])
    raw += struct.pack("<IIIIqqqq", *map(int, (pop, need, before, added, side, lo, hi, width)))
    return hashlib.sha256(b"STRATA/organic-lot-assignment/dev1\0" + raw).hexdigest()


def verify(metro, assignments):
    source, events = table(metro), table(assignments)
    context = source[0][2]
    require(events[0] == ["H", context, "LOT_ASSIGNMENT_DEV1"], "invalid event context/scope")
    lots = {r[2]: r for r in source if r[0] == "L"}
    streets = {r[2]: r for r in source if r[0] == "S"}
    epoch_pop = {(r[1], r[2]): int(r[3]) for r in source if r[0] == "F"}
    previous = defaultdict(int)
    last_epoch = defaultdict(int)
    event_ids = set()
    observed = set()
    for r in events[1:]:
        require(len(r) == 16 and r[0] == "A", "invalid assignment record")
        _, key, lot, street, parent, town, epoch, use, pop, need, before, added, side, lo, hi, width = r
        require(lot in lots and street in streets, "unknown assignment source IDs")
        require(r[1] == event_hash(context, r), "assignment digest mismatch")
        require(key not in event_ids and lot not in observed, "duplicate assignment or subject")
        require(lots[lot][1:7] == [town, lot, street, epoch, use, added], "assignment source disagrees with lot")
        require(streets[street][1] == town and int(streets[street][3]) <= int(epoch)
                and streets[street][4] == width, "street age or dimensions disagree")
        require(not parent or (parent in streets and streets[parent][1] == town
                              and int(streets[parent][3]) <= int(epoch)), "invalid street parent")
        require(int(side) in (-1, 1) and int(lo) <= int(hi), "invalid construction-site constraint")
        population = epoch_pop[town, epoch]
        target = {
            "housing": population,
            "workshop": population // 8 if int(epoch) >= 2 else 0,
            "public": population // 4 if int(epoch) >= 3 else 0,
        }[use]
        require(int(epoch) >= last_epoch[town] and int(pop) == population, "invalid temporal source")
        require(0 <= int(before) == previous[town, use] < int(need) == target and int(added) > 0,
                "assignment does not follow unmet causal demand")
        last_epoch[town] = int(epoch)
        previous[town, use] += int(added)
        observed.add(lot)
        event_ids.add(key)
    require(observed == set(lots), "missing lot assignments")
    return len(observed)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("export_dir", type=Path)
    args = p.parse_args()
    print(verify(args.export_dir / "metro.tsv", args.export_dir / "lot-assignments.tsv"))
