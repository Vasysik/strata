//! A00 C1 canonical identity candidate (PR #22); no released world yet.
#![forbid(unsafe_code)]
use sha2::{Digest, Sha256};
use std::fmt::Write as _;

pub const LIMIT: i64 = 1_000_000_000_000;
pub const VERTICAL_LIMIT: i64 = 10_000_000;
pub const REGION_CM: i64 = 400_000;
pub const CHUNK_CM: i64 = 10_000;
pub const MACRO_CM: i64 = 6_400_000;
pub const MANIFEST_LEN: usize = 160;
pub type Hash = [u8; 32];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct WorldId(Hash);
impl WorldId {
    pub fn bytes(self) -> Hash {
        self.0
    }
}
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    Length,
    Magic,
    Version,
    Namespace,
    Generator,
    Parameters,
    Grid,
    Coordinate,
    Stage,
    Epoch,
    Divisor,
    Overflow,
    Edge,
}

fn hasher(domain: &[u8]) -> Sha256 {
    let mut h = Sha256::new();
    h.update(domain);
    h.update([0]);
    h
}
fn digest(domain: &[u8], data: &[u8]) -> Hash {
    let mut h = hasher(domain);
    h.update(data);
    h.finalize().into()
}
/// Raw SHA-256 commitment to an exact published artifact/parameter document.
pub fn commitment(bytes: &[u8]) -> Hash {
    Sha256::digest(bytes).into()
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Coord(i64);
impl Coord {
    pub fn new(cm: i64) -> Result<Self, Error> {
        Self::wide(i128::from(cm))
    }
    fn wide(cm: i128) -> Result<Self, Error> {
        if !(-i128::from(LIMIT)..i128::from(LIMIT)).contains(&cm) {
            return Err(Error::Coordinate);
        }
        Ok(Self(cm as i64))
    }
    pub fn cm(self) -> i64 {
        self.0
    }
    pub fn from_meters(m: i64) -> Result<Self, Error> {
        Self::wide(i128::from(m) * 100)
    }
    pub fn checked_add(self, delta_cm: i64) -> Result<Self, Error> {
        Self::wide(i128::from(self.0) + i128::from(delta_cm))
    }
    pub fn checked_sub(self, other: Self) -> Result<Self, Error> {
        Self::wide(i128::from(self.0) - i128::from(other.0))
    }
    /// Authoritative scaling uses floor, never nearest rounding.
    pub fn scale_floor(self, numerator: i64, denominator: i64) -> Result<Self, Error> {
        if denominator <= 0 {
            return Err(Error::Divisor);
        }
        Self::wide(
            (i128::from(self.0) * i128::from(numerator)).div_euclid(i128::from(denominator)),
        )
    }
    pub fn split(self, grid: Grid) -> (i64, i64) {
        let size = grid.size();
        (self.0.div_euclid(size), self.0.rem_euclid(size))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Vec3 {
    pub x: i64,
    pub y: i64,
    pub z: i64,
}
impl Vec3 {
    pub fn validate(self, manifest: &Manifest) -> Result<(), Error> {
        if !(-manifest.0.l..manifest.0.l).contains(&self.x)
            || !(-manifest.0.l..manifest.0.l).contains(&self.z)
            || !(-manifest.0.v..manifest.0.v).contains(&self.y)
        {
            return Err(Error::Coordinate);
        }
        Ok(())
    }
    pub fn translate(self, delta: Self, manifest: &Manifest) -> Result<Self, Error> {
        self.validate(manifest)?;
        let p = Self {
            x: self.x.checked_add(delta.x).ok_or(Error::Overflow)?,
            y: self.y.checked_add(delta.y).ok_or(Error::Overflow)?,
            z: self.z.checked_add(delta.z).ok_or(Error::Overflow)?,
        };
        p.validate(manifest)?;
        Ok(p)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Grid {
    Region,
    Chunk,
    Macro,
}
impl Grid {
    pub fn size(self) -> i64 {
        match self {
            Self::Region => REGION_CM,
            Self::Chunk => CHUNK_CM,
            Self::Macro => MACRO_CM,
        }
    }
    pub fn id(self, manifest: &Manifest, ix: i64, iz: i64) -> Result<Hash, Error> {
        let s = self.size();
        let l = manifest.0.l;
        let range = (-l).div_euclid(s)..=(l - 1).div_euclid(s);
        if !range.contains(&ix) || !range.contains(&iz) {
            return Err(Error::Coordinate);
        }
        let mut h = hasher(match self {
            Self::Region => b"STRATA/region/C1",
            Self::Chunk => b"STRATA/chunk/C1",
            Self::Macro => b"STRATA/macro/C1",
        });
        h.update(manifest.world_id().bytes());
        h.update(ix.to_le_bytes());
        h.update(iz.to_le_bytes());
        Ok(h.finalize().into())
    }
    pub fn at(self, manifest: &Manifest, x: Coord, z: Coord) -> Result<Hash, Error> {
        Vec3 { x: x.cm(), y: 0, z: z.cm() }.validate(manifest)?;
        self.id(manifest, x.split(self).0, z.split(self).0)
    }
}

/// Adjacent region/macro pair; no edge ID for chunks or diagonal neighbors.
pub fn edge_id(
    manifest: &Manifest,
    grid: Grid,
    a: (i64, i64),
    b: (i64, i64),
) -> Result<Hash, Error> {
    let a_id = grid.id(manifest, a.0, a.1)?;
    let b_id = grid.id(manifest, b.0, b.1)?;
    if a.0.abs_diff(b.0) + a.1.abs_diff(b.1) != 1 {
        return Err(Error::Edge);
    }
    let mut h = hasher(match grid {
        Grid::Region => b"STRATA/edge/C1",
        Grid::Macro => b"STRATA/macro-edge/C1",
        Grid::Chunk => return Err(Error::Grid),
    });
    h.update(manifest.world_id().bytes());
    h.update(a_id.min(b_id));
    h.update(a_id.max(b_id));
    Ok(h.finalize().into())
}

/// Construction input; only Manifest::new/decode creates a validated manifest.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Genesis {
    pub namespace: [u8; 16],
    pub seed: Hash,
    pub generator: Hash,
    pub parameters: Hash,
    pub l: i64,
    pub v: i64,
    pub final_epoch: u32,
    pub revision: u32,
}
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Manifest(Genesis);
impl Manifest {
    pub fn new(g: Genesis) -> Result<Self, Error> {
        if g.namespace == [0; 16] {
            return Err(Error::Namespace);
        }
        if g.generator == [0; 32] || g.revision == 0 {
            return Err(Error::Generator);
        }
        if g.parameters == [0; 32] {
            return Err(Error::Parameters);
        }
        if !(1..=LIMIT).contains(&g.l) || !(1..=VERTICAL_LIMIT).contains(&g.v) {
            return Err(Error::Coordinate);
        }
        if !(1..=1_000_000).contains(&g.final_epoch) {
            return Err(Error::Epoch);
        }
        Ok(Self(g))
    }
    pub fn genesis(&self) -> &Genesis {
        &self.0
    }
    pub fn encode(&self) -> [u8; MANIFEST_LEN] {
        let g = &self.0;
        let mut b = [0; MANIFEST_LEN];
        b[..8].copy_from_slice(b"STRATAC1");
        b[8..16].copy_from_slice(&[1, 0, 0, 0, 1, 0, 0, 0]);
        b[16..32].copy_from_slice(&g.namespace);
        b[32..64].copy_from_slice(&g.seed);
        b[64..96].copy_from_slice(&g.generator);
        b[96..128].copy_from_slice(&g.parameters);
        b[128..136].copy_from_slice(&g.l.to_le_bytes());
        b[136..144].copy_from_slice(&g.v.to_le_bytes());
        b[144..148].copy_from_slice(&(REGION_CM as u32).to_le_bytes());
        b[148..152].copy_from_slice(&(CHUNK_CM as u32).to_le_bytes());
        b[152..156].copy_from_slice(&g.final_epoch.to_le_bytes());
        b[156..160].copy_from_slice(&g.revision.to_le_bytes());
        b
    }
    pub fn decode(b: &[u8]) -> Result<Self, Error> {
        if b.len() != MANIFEST_LEN {
            return Err(Error::Length);
        }
        if &b[..8] != b"STRATAC1" {
            return Err(Error::Magic);
        }
        if b[8..16] != [1, 0, 0, 0, 1, 0, 0, 0] {
            return Err(Error::Version);
        }
        if u32::from_le_bytes(b[144..148].try_into().unwrap()) != REGION_CM as u32
            || u32::from_le_bytes(b[148..152].try_into().unwrap()) != CHUNK_CM as u32
        {
            return Err(Error::Grid);
        }
        Self::new(Genesis {
            namespace: b[16..32].try_into().unwrap(),
            seed: b[32..64].try_into().unwrap(),
            generator: b[64..96].try_into().unwrap(),
            parameters: b[96..128].try_into().unwrap(),
            l: i64::from_le_bytes(b[128..136].try_into().unwrap()),
            v: i64::from_le_bytes(b[136..144].try_into().unwrap()),
            final_epoch: u32::from_le_bytes(b[152..156].try_into().unwrap()),
            revision: u32::from_le_bytes(b[156..160].try_into().unwrap()),
        })
    }
    pub fn world_id(&self) -> WorldId {
        WorldId(digest(b"STRATA/world/C1", &self.encode()))
    }
    pub fn verify_parameters(&self, bytes: &[u8]) -> Result<(), Error> {
        if commitment(bytes) != self.0.parameters {
            return Err(Error::Parameters);
        }
        Ok(())
    }
    pub fn verify_generator(&self, bytes: &[u8]) -> Result<(), Error> {
        if commitment(bytes) != self.0.generator {
            return Err(Error::Generator);
        }
        Ok(())
    }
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
        let mut h = hasher(b"STRATA/sample/C1");
        h.update(self.0);
        h.update(draw_index.to_le_bytes());
        let hash: Hash = h.finalize().into();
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
        if self.birth_epoch > manifest.0.final_epoch {
            return Err(Error::Epoch);
        }
        let mut h = hasher(b"STRATA/object/C1");
        h.update(manifest.world_id().bytes());
        h.update((self.stage as u32).to_le_bytes());
        h.update(self.parent);
        h.update(self.anchor.x.to_le_bytes());
        h.update(self.anchor.y.to_le_bytes());
        h.update(self.anchor.z.to_le_bytes());
        h.update(self.birth_epoch.to_le_bytes());
        h.update(self.slot.to_le_bytes());
        Ok(ObjectId(h.finalize().into()))
    }
}
fn bounded_from(
    mut draw: u64,
    bound: u64,
    mut next: impl FnMut(u64) -> u64,
) -> Result<(u64, u64), Error> {
    if bound == 0 {
        return Err(Error::Divisor);
    }
    let n = u128::from(bound);
    let cutoff = ((1u128 << 64) / n) * n;
    loop {
        let value = next(draw);
        if u128::from(value) < cutoff {
            return Ok((value % bound, draw));
        }
        draw = draw.checked_add(1).ok_or(Error::Overflow)?;
    }
}
pub fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut s, "{b:02x}").unwrap();
    }
    s
}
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
            let region = Grid::Region.at(&m, xc, zc).unwrap();
            let chunk = Grid::Chunk.at(&m, xc, zc).unwrap();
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
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejection_and_overflow() {
        assert_eq!(
            bounded_from(0, 10, |i| if i == 0 { u64::MAX } else { 17 }),
            Ok((7, 1))
        );
        assert_eq!(
            bounded_from(u64::MAX, 10, |_| u64::MAX),
            Err(Error::Overflow)
        );
        assert_eq!(bounded_from(0, 0, |_| panic!()), Err(Error::Divisor));
        assert_eq!(bounded_from(0, 1, |_| u64::MAX), Ok((0, 0)));
    }
}
