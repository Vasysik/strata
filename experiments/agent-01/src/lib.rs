//! C1 candidate shared identity contract; not a released world format.
#![forbid(unsafe_code)]
use sha2::{Digest, Sha256};
use std::fmt::Write as _;

pub const LIMIT: i64 = 1 << 40;
pub const VERTICAL_LIMIT: i64 = 1 << 24;
pub const REGION_CM: i64 = 409_600;
pub const CHUNK_CM: i64 = 6_400;
pub const MANIFEST_LEN: usize = 152;
pub const MAX_KEY: usize = 4096;
pub const MAX_PARAMS: usize = 65536;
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
    Divisor,
    Exhausted,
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

/// Horizontal signed centimeters; the upper bound is exclusive.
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
    /// Scale with nearest ties-to-even rounding (including negative ties).
    pub fn scale(self, numerator: i64, denominator: i64) -> Result<Self, Error> {
        if denominator <= 0 {
            return Err(Error::Divisor);
        }
        let n = i128::from(self.0) * i128::from(numerator);
        let d = i128::from(denominator);
        let q = n.div_euclid(d);
        let r = n.rem_euclid(d);
        let round_up = r * 2 > d || (r * 2 == d && q.rem_euclid(2) == 1);
        Self::wide(q + if round_up { 1 } else { 0 })
    }
    pub fn split(self, grid: Grid) -> (i64, i64) {
        let size = grid.size();
        (self.0.div_euclid(size), self.0.rem_euclid(size))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Vertical(i64);
impl Vertical {
    pub fn new(cm: i64) -> Result<Self, Error> {
        if !(-VERTICAL_LIMIT..VERTICAL_LIMIT).contains(&cm) {
            return Err(Error::Coordinate);
        }
        Ok(Self(cm))
    }
    pub fn cm(self) -> i64 {
        self.0
    }
    pub fn checked_add(self, delta_cm: i64) -> Result<Self, Error> {
        Self::new(self.0.checked_add(delta_cm).ok_or(Error::Coordinate)?)
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Grid {
    Region,
    Chunk,
}
impl Grid {
    pub fn size(self) -> i64 {
        match self {
            Self::Region => REGION_CM,
            Self::Chunk => CHUNK_CM,
        }
    }
    pub fn id(self, world: WorldId, ix: i64, iz: i64) -> Result<Hash, Error> {
        let s = self.size();
        let range = (-LIMIT).div_euclid(s)..=(LIMIT - 1).div_euclid(s);
        if !range.contains(&ix) || !range.contains(&iz) {
            return Err(Error::Coordinate);
        }
        let mut h = hasher(match self {
            Self::Region => b"STRATA/region/C1",
            Self::Chunk => b"STRATA/chunk/C1",
        });
        h.update(world.bytes());
        h.update(ix.to_le_bytes());
        h.update(iz.to_le_bytes());
        Ok(h.finalize().into())
    }
    pub fn at(self, world: WorldId, x: Coord, z: Coord) -> Hash {
        self.id(world, x.split(self).0, z.split(self).0).expect("validated coordinates")
    }
}

/// Adjacent region pair, cardinal neighbors only, order-independent.
pub fn edge_id(world: WorldId, a: (i64, i64), b: (i64, i64)) -> Result<Hash, Error> {
    let a_id = Grid::Region.id(world, a.0, a.1)?;
    let b_id = Grid::Region.id(world, b.0, b.1)?;
    if a.0.abs_diff(b.0) + a.1.abs_diff(b.1) != 1 {
        return Err(Error::Edge);
    }
    let mut h = hasher(b"STRATA/edge/C1");
    h.update(a_id.min(b_id));
    h.update(a_id.max(b_id));
    Ok(h.finalize().into())
}

/// Commitment to exact canonical parameter bytes. Typed parameter schema pending A00 review.
pub fn parameter_digest(bytes: &[u8]) -> Result<Hash, Error> {
    if bytes.is_empty() || bytes.len() > MAX_PARAMS {
        return Err(Error::Parameters);
    }
    Ok(digest(b"STRATA/params/C1", bytes))
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Manifest {
    namespace: [u8; 16],
    seed: Hash,
    generator: Hash,
    final_epoch: i32,
    parameters: Hash,
}
impl Manifest {
    pub fn new(namespace: [u8; 16], seed: Hash, generator: Hash, final_epoch: i32,
        parameters: Hash) -> Result<Self, Error> {
        if namespace == [0; 16] {
            return Err(Error::Namespace);
        }
        if generator == [0; 32] {
            return Err(Error::Generator);
        }
        if parameters == [0; 32] {
            return Err(Error::Parameters);
        }
        Ok(Self { namespace, seed, generator, final_epoch, parameters })
    }
    pub fn encode(&self) -> [u8; MANIFEST_LEN] {
        let mut b = [0; MANIFEST_LEN];
        b[0..4].copy_from_slice(b"STGM");
        b[6..8].copy_from_slice(&2u16.to_le_bytes());
        b[12..44].copy_from_slice(&self.seed);
        b[44..76].copy_from_slice(&self.generator);
        b[76..84].copy_from_slice(&(-LIMIT).to_le_bytes());
        b[84..92].copy_from_slice(&LIMIT.to_le_bytes());
        b[92..96].copy_from_slice(&(REGION_CM as u32).to_le_bytes());
        b[96..100].copy_from_slice(&(CHUNK_CM as u32).to_le_bytes());
        b[100..104].copy_from_slice(&self.final_epoch.to_le_bytes());
        b[104..136].copy_from_slice(&self.parameters);
        b[136..152].copy_from_slice(&self.namespace);
        b
    }
    pub fn decode(b: &[u8]) -> Result<Self, Error> {
        if b.len() != MANIFEST_LEN {
            return Err(Error::Length);
        }
        if &b[..4] != b"STGM" {
            return Err(Error::Magic);
        }
        if b[4..12] != [0, 0, 2, 0, 0, 0, 0, 0] {
            return Err(Error::Version);
        }
        if i64::from_le_bytes(b[76..84].try_into().unwrap()) != -LIMIT
            || i64::from_le_bytes(b[84..92].try_into().unwrap()) != LIMIT
            || u32::from_le_bytes(b[92..96].try_into().unwrap()) != REGION_CM as u32
            || u32::from_le_bytes(b[96..100].try_into().unwrap()) != CHUNK_CM as u32
        {
            return Err(Error::Grid);
        }
        Self::new(
            b[136..152].try_into().unwrap(),
            b[12..44].try_into().unwrap(),
            b[44..76].try_into().unwrap(),
            i32::from_le_bytes(b[100..104].try_into().unwrap()),
            b[104..136].try_into().unwrap(),
        )
    }
    pub fn world_id(&self) -> WorldId {
        WorldId(digest(b"STRATA/world/C1", &self.encode()))
    }
    pub fn verify_parameters(&self, bytes: &[u8]) -> Result<(), Error> {
        if parameter_digest(bytes)? != self.parameters {
            return Err(Error::Parameters);
        }
        Ok(())
    }
    pub fn verify_generator(&self, expected: Hash) -> Result<(), Error> {
        if expected != self.generator {
            return Err(Error::Generator);
        }
        Ok(())
    }
}

/// Provisional registry; no stage zero or unknown stage accepted.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u16)]
pub enum Stage {
    Nature = 1,
    History = 2,
    Architecture = 3,
    Decay = 4,
    Gameplay = 5,
}
impl TryFrom<u16> for Stage {
    type Error = Error;
    fn try_from(s: u16) -> Result<Self, Error> {
        match s {
            1 => Ok(Self::Nature),
            2 => Ok(Self::History),
            3 => Ok(Self::Architecture),
            4 => Ok(Self::Decay),
            5 => Ok(Self::Gameplay),
            _ => Err(Error::Stage),
        }
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Key<'a> {
    world: WorldId,
    stage: Stage,
    parent: Hash,
    semantic: &'a [u8],
}
impl<'a> Key<'a> {
    pub fn new(world: WorldId, stage: Stage, parent: Hash, semantic: &'a [u8]) -> Result<Self, Error> {
        if semantic.is_empty() || semantic.len() > MAX_KEY {
            return Err(Error::Length);
        }
        Ok(Self { world, stage, parent, semantic })
    }
    fn hasher(&self, domain: &[u8]) -> Sha256 {
        let mut h = hasher(domain);
        h.update(self.world.bytes());
        h.update((self.stage as u16).to_le_bytes());
        h.update(self.parent);
        h.update((self.semantic.len() as u32).to_le_bytes());
        h.update(self.semantic);
        h
    }
    pub fn object_id(&self) -> Hash {
        self.hasher(b"STRATA/object/C1").finalize().into()
    }
    fn sample_attempt(&self, draw: u64, attempt: u32) -> u64 {
        let mut h = self.hasher(b"STRATA/sample/C1");
        h.update(draw.to_le_bytes());
        h.update(attempt.to_le_bytes());
        let hash: Hash = h.finalize().into();
        u64::from_le_bytes(hash[..8].try_into().unwrap())
    }
    pub fn sample(&self, draw: u64) -> u64 {
        self.sample_attempt(draw, 0)
    }
    /// Unbiased over [0,bound); separate retry counter preserves independent draws.
    pub fn bounded(&self, draw: u64, bound: u64) -> Result<u64, Error> {
        bounded_from(bound, |attempt| self.sample_attempt(draw, attempt))
    }
}
fn bounded_from(bound: u64, mut next: impl FnMut(u32) -> u64) -> Result<u64, Error> {
    if bound == 0 {
        return Err(Error::Divisor);
    }
    let threshold = bound.wrapping_neg() % bound;
    for attempt in 0..1024 {
        let value = next(attempt);
        if value >= threshold {
            return Ok(value % bound);
        }
    }
    Err(Error::Exhausted)
}

pub fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut s, "{b:02x}").unwrap();
    }
    s
}
pub const CASES: [(i64, i64, u16, u64, u64); 5] = [
    (-REGION_CM - 1, -1, 1, 0, 0),
    (-REGION_CM, 0, 1, 0, 0),
    (-1, CHUNK_CM - 1, 2, 7, 3),
    (0, CHUNK_CM, 3, 7, 3),
    (LIMIT - 1, -LIMIT, 4, u64::MAX, u64::MAX),
];
pub fn dev_manifest(seed: Hash) -> Manifest {
    Manifest::new(
        *b"strata-dev-a01\0\0",
        seed,
        std::array::from_fn(|i| (i + 32) as u8),
        2100,
        parameter_digest(&[1, 0, 0, 0]).unwrap(),
    ).unwrap()
}
pub fn vector_text() -> String {
    let mut out = String::new();
    for seed in [std::array::from_fn(|i| i as u8), [0; 32]] {
        let m = dev_manifest(seed);
        let world = m.world_id();
        writeln!(&mut out, "world={}", hex(&world.bytes())).unwrap();
        writeln!(&mut out, "manifest={}", hex(&m.encode())).unwrap();
        for (x, z, s, slot, draw) in CASES {
            let (xc, zc) = (Coord::new(x).unwrap(), Coord::new(z).unwrap());
            let region = Grid::Region.at(world, xc, zc);
            let chunk = Grid::Chunk.at(world, xc, zc);
            let mut semantic = [0; 24];
            semantic[..8].copy_from_slice(&x.to_le_bytes());
            semantic[8..16].copy_from_slice(&z.to_le_bytes());
            semantic[16..].copy_from_slice(&slot.to_le_bytes());
            let key = Key::new(world, Stage::try_from(s).unwrap(), region, &semantic).unwrap();
            writeln!(&mut out, "{x},{z},{s},{slot},{draw}:{}:{}:{}:{:016x}",
                hex(&region), hex(&chunk), hex(&key.object_id()), key.sample(draw)).unwrap();
        }
    }
    out
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn rejection_and_exhaustion() {
        assert_eq!(bounded_from(10, |attempt| if attempt == 0 { 0 } else { 17 }), Ok(7));
        assert_eq!(bounded_from(10, |_| 0), Err(Error::Exhausted));
        assert_eq!(bounded_from(0, |_| panic!("invalid bound must not sample")), Err(Error::Divisor));
        assert_eq!(bounded_from(1, |_| u64::MAX), Ok(0));
    }
}
