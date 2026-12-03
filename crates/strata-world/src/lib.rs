//! Canonical C1 grid and semantic IDs; no terrain or rendering engine.
#![forbid(unsafe_code)]
use strata_core::{domain_hash, Error, Hash, Manifest};
use strata_math::{bounded_from, Coord, Vec3};
pub use strata_math::{Aabb, Grid};

/// Typed indices in the horizontal C1 grid.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct RegionKey {
    pub rx: i64,
    pub rz: i64,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ChunkKey {
    pub cx: i64,
    pub cz: i64,
}

pub fn grid_id(grid: Grid, manifest: &Manifest, ix: i64, iz: i64) -> Result<Hash, Error> {
    let size = grid.size();
    let l = manifest.genesis().l;
    let range = (-l).div_euclid(size)..=(l - 1).div_euclid(size);
    if !range.contains(&ix) || !range.contains(&iz) {
        return Err(Error::Coordinate);
    }
    let mut bytes = [0; 48];
    bytes[..32].copy_from_slice(&manifest.world_id().bytes());
    bytes[32..40].copy_from_slice(&ix.to_le_bytes());
    bytes[40..48].copy_from_slice(&iz.to_le_bytes());
    Ok(domain_hash(
        match grid {
            Grid::Region => b"STRATA/region/C1",
            Grid::Chunk => b"STRATA/chunk/C1",
            Grid::Macro => b"STRATA/macro/C1",
        },
        &bytes,
    ))
}

pub fn grid_at(grid: Grid, manifest: &Manifest, x: Coord, z: Coord) -> Result<Hash, Error> {
    Vec3 {
        x: x.cm(),
        y: 0,
        z: z.cm(),
    }
    .validate(manifest)?;
    grid_id(grid, manifest, x.split(grid).0, z.split(grid).0)
}

/// Adjacent region/macro pair; no edge ID for chunks or diagonal neighbors.
pub fn edge_id(
    manifest: &Manifest,
    grid: Grid,
    a: (i64, i64),
    b: (i64, i64),
) -> Result<Hash, Error> {
    let a_id = grid_id(grid, manifest, a.0, a.1)?;
    let b_id = grid_id(grid, manifest, b.0, b.1)?;
    if a.0.abs_diff(b.0) + a.1.abs_diff(b.1) != 1 {
        return Err(Error::Edge);
    }
    let domain: &[u8] = match grid {
        Grid::Region => b"STRATA/edge/C1",
        Grid::Macro => b"STRATA/macro-edge/C1",
        Grid::Chunk => return Err(Error::Grid),
    };
    let mut bytes = [0; 96];
    bytes[..32].copy_from_slice(&manifest.world_id().bytes());
    bytes[32..64].copy_from_slice(&a_id.min(b_id));
    bytes[64..].copy_from_slice(&a_id.max(b_id));
    Ok(domain_hash(domain, &bytes))
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u32)]
pub enum Stage {
    Geology = 1,
    Hydrology = 2,
    Settlement = 3,
    TrunkRoute = 4,
    LocalRoute = 5,
    Parcel = 6,
    HistoryEvent = 7,
    Building = 8,
    Component = 9,
    Room = 10,
    Portal = 11,
    Collider = 12,
    SemanticDamage = 13,
}
impl TryFrom<u32> for Stage {
    type Error = Error;
    fn try_from(s: u32) -> Result<Self, Error> {
        match s {
            1 => Ok(Self::Geology),
            2 => Ok(Self::Hydrology),
            3 => Ok(Self::Settlement),
            4 => Ok(Self::TrunkRoute),
            5 => Ok(Self::LocalRoute),
            6 => Ok(Self::Parcel),
            7 => Ok(Self::HistoryEvent),
            8 => Ok(Self::Building),
            9 => Ok(Self::Component),
            10 => Ok(Self::Room),
            11 => Ok(Self::Portal),
            12 => Ok(Self::Collider),
            13 => Ok(Self::SemanticDamage),
            _ => Err(Error::Stage),
        }
    }
}

/// Immutable birth identity. Owning generator validates parent lineage and unique slots.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ObjectKey {
    pub stage: Stage,
    pub parent: Hash,
    pub anchor: Vec3,
    pub birth_epoch: u32,
    pub slot: u64,
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ObjectId(Hash);
impl ObjectId {
    pub fn bytes(self) -> Hash {
        self.0
    }
    pub fn sample(self, draw_index: u64) -> u64 {
        let mut bytes = [0; 40];
        bytes[..32].copy_from_slice(&self.0);
        bytes[32..].copy_from_slice(&draw_index.to_le_bytes());
        let hash = domain_hash(b"STRATA/sample/C1", &bytes);
        u64::from_le_bytes(hash[..8].try_into().unwrap())
    }
    /// Returns (value, accepted draw index); caller must advance the index
    /// before its next draw, or use distinct object slots for substreams.
    pub fn bounded(self, draw_index: u64, bound: u64) -> Result<(u64, u64), Error> {
        bounded_from(draw_index, bound, |i| self.sample(i))
    }
}
impl ObjectKey {
    pub fn id(self, manifest: &Manifest) -> Result<ObjectId, Error> {
        self.anchor.validate(manifest)?;
        if self.birth_epoch > manifest.genesis().final_epoch {
            return Err(Error::Epoch);
        }
        let mut bytes = [0; 104];
        bytes[..32].copy_from_slice(&manifest.world_id().bytes());
        bytes[32..36].copy_from_slice(&(self.stage as u32).to_le_bytes());
        bytes[36..68].copy_from_slice(&self.parent);
        bytes[68..76].copy_from_slice(&self.anchor.x.to_le_bytes());
        bytes[76..84].copy_from_slice(&self.anchor.y.to_le_bytes());
        bytes[84..92].copy_from_slice(&self.anchor.z.to_le_bytes());
        bytes[92..96].copy_from_slice(&self.birth_epoch.to_le_bytes());
        bytes[96..104].copy_from_slice(&self.slot.to_le_bytes());
        Ok(ObjectId(domain_hash(b"STRATA/object/C1", &bytes)))
    }
}

/// Development fixtures only; not a production genesis.
pub mod fixture;

/// Shared canonical S1 record types and codecs.
pub mod records;

/// Non-authoritative chunk streaming and canonical record admission.
pub mod runtime;

/// Separate development golden vectors (never a release genesis).
pub mod fixture_development;
