//! Golden vectors for actual native/WASM parity, not a released world.
use crate::{edge_id, grid_at, grid_id, Grid, ObjectKey, Stage};
use std::fmt::Write as _;
use strata_core::{
    commitment, hex, Genesis, Hash, Manifest, CHUNK_CM, LIMIT, REGION_CM, VERTICAL_LIMIT,
};
use strata_math::{Coord, Vec3};

pub const CASES: [(i64, i64, u32, u64, u64); 5] = [
    (-REGION_CM - 1, -1, 1, 0, 0),
    (-REGION_CM, 0, 2, 0, 0),
    (-1, CHUNK_CM - 1, 3, 7, 3),
    (0, CHUNK_CM, 8, 7, 3),
    (LIMIT - 1, -LIMIT, 13, u64::MAX, u64::MAX),
];
pub fn dev_manifest(seed: Hash) -> Manifest {
    Manifest::new(Genesis {
        namespace: *b"strata-dev-a01\0\0",
        seed,
        generator: commitment(b"fixture-generator-v1"),
        parameters: commitment(b"fixture-parameters-v1"),
        l: LIMIT,
        v: VERTICAL_LIMIT,
        final_epoch: 100,
        revision: 1,
    })
    .unwrap()
}
pub fn vector_text() -> String {
    let mut out = String::new();
    for seed in [std::array::from_fn(|i| i as u8), [0; 32]] {
        let m = dev_manifest(seed);
        writeln!(&mut out, "world={}", hex(&m.world_id().bytes())).unwrap();
        writeln!(&mut out, "manifest={}", hex(&m.encode())).unwrap();
        for (x, z, s, slot, draw) in CASES {
            let (xc, zc) = (Coord::new(x).unwrap(), Coord::new(z).unwrap());
            let region = grid_at(Grid::Region, &m, xc, zc).unwrap();
            let chunk = grid_at(Grid::Chunk, &m, xc, zc).unwrap();
            let id = ObjectKey {
                stage: Stage::try_from(s).unwrap(),
                parent: region,
                anchor: Vec3 { x, y: 0, z },
                birth_epoch: 1,
                slot,
            }
            .id(&m)
            .unwrap();
            writeln!(
                &mut out,
                "{x},{z},{s},{slot},{draw}:{}:{}:{}:{:016x}",
                hex(&region),
                hex(&chunk),
                hex(&id.bytes()),
                id.sample(draw)
            )
            .unwrap();
        }
    }
    extended_vectors(&mut out);
    out
}

fn extended_vectors(out: &mut String) {
    let mut g = dev_manifest(std::array::from_fn(|i| i as u8))
        .genesis()
        .clone();
    g.l = 6_400_001;
    g.v = 12_345;
    g.final_epoch = 6;
    g.revision = 2;
    let m = Manifest::new(g).unwrap();
    writeln!(out, "extended-manifest={}", hex(&m.encode())).unwrap();
    writeln!(out, "extended-world={}", hex(&m.world_id().bytes())).unwrap();
    writeln!(
        out,
        "macro(-2,0)={}",
        hex(&grid_id(Grid::Macro, &m, -2, 0).unwrap())
    )
    .unwrap();
    writeln!(
        out,
        "macro-edge(-2,-1)={}",
        hex(&edge_id(&m, Grid::Macro, (-2, 0), (-1, 0)).unwrap())
    )
    .unwrap();
    writeln!(
        out,
        "region-edge(-1,0)={}",
        hex(&edge_id(&m, Grid::Region, (-1, 0), (0, 0)).unwrap())
    )
    .unwrap();

    let mut parent = [0; 32];
    let mut last = None;
    for (name, stage, y, epoch, slot) in [
        ("settlement", Stage::Settlement, 1234, 1, 1),
        ("parcel", Stage::Parcel, 1234, 2, 2),
        ("building", Stage::Building, 1234, 3, 3),
        ("component", Stage::Component, 2345, 3, 4),
    ] {
        let id = ObjectKey {
            stage,
            parent,
            anchor: Vec3 { x: -100, y, z: 100 },
            birth_epoch: epoch,
            slot,
        }
        .id(&m)
        .unwrap();
        parent = id.bytes();
        writeln!(out, "{name}={}", hex(&parent)).unwrap();
        last = Some(id);
    }
    let bound = (1u64 << 63) + 1;
    let (value, accepted) = last.unwrap().bounded(4, bound).unwrap();
    writeln!(
        out,
        "bounded-start=4,bound={bound},accepted={accepted},value={value}"
    )
    .unwrap();
}
