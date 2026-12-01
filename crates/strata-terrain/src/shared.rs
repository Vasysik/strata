//! Canonical producer adapter using A01 shared C1 records; no independent record codec.

use std::cell::RefCell;
use std::collections::BTreeMap;
use strata_a03_terrain::c1::{BasinTerrain, GradeOverlay, GradePatch, QueryError, WorldContext};
use strata_a03_terrain::STEP_CM;
use strata_core::{domain_hash, Manifest};
use strata_math::Vec3;
use strata_world::records::{
    GradeOverlay as SharedGrade, MaterialId, TerrainQuery, TerrainRequest,
    TerrainSample as SharedSample, TerrainTile as SharedTile,
};
use strata_world::{ChunkKey, ObjectKey, Stage};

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

/// No independent record codec: project the isolated producer DTO into A01 types.
pub fn grade_from_shared(
    manifest: &Manifest,
    terrain: &BasinTerrain,
    through_epoch: u32,
    patches: &[SharedGrade],
) -> Result<GradeOverlay, QueryError> {
    if terrain.world().id != manifest.world_id().bytes() {
        return Err(QueryError::WorldMismatch);
    }
    let mut local = Vec::with_capacity(patches.len());
    for patch in patches {
        patch
            .encode_body(manifest)
            .map_err(|_| QueryError::NonCanonical)?;
        local.push(GradePatch {
            parcel: patch.parcel,
            min_x: patch.min_x,
            min_z: patch.min_z,
            max_x: patch.max_x,
            max_z: patch.max_z,
            epoch: patch.epoch,
            delta_cm: patch.delta_cm,
        });
    }
    GradeOverlay::new(terrain.world(), through_epoch, local)
}

pub fn produce_query(
    manifest: &Manifest,
    terrain: &BasinTerrain,
    request: TerrainRequest,
    grade: Option<&GradeOverlay>,
) -> Result<TerrainQuery, QueryError> {
    let world = manifest.world_id().bytes();
    let (x, z, epoch, layer) = (request.x, request.z, request.epoch, request.layer);
    let s = match grade {
        Some(g) => terrain.query_with_grade(world, x, z, epoch, layer, g)?,
        None => terrain.query(world, x, z, epoch, layer)?,
    };
    let query = TerrainQuery {
        request,
        sample: SharedSample {
            natural_y: s.natural_y,
            surface_y: s.surface_y,
            water_y: s.water_y,
            slope_permille: s.slope_permille,
            biome: s.biome,
            soil: s.soil,
            resource: s.resource,
            moisture: s.moisture,
            flood_risk: s.flood_risk,
            suitability: s.suitability,
            drainage_to: s.drainage_to,
            discharge: s.discharge,
            quality: s.quality,
        },
    };
    query
        .encode(manifest)
        .map_err(|_| QueryError::NonCanonical)?;
    Ok(query)
}

/// One producer-owned result consumed unchanged by renderer and physics.
#[derive(Debug, PartialEq, Eq)]
pub struct HashedTile {
    pub tile: SharedTile,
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
    let tile = SharedTile {
        chunk: ChunkKey {
            cx: tile.chunk.0,
            cz: tile.chunk.1,
        },
        epoch: tile.epoch,
        layer: tile.layer,
        origin: Vec3 {
            x: tile.origin.0,
            y: tile.origin.1,
            z: tile.origin.2,
        },
        step_cm: tile.step_cm,
        heights: tile.heights,
        material: MaterialId::try_from(tile.material).map_err(|_| QueryError::UnknownKind)?,
    };
    let record = tile
        .encode(manifest)
        .map_err(|_| QueryError::NonCanonical)?;
    let source_hash = tile.hash(manifest).map_err(|_| QueryError::NonCanonical)?;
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
    use strata_world::fixture::dev_manifest;

    #[test]
    fn actual_a01_world_sampler_and_record() {
        // A01 golden fixture only: never advertised as shared S1.
        let m = dev_manifest([42; 32]);
        let a = basin(&m).unwrap();
        let b = basin(&m).unwrap();
        let id = m.world_id().bytes();
        let grade = grade_from_shared(
            &m,
            &a,
            6,
            &[SharedGrade {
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
        assert_eq!(SharedTile::decode(&left.record, &m).unwrap(), left.tile);
        assert_eq!(
            SharedTile::indices(),
            strata_a03_terrain::c1::TerrainTile::indices()
        );
        assert_ne!(left.source_hash, right.source_hash);
        for row in 0..11 {
            assert_eq!(
                left.tile.heights[row * 11 + 10],
                right.tile.heights[row * 11]
            );
        }
        let west = region_evidence(&m, &a, -1, 6, Some(&grade), false).unwrap();
        let east = region_evidence(&m, &a, 0, 6, Some(&grade), false).unwrap();
        assert_eq!(
            east,
            region_evidence(&m, &b, 0, 6, Some(&grade), true).unwrap()
        );
        assert_eq!(
            west,
            region_evidence(&m, &b, -1, 6, Some(&grade), true).unwrap()
        );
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
