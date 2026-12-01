//! A00 C1 canonical identity candidate (PR #22); no released world yet.
#![forbid(unsafe_code)]
use sha2::{Digest, Sha256};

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
pub fn domain_hash(domain: &[u8], data: &[u8]) -> Hash {
    let mut h = hasher(domain);
    h.update(data);
    h.finalize().into()
}
/// Raw SHA-256 commitment to an exact published artifact/parameter document.
pub fn commitment(bytes: &[u8]) -> Hash {
    Sha256::digest(bytes).into()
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
        WorldId(domain_hash(b"STRATA/world/C1", &self.encode()))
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


pub fn hex(bytes: &[u8]) -> String {
    use std::fmt::Write as _;
    let mut s = String::with_capacity(bytes.len() * 2);
    for b in bytes {
        write!(&mut s, "{b:02x}").unwrap();
    }
    s
}
