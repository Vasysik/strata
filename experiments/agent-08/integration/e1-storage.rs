//! Local acceptance-test adapter to the real A09 Replica, not an E1 wire codec.
//! One command, one private snapshot file; no listener or public service.
use std::{
    env, fs,
    io::{self, Read},
    path::Path,
};
use strata_a09_signed_log::{decode_manifest, Evidence, Hash, InventoryEntry, Replica, Status};

fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write;
    let mut result = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(result, "{b:02x}").unwrap();
    }
    result
}

fn unhex(s: &str, max: usize) -> Vec<u8> {
    assert!(s.is_ascii() && s.len() % 2 == 0 && s.len() <= max * 2);
    (0..s.len())
        .step_by(2)
        .map(|i| u8::from_str_radix(&s[i..i + 2], 16).unwrap())
        .collect()
}

fn hash(s: &str) -> Hash {
    unhex(s, 32).try_into().unwrap()
}

fn optional(s: &str) -> Option<Hash> {
    if s == "-" {
        None
    } else {
        Some(hash(s))
    }
}

fn entry(fields: &[&str]) -> InventoryEntry {
    InventoryEntry {
        id: hash(fields[0]),
        digest: hash(fields[1]),
    }
}

fn main() {
    // All errors terminate nonzero. A08 must not generate a receipt on error.
    let args: Vec<_> = env::args().collect();
    assert!(args.len() >= 6);
    let path = Path::new(&args[1]);
    let manifest = fs::read_to_string(&args[2]).unwrap();
    let manifest = decode_manifest(&unhex(manifest.trim(), 160)).unwrap();
    let region = [args[3].parse().unwrap(), args[4].parse().unwrap()];
    let world = manifest.world_id().bytes();
    let mut replica = if path.exists() {
        Replica::load(path, world, region, &manifest).unwrap()
    } else {
        Replica::new(world, region, &manifest).unwrap()
    };
    match args[5].as_str() {
        "inventory" => {
            assert_eq!(args.len(), 8);
            let page = replica
                .inventory(optional(&args[6]), optional(&args[7]))
                .unwrap();
            println!(
                "{} {} {}",
                hex(&page.snapshot),
                u8::from(page.more),
                u8::from(page.restart)
            );
            for e in page.entries {
                println!("{} {}", hex(&e.id), hex(&e.digest));
            }
        }
        "wants" | "batch" => {
            assert_eq!(args.len(), 6);
            let mut input = String::new();
            io::stdin()
                .take(128 * 1024 + 1)
                .read_to_string(&mut input)
                .unwrap();
            assert!(input.len() <= 128 * 1024);
            let rows: Vec<_> = input
                .lines()
                .map(|line| line.split_ascii_whitespace().collect::<Vec<_>>())
                .collect();
            if args[5] == "wants" {
                assert!(rows.len() <= 64 && rows.iter().all(|r| r.len() == 2));
                let entries: Vec<_> = rows.iter().map(|r| entry(r)).collect();
                for e in replica.wants(&entries).unwrap() {
                    println!("{} {}", hex(&e.id), hex(&e.digest));
                }
            } else {
                assert!(!rows.is_empty() && rows.len() <= 32);
                assert!(rows.iter().all(|r| r.len() == 3));
                let entries: Vec<_> = rows
                    .iter()
                    .map(|r| (entry(r), unhex(r[2], 1512)))
                    .collect();
                for outcome in replica.durable_batch(path, &entries).unwrap() {
                    let (evidence, status) = match outcome.evidence {
                        Evidence::Persisted(s) => (
                            "persisted",
                            match s {
                                Status::Pending => "pending",
                                Status::Applied => "applied",
                                Status::Invalid => "invalid",
                                Status::Quarantined => "quarantined",
                            },
                        ),
                        Evidence::ChangedVariant => ("changed", "-"),
                        Evidence::Rejected => ("rejected", "-"),
                        Evidence::Quota => ("quota", "-"),
                    };
                    println!(
                        "{} {} {} {}",
                        hex(&outcome.entry.id),
                        hex(&outcome.entry.digest),
                        evidence,
                        status
                    );
                }
            }
        }
        "exact" => {
            assert_eq!(args.len(), 8);
            let e = InventoryEntry {
                id: hash(&args[6]),
                digest: hash(&args[7]),
            };
            if let Some(frame) = replica.exact_frame(e) {
                println!("{}", hex(&frame));
            } else if replica.frames(&[e.id]).unwrap().is_empty() {
                println!("missing");
            } else {
                println!("changed");
            }
        }
        _ => panic!("unknown local test operation"),
    }
}
