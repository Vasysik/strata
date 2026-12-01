//! Temporary integration harness against the actual A01 C1 implementation.
//! Not a second core. Move the DTO conversion to A00/A01's shared workspace.

use std::cell::RefCell;
use std::collections::BTreeMap;
use strata_core::{domain_hash, Manifest};
use strata_math::Vec3;
use strata_world::{ObjectKey, Stage};
use strata_a03_terrain::c1::{
    BasinTerrain, GradeOverlay, QueryError, TerrainTile, WorldContext,
};
use strata_a03_terrain::STEP_CM;

pub fn basin(manifest: &Manifest) -> Result<BasinTerrain, QueryError> {
    let g = manifest.genesis();
    let world = WorldContext {
        id: manifest.world_id().bytes(),
        horizontal_limit: g.l,
        vertical_limit: g.v,
        final_epoch: g.final_epoch,
    };
    let cache = RefCell::new(BTreeMap::new());
    BasinTerrain::s1_with(world, |x, z, scale, slot| {
        let key = (x, z, scale, slot);
        if let Some(value) = cache.borrow().get(&key).copied() {
            return value;
        }
        let cm = |v: i64| i64::try_from(i128::from(v) * i128::from(scale) * i128::from(STEP_CM));
        let (Ok(x), Ok(z)) = (cm(x), cm(z)) else {
            return 1001;
        };
        let anchor = Vec3 { x, y: 0, z };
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
        || tile.layer > 1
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
    let mut tagged = 10u16.to_le_bytes().to_vec();
    tagged.extend(&record);
    Ok((record, domain_hash(b"STRATA/record/C1", &tagged)))
}


/// One producer-owned result consumed unchanged by renderer and physics.
#[derive(Debug, PartialEq, Eq)]
pub struct HashedTile {
    pub tile: TerrainTile,
    pub record: Vec<u8>,
    pub source_hash: [u8; 32],
}

pub fn produce_tile(
    manifest: &Manifest,
    terrain: &BasinTerrain,
    chunk: (i64, i64),
    epoch: u32,
    grade: Option<&GradeOverlay>,
) -> Result<HashedTile, QueryError> {
    let world = manifest.world_id().bytes();
    if terrain.world().id != world {
        return Err(QueryError::WorldMismatch);
    }
    let tile = match grade {
        Some(g) => terrain.tile_with_grade(world, chunk, epoch, g)?,
        None => terrain.tile(world, chunk, epoch, 0)?,
    };
    let (record, source_hash) = tile_record(manifest, &tile)?;
    Ok(HashedTile {
        tile,
        record,
        source_hash,
    })
}

/// Evidence digest over the 1600 row-major tile hashes in a region.
/// NOT a new canonical record type. Reverse traversal must give the same digest.
pub fn region_evidence(
    manifest: &Manifest,
    terrain: &BasinTerrain,
    rx: i64,
    epoch: u32,
    grade: Option<&GradeOverlay>,
    reverse: bool,
) -> Result<[u8; 32], QueryError> {
    if ![-1, 0].contains(&rx) {
        return Err(QueryError::OutOfBounds);
    }
    let mut hashes = vec![[0u8; 32]; 1600];
    for index in 0..1600 {
        let i = if reverse { 1599 - index } else { index };
        let chunk = (rx * 40 + (i % 40) as i64, (i / 40) as i64);
        hashes[i] = produce_tile(manifest, terrain, chunk, epoch, grade)?.source_hash;
    }
    let bytes: Vec<u8> = hashes.into_iter().flatten().collect();
    Ok(domain_hash(b"STRATA/a03-region-evidence/C1", &bytes))
}

pub fn read_s1_manifest(
    manifest: &[u8],
    generator: &[u8],
    params: &[u8],
) -> Result<Manifest, QueryError> {
    let m = Manifest::decode(manifest).map_err(|_| QueryError::NonCanonical)?;
    m.verify_generator(generator)
        .map_err(|_| QueryError::WorldMismatch)?;
    m.verify_parameters(params)
        .map_err(|_| QueryError::WorldMismatch)?;
    let g = m.genesis();
    if g.namespace != *b"STRATA-S1-DEV001"
        || g.seed != std::array::from_fn(|i| i as u8)
        || g.final_epoch != 6
        || g.l != 1_000_000_000_000
        || g.v != 10_000_000
    {
        return Err(QueryError::WorldMismatch);
    }
    Ok(m)
}

#[cfg(test)]
mod tests {
    use super::*;
    use strata_a03_terrain::c1::GradePatch;
    use strata_world::fixture::dev_manifest;

    #[test]
    fn actual_a01_world_sampler_and_record() {
        // A01 golden fixture only: never advertised as shared S1.
        let m = dev_manifest([42; 32]);
        let a = basin(&m).unwrap();
        let b = basin(&m).unwrap();
        let id = m.world_id().bytes();
        let grade = GradeOverlay::new(
            a.world(),
            6,
            vec![GradePatch {
                parcel: [1; 32],
                min_x: -2_000,
                min_z: 0,
                max_x: 2_000,
                max_z: 10_000,
                epoch: 2,
                delta_cm: -300,
            }],
        )
        .unwrap();
        let left = produce_tile(&m, &a, (-1, 0), 6, Some(&grade)).unwrap();
        let right = produce_tile(&m, &a, (0, 0), 6, Some(&grade)).unwrap();
        let reverse_right = produce_tile(&m, &b, (0, 0), 6, Some(&grade)).unwrap();
        let reverse_left = produce_tile(&m, &b, (-1, 0), 6, Some(&grade)).unwrap();
        assert_eq!(left, reverse_left);
        assert_eq!(right, reverse_right);
        assert_eq!(left.record.len(), 1057);
        assert_eq!(&left.record[..2], &1u16.to_le_bytes());
        assert_eq!(&left.record[2..34], &id);
        assert_ne!(left.source_hash, right.source_hash);
        for row in 0..11 {
            assert_eq!(left.tile.heights[row * 11 + 10], right.tile.heights[row * 11]);
        }
        let west = region_evidence(&m, &a, -1, 6, Some(&grade), false).unwrap();
        let east = region_evidence(&m, &a, 0, 6, Some(&grade), false).unwrap();
        assert_eq!(east, region_evidence(&m, &b, 0, 6, Some(&grade), true).unwrap());
        assert_eq!(west, region_evidence(&m, &b, -1, 6, Some(&grade), true).unwrap());
        assert_ne!(east, west);
        for z in 0..40 {
            let l = produce_tile(&m, &a, (-1, z), 6, Some(&grade)).unwrap();
            let r = produce_tile(&m, &b, (0, z), 6, Some(&grade)).unwrap();
            for row in 0..11 {
                assert_eq!(l.tile.heights[row * 11 + 10], r.tile.heights[row * 11]);
            }
        }
        assert!(a.query([0; 32], 0, 0, 0, 0).is_err());
    }
}
