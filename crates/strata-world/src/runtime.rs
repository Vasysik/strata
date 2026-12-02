//! Non-authoritative streaming/record admission for a verified C1 world.
//! No generation, no mesh, no physics and no change to canonical encodings.
use crate::records::{ParcelPlan, TerrainTile};
use crate::{grid_id, ChunkKey, Grid};
use strata_core::{Hash, Manifest, CHUNK_CM, MANIFEST_LEN};
use strata_math::Vec3;

pub const MAX_RADIUS: u32 = 8;
pub const MAX_CHUNKS: usize = 289;
pub const MAX_DOCUMENT: usize = 2 * 1024 * 1024;
pub const MAX_INPUT: usize = 2 * MAX_DOCUMENT + 200;
pub const TILE_BYTES: usize = 1057;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u32)]
pub enum RuntimeError {
    Input = 1,
    Closed = 2,
    Genesis = 3,
    Commitment = 4,
    World = 5,
    Coordinate = 6,
    Limit = 7,
    Record = 8,
    Mismatch = 9,
}

type Result<T> = std::result::Result<T, RuntimeError>;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ChunkRequest {
    pub key: ChunkKey,
    pub id: Hash,
}

pub struct RuntimeWorld {
    manifest: Manifest,
}

impl RuntimeWorld {
    /// Package: expected WorldId (32), manifest (160), two u32 LE document
    /// lengths, exact generator bytes, exact parameter bytes.
    pub fn open(package: &[u8]) -> Result<Self> {
        if package.len() < 200 || package.len() > MAX_INPUT {
            return Err(RuntimeError::Input);
        }
        let manifest =
            Manifest::decode(&package[32..32 + MANIFEST_LEN]).map_err(|_| RuntimeError::Genesis)?;
        if manifest.world_id().bytes() != package[..32] {
            return Err(RuntimeError::World);
        }
        let g = u32::from_le_bytes(package[192..196].try_into().unwrap()) as usize;
        let p = u32::from_le_bytes(package[196..200].try_into().unwrap()) as usize;
        if g == 0 || p == 0 || g > MAX_DOCUMENT || p > MAX_DOCUMENT || 200 + g + p != package.len()
        {
            return Err(RuntimeError::Input);
        }
        manifest
            .verify_generator(&package[200..200 + g])
            .map_err(|_| RuntimeError::Commitment)?;
        manifest
            .verify_parameters(&package[200 + g..])
            .map_err(|_| RuntimeError::Commitment)?;
        Ok(Self { manifest })
    }

    fn complete_tile(&self, cx: i64, cz: i64) -> bool {
        let l = i128::from(self.manifest.genesis().l);
        [cx, cz].into_iter().all(|v| {
            let origin = i128::from(v) * i128::from(CHUNK_CM);
            origin >= -l && origin + i128::from(CHUNK_CM) < l
        })
    }

    fn request(&self, cx: i64, cz: i64) -> Result<ChunkRequest> {
        if !self.complete_tile(cx, cz) {
            return Err(RuntimeError::Coordinate);
        }
        Ok(ChunkRequest {
            key: ChunkKey { cx, cz },
            id: grid_id(Grid::Chunk, &self.manifest, cx, cz)
                .map_err(|_| RuntimeError::Coordinate)?,
        })
    }

    /// Nearest-first Chebyshev rings, stable ties by squared distance then
    /// coordinates. Full C1 tiles only; partial world-edge tiles are omitted.
    pub fn window(&self, x: i64, z: i64, radius: u32) -> Result<Vec<ChunkRequest>> {
        Vec3 { x, y: 0, z }
            .validate(&self.manifest)
            .map_err(|_| RuntimeError::Coordinate)?;
        if radius > MAX_RADIUS {
            return Err(RuntimeError::Limit);
        }
        let cx = x.div_euclid(CHUNK_CM);
        let cz = z.div_euclid(CHUNK_CM);
        let r = i64::from(radius);
        let mut keys = Vec::new();
        for dz in -r..=r {
            for dx in -r..=r {
                if self.complete_tile(cx + dx, cz + dz) {
                    keys.push((dx.abs().max(dz.abs()), dx * dx + dz * dz, cx + dx, cz + dz));
                }
            }
        }
        keys.sort_unstable();
        keys.into_iter()
            .map(|(_, _, x, z)| self.request(x, z))
            .collect()
    }

    /// The expected hash comes from a separately verified producer catalog,
    /// not from the untrusted tile response itself.
    pub fn verify_tile(
        &self,
        key: ChunkKey,
        epoch: u32,
        layer: u32,
        expected: Hash,
        bytes: &[u8],
    ) -> Result<()> {
        self.request(key.cx, key.cz)?;
        if bytes.len() != TILE_BYTES {
            return Err(RuntimeError::Input);
        }
        let tile = TerrainTile::decode(bytes, &self.manifest).map_err(|_| RuntimeError::Record)?;
        if tile.chunk != key
            || tile.epoch != epoch
            || u32::from(tile.layer) != layer
            || tile
                .hash(&self.manifest)
                .map_err(|_| RuntimeError::Record)?
                != expected
        {
            return Err(RuntimeError::Mismatch);
        }
        Ok(())
    }

    /// Spatial indexing only, using the existing canonical half-open parcel
    /// footprint. This does not assign lots or infer an unbuilt structure.
    pub fn parcel_chunks(&self, expected: Hash, bytes: &[u8]) -> Result<Vec<ChunkRequest>> {
        if bytes.len() > TILE_BYTES {
            return Err(RuntimeError::Limit);
        }
        let parcel = ParcelPlan::decode(bytes, &self.manifest).map_err(|_| RuntimeError::Record)?;
        if parcel
            .hash(&self.manifest)
            .map_err(|_| RuntimeError::Record)?
            != expected
        {
            return Err(RuntimeError::Mismatch);
        }
        let b = parcel.footprint;
        let x0 = b.min.x.div_euclid(CHUNK_CM);
        let z0 = b.min.z.div_euclid(CHUNK_CM);
        let x1 = (b.max.x - 1).div_euclid(CHUNK_CM);
        let z1 = (b.max.z - 1).div_euclid(CHUNK_CM);
        if i128::from(x1 - x0 + 1) * i128::from(z1 - z0 + 1) > MAX_CHUNKS as i128 {
            return Err(RuntimeError::Limit);
        }
        let mut requests = Vec::new();
        for z in z0..=z1 {
            for x in x0..=x1 {
                requests.push(self.request(x, z)?);
            }
        }
        Ok(requests)
    }
}

/// Runtime-only ABI rows (not a new canonical record type): cx:i64 LE,
/// cz:i64 LE, existing C1 ChunkId:32 bytes.
pub fn request_bytes(requests: &[ChunkRequest]) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(requests.len() * 48);
    for r in requests {
        bytes.extend_from_slice(&r.key.cx.to_le_bytes());
        bytes.extend_from_slice(&r.key.cz.to_le_bytes());
        bytes.extend_from_slice(&r.id);
    }
    bytes
}
