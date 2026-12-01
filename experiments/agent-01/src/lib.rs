//! Experimental A01 canonical contract. Not a released world format.
#![forbid(unsafe_code)]
use sha2::{Digest, Sha256};
use std::fmt::Write as _;

pub const MAX_CM: i64 = 1_000_000_000_000;
pub const REGION_CM: i64 = 400_000;
pub const MANIFEST_LEN: usize = 80;
pub type Hash = [u8; 32];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    Length, Magic, Version, Namespace, Limit, Epoch, Region, Coordinate, Stage, Divisor,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Coord(i64);
impl Coord {
    pub fn new(cm: i64) -> Result<Self, Error> {
        Self::wide(i128::from(cm))
    }
    fn wide(cm: i128) -> Result<Self, Error> {
        if cm < -i128::from(MAX_CM) || cm > i128::from(MAX_CM) {
            return Err(Error::Coordinate);
        }
        Ok(Self(cm as i64))
    }
    pub fn cm(self) -> i64 { self.0 }
    pub fn from_meters(m: i64) -> Result<Self, Error> {
        Self::wide(i128::from(m) * 100)
    }
    pub fn checked_add(self, delta_cm: i64) -> Result<Self, Error> {
        Self::wide(i128::from(self.0) + i128::from(delta_cm))
    }
    pub fn checked_sub(self, other: Self) -> Result<Self, Error> {
        Self::wide(i128::from(self.0) - i128::from(other.0))
    }
    /// Scale by numerator/positive denominator, rounding toward negative infinity.
    pub fn scale_floor(self, numerator: i64, denominator: i64) -> Result<Self, Error> {
        if denominator <= 0 { return Err(Error::Divisor); }
        Self::wide((i128::from(self.0) * i128::from(numerator))
            .div_euclid(i128::from(denominator)))
    }
    pub fn split(self, size_cm: i64) -> Result<(i64, i64), Error> {
        if size_cm <= 0 { return Err(Error::Divisor); }
        Ok((self.0.div_euclid(size_cm), self.0.rem_euclid(size_cm)))
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Manifest {
    namespace: [u8; 16],
    seed: [u8; 32],
    limit_cm: i64,
    final_epoch: u32,
}
impl Manifest {
    pub fn new(namespace: [u8; 16], seed: [u8; 32], limit_cm: i64, final_epoch: u32)
        -> Result<Self, Error> {
        if namespace == [0; 16] { return Err(Error::Namespace); }
        if !(1..=MAX_CM).contains(&limit_cm) { return Err(Error::Limit); }
        if final_epoch == 0 { return Err(Error::Epoch); }
        Ok(Self { namespace, seed, limit_cm, final_epoch })
    }
    pub fn encode(&self) -> [u8; MANIFEST_LEN] {
        let mut b = [0; MANIFEST_LEN];
        b[0..8].copy_from_slice(b"STRATA01");
        b[8..10].copy_from_slice(&1u16.to_le_bytes()); // schema
        b[10..14].copy_from_slice(&1u32.to_le_bytes()); // generator
        b[14..16].copy_from_slice(&1u16.to_le_bytes()); // protocol
        b[16..32].copy_from_slice(&self.namespace);
        b[32..64].copy_from_slice(&self.seed);
        b[64..72].copy_from_slice(&self.limit_cm.to_le_bytes());
        b[72..76].copy_from_slice(&self.final_epoch.to_le_bytes());
        b[76..80].copy_from_slice(&(REGION_CM as u32).to_le_bytes());
        b
    }
    pub fn decode(b: &[u8]) -> Result<Self, Error> {
        if b.len() != MANIFEST_LEN { return Err(Error::Length); }
        if &b[0..8] != b"STRATA01" { return Err(Error::Magic); }
        if u16::from_le_bytes(b[8..10].try_into().unwrap()) != 1
            || u32::from_le_bytes(b[10..14].try_into().unwrap()) != 1
            || u16::from_le_bytes(b[14..16].try_into().unwrap()) != 1 {
            return Err(Error::Version);
        }
        if u32::from_le_bytes(b[76..80].try_into().unwrap()) != REGION_CM as u32 {
            return Err(Error::Region);
        }
        Self::new(b[16..32].try_into().unwrap(), b[32..64].try_into().unwrap(),
            i64::from_le_bytes(b[64..72].try_into().unwrap()),
            u32::from_le_bytes(b[72..76].try_into().unwrap()))
    }
    pub fn world_id(&self) -> Hash { Sha256::digest(self.encode()).into() }
    pub fn key(&self, stage: u32, x: Coord, z: Coord, semantic_slot: u64)
        -> Result<Key, Error> {
        if stage == 0 { return Err(Error::Stage); }
        if x.cm().unsigned_abs() > self.limit_cm as u64
            || z.cm().unsigned_abs() > self.limit_cm as u64 {
            return Err(Error::Coordinate);
        }
        Ok(Key { world: self.world_id(), stage, x, z, semantic_slot })
    }
}

#[derive(Debug, Clone, Copy)]
pub struct Key {
    world: Hash, stage: u32, x: Coord, z: Coord, semantic_slot: u64,
}
impl Key {
    fn hasher(&self, domain: &[u8]) -> Sha256 {
        let mut h = Sha256::new();
        h.update(domain);
        h.update(self.world);
        h.update(self.stage.to_le_bytes());
        h.update(self.x.cm().to_le_bytes());
        h.update(self.z.cm().to_le_bytes());
        h.update(self.semantic_slot.to_le_bytes());
        h
    }
    pub fn sample(&self, counter: u64) -> u64 {
        let mut h = self.hasher(b"STRATA/sample/v1\0");
        h.update(counter.to_le_bytes());
        let hash: Hash = h.finalize().into();
        u64::from_le_bytes(hash[..8].try_into().unwrap())
    }
    pub fn object_id(&self) -> Hash {
        self.hasher(b"STRATA/object/v1\0").finalize().into()
    }
}
pub fn hex(bytes: &[u8]) -> String {
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes { write!(&mut s, "{b:02x}").unwrap(); }
    s
}
pub const CASES: [(i64,i64,u32,u64,u64); 5] = [
    (-400001,-1,1,0,0), (-400000,0,1,0,0), (-1,399999,2,7,3),
    (0,400000,2,7,3), (MAX_CM,-MAX_CM,3,u64::MAX,u64::MAX),
];
pub fn dev_manifest(seed: [u8; 32]) -> Manifest {
    Manifest::new(*b"strata-dev-a01\0\0", seed, MAX_CM, 100).unwrap()
}
pub fn vector_text() -> String {
    let mut out = String::new();
    for seed in [[0;32], std::array::from_fn(|i| i as u8)] {
        let m = dev_manifest(seed);
        writeln!(&mut out,"world={}",hex(&m.world_id())).unwrap();
        for (x,z,stage,slot,counter) in CASES {
            let (xc,zc) = (Coord::new(x).unwrap(),Coord::new(z).unwrap());
            let (rx,_) = xc.split(REGION_CM).unwrap();
            let (rz,_) = zc.split(REGION_CM).unwrap();
            let key = m.key(stage,xc,zc,slot).unwrap();
            writeln!(&mut out,"{x},{z},{stage},{slot},{counter}:{rx},{rz}:{:016x}:{}",
                key.sample(counter), hex(&key.object_id())).unwrap();
        }
    }
    out
}

