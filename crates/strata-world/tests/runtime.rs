use strata_math::{Aabb, Vec3};
use strata_world::fixture::dev_manifest;
use strata_world::records::{MaterialId, ParcelPlan, TerrainTile};
use strata_world::runtime::{RuntimeError, RuntimeWorld, MAX_CHUNKS};
use strata_world::{ChunkKey, RegionKey};

fn v(x: i64, y: i64, z: i64) -> Vec3 {
    Vec3 { x, y, z }
}

fn package() -> Vec<u8> {
    let m = dev_manifest([0; 32]);
    let g = b"fixture-generator-v1";
    let p = b"fixture-parameters-v1";
    let mut bytes = m.world_id().bytes().to_vec();
    bytes.extend(m.encode());
    bytes.extend((g.len() as u32).to_le_bytes());
    bytes.extend((p.len() as u32).to_le_bytes());
    bytes.extend(g);
    bytes.extend(p);
    bytes
}

#[test]
fn verified_world_and_bounded_windows() {
    let bytes = package();
    let w = RuntimeWorld::open(&bytes).unwrap();
    let keys = w.window(-1, -1, 8).unwrap();
    assert_eq!(keys.len(), MAX_CHUNKS);
    assert_eq!(keys[0].key, ChunkKey { cx: -1, cz: -1 });
    assert_eq!(keys, w.window(-10_000, -10_000, 8).unwrap());
    assert_eq!(w.window(0, 0, 9), Err(RuntimeError::Limit));
    assert_eq!(w.window(i64::MAX, 0, 1), Err(RuntimeError::Coordinate));
    let edge = w.window(999_999_999_999, 0, 1).unwrap();
    assert_eq!(edge.len(), 3);
    let mut corrupt = bytes.clone();
    corrupt[0] ^= 1;
    assert!(matches!(
        RuntimeWorld::open(&corrupt),
        Err(RuntimeError::World)
    ));
    let last = corrupt.len() - 1;
    corrupt = bytes.clone();
    corrupt[last] ^= 1;
    assert!(matches!(
        RuntimeWorld::open(&corrupt),
        Err(RuntimeError::Commitment)
    ));
    assert!(RuntimeWorld::open(&bytes[..199]).is_err());
}

#[test]
fn admission_and_half_open_lot_coverage() {
    let m = dev_manifest([0; 32]);
    let w = RuntimeWorld::open(&package()).unwrap();
    let tile = TerrainTile {
        chunk: ChunkKey { cx: -1, cz: 0 },
        epoch: 0,
        layer: 0,
        origin: v(-10_000, 0, 0),
        step_cm: 1000,
        heights: vec![0; 121],
        material: MaterialId::Concrete,
    };
    let mut bytes = tile.encode(&m).unwrap();
    let hash = tile.hash(&m).unwrap();
    assert_eq!(w.verify_tile(tile.chunk, 0, 0, hash, &bytes), Ok(()));
    assert_eq!(
        w.verify_tile(tile.chunk, 1, 0, hash, &bytes),
        Err(RuntimeError::Mismatch)
    );
    assert_eq!(
        w.verify_tile(tile.chunk, 0, 1, hash, &bytes),
        Err(RuntimeError::Mismatch)
    );
    bytes[87] ^= 1;
    assert!(w.verify_tile(tile.chunk, 0, 0, hash, &bytes).is_err());
    let parcel = ParcelPlan {
        id: [1; 32],
        region: RegionKey { rx: 0, rz: 0 },
        birth_epoch: 1,
        history: [2; 32],
        footprint: Aabb {
            min: v(9_000, 0, 9_000),
            max: v(20_000, 100, 10_000),
        },
        entrance: v(9_000, 0, 9_500),
        road: [3; 32],
        typology: 1,
        grade_delta_cm: 0,
        maintenance: 900,
        abandoned: false,
    };
    let bytes = parcel.encode(&m).unwrap();
    let requests = w.parcel_chunks(parcel.hash(&m).unwrap(), &bytes).unwrap();
    assert_eq!(
        requests.iter().map(|r| r.key).collect::<Vec<_>>(),
        vec![ChunkKey { cx: 0, cz: 0 }, ChunkKey { cx: 1, cz: 0 },]
    );
    assert!(w.parcel_chunks([0; 32], &bytes).is_err());
}
