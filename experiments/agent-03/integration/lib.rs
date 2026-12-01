//! Temporary integration harness against the actual A01 C1 implementation.
//! Not a second core. Move the DTO conversion to A00/A01's shared workspace.

use std::cell::RefCell;
use std::collections::BTreeMap;
use strata_a01_core::{commitment, Manifest, ObjectKey, Stage, Vec3};
use strata_a03_terrain::c1::{BasinTerrain, QueryError, TerrainTile, WorldContext};
use strata_a03_terrain::STEP_CM;

pub fn basin(manifest: &Manifest, mx: i32, mz: i32) -> Result<BasinTerrain, QueryError> {
    let g = manifest.genesis();
    let world = WorldContext {
        id: manifest.world_id().bytes(),
        horizontal_limit: g.l,
        vertical_limit: g.v,
        final_epoch: g.final_epoch,
    };
    let cache = RefCell::new(BTreeMap::new());
    BasinTerrain::generate_with(world, mx, mz, |x, z, scale, slot| {
        let key = (x, z, scale, slot);
        if let Some(value) = cache.borrow().get(&key).copied() {
            return value;
        }
        let anchor = Vec3 {
            x: x * scale * STEP_CM,
            y: 0,
            z: z * scale * STEP_CM,
        };
        let object = ObjectKey {
            stage: Stage::Geology,
            parent: [0; 32],
            anchor,
            birth_epoch: 0,
            slot,
        };
        // Out-of-domain halo samples make the whole generation fail; never
        // silently substitute an unkeyed value for a canonical sample.
        let value = match object.id(manifest).and_then(|id| id.bounded(0, 2001)) {
            Ok((v, _)) => v as i64 - 1000,
            Err(_) => 1001,
        };
        cache.borrow_mut().insert(key, value);
        value
    })
}

/// S1 type-10 fixture encoder; shared codec ownership remains with A01.
/// The record hash uses A01's SHA-256, with C1 domain and type prefix.
pub fn tile_record(
    manifest: &Manifest,
    tile: &TerrainTile,
) -> Result<(Vec<u8>, [u8; 32]), QueryError> {
    if tile.heights.len() != 121
        || tile.step_cm != 1000
        || tile.layer != 0
        || ![1, 3].contains(&tile.material)
        || tile.epoch > manifest.genesis().final_epoch
    {
        return Err(QueryError::UnknownKind);
    }
    let x = tile.chunk.0.checked_mul(10_000).ok_or(QueryError::OutOfBounds)?;
    let z = tile.chunk.1.checked_mul(10_000).ok_or(QueryError::OutOfBounds)?;
    if tile.origin != (x, 0, z) {
        return Err(QueryError::OutOfBounds);
    }
    for (i, &y) in tile.heights.iter().enumerate() {
        let px = x.checked_add((i % 11) as i64 * 1000).ok_or(QueryError::OutOfBounds)?;
        let pz = z.checked_add((i / 11) as i64 * 1000).ok_or(QueryError::OutOfBounds)?;
        Vec3 { x: px, y, z: pz }
            .validate(manifest)
            .map_err(|_| QueryError::OutOfBounds)?;
    }
    let mut record = Vec::with_capacity(1057);
    record.extend(1u16.to_le_bytes());
    record.extend(manifest.world_id().bytes());
    record.extend(tile.chunk.0.to_le_bytes());
    record.extend(tile.chunk.1.to_le_bytes());
    record.extend(tile.epoch.to_le_bytes());
    record.push(tile.layer);
    for v in [tile.origin.0, tile.origin.1, tile.origin.2] {
        record.extend(v.to_le_bytes());
    }
    record.extend(tile.step_cm.to_le_bytes());
    record.extend(121u32.to_le_bytes());
    for y in &tile.heights {
        record.extend(y.to_le_bytes());
    }
    record.extend(tile.material.to_le_bytes());
    let mut tagged = b"STRATA/record/C1\0".to_vec();
    tagged.extend(10u16.to_le_bytes());
    tagged.extend(&record);
    Ok((record, commitment(&tagged)))
}

#[cfg(test)]
mod tests {
    use super::*;
    use strata_a01_core::dev_manifest;

    #[test]
    fn actual_a01_world_sampler_and_record() {
        let m = dev_manifest([42; 32]);
        let a = basin(&m, -1, 0).unwrap();
        let b = basin(&m, -2, 0).unwrap();
        let id = m.world_id().bytes();
        let left = a.tile(id, (-641, 10), 0, 0).unwrap();
        let repeat = b.tile(id, (-641, 10), 0, 0).unwrap();
        let right = a.tile(id, (-640, 10), 0, 0).unwrap();
        assert_eq!(left, repeat);
        let (bytes, hash) = tile_record(&m, &left).unwrap();
        assert_eq!(bytes.len(), 1057);
        assert_eq!(&bytes[..2], &1u16.to_le_bytes());
        assert_eq!(&bytes[2..34], &id);
        assert_eq!(tile_record(&m, &repeat).unwrap().1, hash);
        for row in 0..11 {
            assert_eq!(left.heights[row * 11 + 10], right.heights[row * 11]);
        }
        assert_ne!(hash, tile_record(&m, &right).unwrap().1);
        assert!(a.query([0; 32], -6_400_000, 0, 0, 0).is_err());
    }
}
