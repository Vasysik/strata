//! Golden vectors for actual native/WASM parity, not a released world.
use crate::{grid_at, Grid, ObjectKey, Stage};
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
    out
}
