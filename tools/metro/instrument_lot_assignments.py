"""Instrument the exact #44 decision point in disposable build sources.

Copy organic.rs to organic.original.rs in the disposable history src before
replacing organic.rs with this command's output; analogously retain
hq_metro.original.rs alongside the instrumented hq_metro.rs. No producer tree is edited
by this tool. Instrumented builds preserve the prior #47 planning digest;
event hashes are explicitly development-only lot-assignment receipts.
"""
import argparse
import hashlib
import sys
from pathlib import Path


ORGANIC_BLOB = "d2ba720b6c29267988a03ddef478df87e4a85ce0"
VEC = "        let mut lots: Vec<Lot> = Vec::new();"
PUSH = "                                    lots.push(l);"
FIELD = "    pub frames: Vec<StateFrame>,"
INIT = "            frames,"
CONTEXT = '    bytes.extend_from_slice(include_bytes!("../../strata-history/src/organic.rs"));'
METRICS = "    let mut lots=0usize;let mut streets=0usize;let mut housed=0u32;let mut diagonal=0usize;"
OUTPUT = '    fs::write(out.join("metro.tsv"),tsv).map_err(|e|e.to_string())?;'

RECORD = """/// Actual accepted planning decision; not a construction or state event.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LotAssignment {
    pub id: Hash,
    pub subject: Hash,
    pub street: Hash,
    pub street_parent: Option<Hash>,
    pub district: u8,
    pub epoch: u32,
    pub purpose: Use,
    pub population_target: u32,
    pub purpose_target: u32,
    pub capacity_before: u32,
    pub capacity_added: u32,
    pub frontage_side: i64,
    pub grade_min_cm: i64,
    pub grade_max_cm: i64,
    pub street_width_cm: i64,
}

fn accepted_assignment(
    context: &Hash,
    town: u8,
    epoch: u32,
    pop: u32,
    need: u32,
    prior: u32,
    side: i64,
    lot: &Lot,
    street: &Street,
) -> LotAssignment {
    let mut bytes = context.to_vec();
    bytes.extend_from_slice(&[town]);
    bytes.extend_from_slice(&epoch.to_le_bytes());
    bytes.extend_from_slice(&lot.id);
    bytes.extend_from_slice(&lot.street);
    bytes.push(u8::from(street.parent.is_some()));
    bytes.extend_from_slice(&street.parent.unwrap_or([0; 32]));
    bytes.push(match lot.purpose { Use::Housing => 0, Use::Workshop => 1, Use::Public => 2 });
    for v in [pop, need, prior, lot.capacity] {
        bytes.extend_from_slice(&v.to_le_bytes());
    }
    for v in [side, lot.grade_min_cm, lot.grade_max_cm, street.width_cm] {
        bytes.extend_from_slice(&v.to_le_bytes());
    }
    LotAssignment {
        id: domain_hash(b"STRATA/organic-lot-assignment/dev1", &bytes),
        subject: lot.id, street: lot.street, street_parent: street.parent,
        district: town, epoch, purpose: lot.purpose,
        population_target: pop, purpose_target: need, capacity_before: prior,
        capacity_added: lot.capacity, frontage_side: side,
        grade_min_cm: lot.grade_min_cm, grade_max_cm: lot.grade_max_cm,
        street_width_cm: street.width_cm,
    }
}
"""


def exactly(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"source anchor missing/ambiguous: {old}")
    return source.replace(old, new, 1)


def instrument_organic(data):
    oid = hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()
    if oid != ORGANIC_BLOB:
        raise ValueError("expected exact #44 organic.rs source")
    source = data.decode()
    source = exactly(source, FIELD, FIELD + "\n    pub assignments: Vec<LotAssignment>,")
    source = exactly(source, "#[derive(Clone, Debug, Eq, PartialEq)]\npub struct District {",
                     RECORD + "\n#[derive(Clone, Debug, Eq, PartialEq)]\npub struct District {")
    source = exactly(source, VEC, VEC + "\n        let mut assignments = Vec::new();")
    source = exactly(source, PUSH, """                                    let prior = lots.iter().filter(|p| p.purpose == purpose)
                                        .map(|p| p.capacity).sum();
                                    assignments.push(accepted_assignment(
                                        &context, town.id, epoch, demand, need, prior, side, &l, s,
                                    ));
""" + PUSH)
    return exactly(source, INIT, INIT + "\n            assignments,")


def instrument_metro(source):
    source = exactly(source, CONTEXT, CONTEXT.replace("organic.rs", "organic.original.rs"))
    own = '    bytes.extend_from_slice(include_bytes!("hq_metro.rs"));'
    source = exactly(source, own, own.replace("hq_metro.rs", "hq_metro.original.rs"))
    source = exactly(source, METRICS,
        '    let mut assignment_tsv = format!("H\\t{}\\tLOT_ASSIGNMENT_DEV1\\n", hex(&ctx));\n' + METRICS)
    target = "        let id=d.town.id;"
    source = exactly(source, target, target + """
        for e in &d.assignments {
            writeln!(
                assignment_tsv,
                "A\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}\\t{}",
                hex(&e.id), hex(&e.subject), hex(&e.street),
                e.street_parent.as_ref().map(|hash| hex(hash)).unwrap_or_default(),
                e.district, e.epoch, e.purpose.name(), e.population_target,
                e.purpose_target, e.capacity_before, e.capacity_added,
                e.frontage_side, e.grade_min_cm, e.grade_max_cm, e.street_width_cm,
            ).unwrap();
        }""")
    return exactly(source, OUTPUT, OUTPUT + '\n    fs::write(out.join("lot-assignments.tsv"), assignment_tsv).map_err(|e|e.to_string())?;')


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("component", choices=("organic", "metro"))
    p.add_argument("path", type=Path)
    args = p.parse_args()
    if args.component == "organic":
        result = instrument_organic(args.path.read_bytes())
    else:
        result = instrument_metro(args.path.read_text())
    sys.stdout.write(result)
