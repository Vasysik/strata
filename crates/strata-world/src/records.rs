//! Shared C1 S1 record codecs. Producer algorithms and network authentication are separate.
use crate::{ChunkKey, RegionKey, Stage};
use std::collections::{BTreeMap, BTreeSet};
use strata_core::{domain_hash, Hash, Manifest, CHUNK_CM};
use strata_math::{Aabb, Vec3};

pub const MAX_RECORD_BYTES: usize = 64 * 1024 * 1024;
pub type SessionId = [u8; 16];
pub type Xz = (i64, i64);
pub type Velocity = (i32, i32, i32);

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum RecordError {
    BadLength,
    UnsupportedVersion,
    NonCanonical,
    UnknownKind,
    InvalidId,
    OutOfBounds,
    Overflow,
    WorldMismatch,
    MissingDependency,
    UnsupportedShape,
    ResourceLimit,
}
type Result<T> = std::result::Result<T, RecordError>;

struct Reader<'a> {
    rest: &'a [u8],
}
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N]> {
        let bytes = self.rest.get(..N).ok_or(RecordError::BadLength)?;
        self.rest = &self.rest[N..];
        bytes.try_into().map_err(|_| RecordError::BadLength)
    }
}
trait Wire: Sized {
    const MIN: usize;
    fn put(&self, out: &mut Vec<u8>) -> Result<()>;
    fn get(r: &mut Reader<'_>) -> Result<Self>;
}
macro_rules! integer {
    ($($t:ty),+) => {
        $(impl Wire for $t {
            const MIN: usize = std::mem::size_of::<Self>();
            fn put(&self, out: &mut Vec<u8>) -> Result<()> {
                out.extend_from_slice(&self.to_le_bytes());
                Ok(())
            }
            fn get(r: &mut Reader<'_>) -> Result<Self> {
                Ok(Self::from_le_bytes(r.take()?))
            }
        })+
    };
}
integer!(u8, u16, u32, u64, i16, i32, i64);

impl<const N: usize> Wire for [u8; N] {
    const MIN: usize = N;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        out.extend_from_slice(self);
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        r.take()
    }
}
impl Wire for bool {
    const MIN: usize = 1;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        u8::from(*self).put(out)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        match u8::get(r)? {
            0 => Ok(false),
            1 => Ok(true),
            _ => Err(RecordError::NonCanonical),
        }
    }
}
impl<T: Wire> Wire for Option<T> {
    const MIN: usize = 1;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        match self {
            None => 0u8.put(out),
            Some(v) => {
                1u8.put(out)?;
                v.put(out)
            }
        }
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        match u8::get(r)? {
            0 => Ok(None),
            1 => Ok(Some(T::get(r)?)),
            _ => Err(RecordError::NonCanonical),
        }
    }
}
fn put_vec<T: Wire>(values: &[T], max: usize, out: &mut Vec<u8>) -> Result<()> {
    require(values.len() <= max, RecordError::ResourceLimit)?;
    (values.len() as u32).put(out)?;
    for v in values {
        v.put(out)?;
        require(out.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
    }
    Ok(())
}
fn get_vec<T: Wire>(r: &mut Reader<'_>, max: usize) -> Result<Vec<T>> {
    let n = u32::get(r)? as usize;
    require(n <= max, RecordError::ResourceLimit)?;
    require(n <= r.rest.len() / T::MIN, RecordError::BadLength)?;
    let mut values = Vec::new();
    values
        .try_reserve_exact(n)
        .map_err(|_| RecordError::ResourceLimit)?;
    for _ in 0..n {
        values.push(T::get(r)?);
    }
    Ok(values)
}

impl Wire for Xz {
    const MIN: usize = 16;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.0.put(out)?;
        self.1.put(out)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok((i64::get(r)?, i64::get(r)?))
    }
}
impl Wire for Velocity {
    const MIN: usize = 12;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.0.put(out)?;
        self.1.put(out)?;
        self.2.put(out)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok((i32::get(r)?, i32::get(r)?, i32::get(r)?))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
#[repr(u16)]
pub enum MaterialId {
    Concrete = 1,
    PanelJoint = 2,
    Asphalt = 3,
    Steel = 4,
    Glass = 5,
    Paint = 6,
}
impl TryFrom<u16> for MaterialId {
    type Error = RecordError;
    fn try_from(value: u16) -> Result<Self> {
        match value {
            1 => Ok(Self::Concrete),
            2 => Ok(Self::PanelJoint),
            3 => Ok(Self::Asphalt),
            4 => Ok(Self::Steel),
            5 => Ok(Self::Glass),
            6 => Ok(Self::Paint),
            _ => Err(RecordError::UnknownKind),
        }
    }
}
impl Wire for MaterialId {
    const MIN: usize = 2;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        (*self as u16).put(out)
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Self::try_from(u16::get(r)?)
    }
}

fn require(condition: bool, error: RecordError) -> Result<()> {
    if condition {
        Ok(())
    } else {
        Err(error)
    }
}
fn id(value: &Hash) -> Result<()> {
    require(*value != [0; 32], RecordError::InvalidId)
}
fn global(v: Vec3, m: &Manifest) -> Result<()> {
    v.validate(m).map_err(|_| RecordError::OutOfBounds)
}
fn bounds(b: Aabb) -> Result<()> {
    b.validate().map_err(|_| RecordError::OutOfBounds)
}
fn translated(origin: Vec3, p: Vec3, m: &Manifest) -> Result<Vec3> {
    let v = Vec3 {
        x: origin.x.checked_add(p.x).ok_or(RecordError::Overflow)?,
        y: origin.y.checked_add(p.y).ok_or(RecordError::Overflow)?,
        z: origin.z.checked_add(p.z).ok_or(RecordError::Overflow)?,
    };
    global(v, m)?;
    Ok(v)
}
fn local_bounds(b: Aabb, origin: Vec3, m: &Manifest) -> Result<()> {
    bounds(b)?;
    translated(origin, b.min, m)?;
    translated(origin, b.max, m)?;
    Ok(())
}
fn inside(b: Aabb, p: Vec3) -> bool {
    (b.min.x..b.max.x).contains(&p.x)
        && (b.min.y..b.max.y).contains(&p.y)
        && (b.min.z..b.max.z).contains(&p.z)
}
fn contains_bounds(outer: Aabb, inner: Aabb) -> bool {
    inside(outer, inner.min)
        && inner.max.x <= outer.max.x
        && inner.max.y <= outer.max.y
        && inner.max.z <= outer.max.z
}
fn epoch(value: u32, m: &Manifest) -> Result<()> {
    require(value <= m.genesis().final_epoch, RecordError::OutOfBounds)
}
fn region(r: RegionKey, m: &Manifest) -> Result<()> {
    crate::grid_id(crate::Grid::Region, m, r.rx, r.rz)
        .map(|_| ())
        .map_err(|_| RecordError::OutOfBounds)
}
fn chunk_origin(key: ChunkKey, m: &Manifest) -> Result<Vec3> {
    crate::grid_id(crate::Grid::Chunk, m, key.cx, key.cz).map_err(|_| RecordError::OutOfBounds)?;
    Ok(Vec3 {
        x: key.cx.checked_mul(CHUNK_CM).ok_or(RecordError::Overflow)?,
        y: 0,
        z: key.cz.checked_mul(CHUNK_CM).ok_or(RecordError::Overflow)?,
    })
}
fn sorted<T: Ord>(values: impl IntoIterator<Item = T>) -> Result<()> {
    let mut prev = None;
    for value in values {
        if prev.as_ref().is_some_and(|p| p >= &value) {
            return Err(RecordError::NonCanonical);
        }
        prev = Some(value);
    }
    Ok(())
}

trait Checked {
    fn check(&self, manifest: &Manifest) -> Result<()>;
}
fn encode<T: Wire + Checked>(value: &T, manifest: &Manifest) -> Result<Vec<u8>> {
    value.check(manifest)?;
    let mut out = Vec::new();
    1u16.put(&mut out)?;
    manifest.world_id().bytes().put(&mut out)?;
    value.put(&mut out)?;
    require(out.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
    Ok(out)
}
fn decode<T: Wire + Checked>(bytes: &[u8], manifest: &Manifest) -> Result<T> {
    require(bytes.len() <= MAX_RECORD_BYTES, RecordError::ResourceLimit)?;
    let mut r = Reader { rest: bytes };
    require(u16::get(&mut r)? == 1, RecordError::UnsupportedVersion)?;
    require(
        Hash::get(&mut r)? == manifest.world_id().bytes(),
        RecordError::WorldMismatch,
    )?;
    let value = T::get(&mut r)?;
    require(r.rest.is_empty(), RecordError::BadLength)?;
    value.check(manifest)?;
    Ok(value)
}
fn record_hash(tag: u16, bytes: &[u8]) -> Hash {
    let mut tagged = Vec::with_capacity(2 + bytes.len());
    tagged.extend_from_slice(&tag.to_le_bytes());
    tagged.extend_from_slice(bytes);
    domain_hash(b"STRATA/record/C1", &tagged)
}

/// Cosmetic sampling is separate from canonical Stage and ObjectKey.
pub fn visual_seed(manifest: &Manifest, object: Hash, version: u32, slot: u64) -> u64 {
    let mut body = [0; 76];
    body[..32].copy_from_slice(&manifest.world_id().bytes());
    body[32..64].copy_from_slice(&object);
    body[64..68].copy_from_slice(&version.to_le_bytes());
    body[68..].copy_from_slice(&slot.to_le_bytes());
    let digest = domain_hash(b"STRATA/visual/C1", &body);
    u64::from_le_bytes(digest[..8].try_into().expect("fixed digest"))
}

impl Wire for Vec3 {
    const MIN: usize = <i64 as Wire>::MIN + <i64 as Wire>::MIN + <i64 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.x.put(out)?;
        self.y.put(out)?;
        self.z.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            x: <i64 as Wire>::get(r)?,
            y: <i64 as Wire>::get(r)?,
            z: <i64 as Wire>::get(r)?,
        })
    }
}

impl Wire for Aabb {
    const MIN: usize = <Vec3 as Wire>::MIN + <Vec3 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.min.put(out)?;
        self.max.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            min: <Vec3 as Wire>::get(r)?,
            max: <Vec3 as Wire>::get(r)?,
        })
    }
}

impl Wire for RegionKey {
    const MIN: usize = <i64 as Wire>::MIN + <i64 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.rx.put(out)?;
        self.rz.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            rx: <i64 as Wire>::get(r)?,
            rz: <i64 as Wire>::get(r)?,
        })
    }
}

impl Wire for ChunkKey {
    const MIN: usize = <i64 as Wire>::MIN + <i64 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.cx.put(out)?;
        self.cz.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            cx: <i64 as Wire>::get(r)?,
            cz: <i64 as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TerrainRequest {
    pub x: i64,
    pub z: i64,
    pub epoch: u32,
    pub layer: u8,
}

impl Wire for TerrainRequest {
    const MIN: usize =
        <i64 as Wire>::MIN + <i64 as Wire>::MIN + <u32 as Wire>::MIN + <u8 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.x.put(out)?;
        self.z.put(out)?;
        self.epoch.put(out)?;
        self.layer.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            x: <i64 as Wire>::get(r)?,
            z: <i64 as Wire>::get(r)?,
            epoch: <u32 as Wire>::get(r)?,
            layer: <u8 as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TerrainSample {
    pub natural_y: i64,
    pub surface_y: i64,
    pub water_y: Option<i64>,
    pub slope_permille: u32,
    pub biome: u16,
    pub soil: u16,
    pub resource: u16,
    pub moisture: u16,
    pub flood_risk: u16,
    pub suitability: u16,
    pub drainage_to: Option<Xz>,
    pub discharge: u64,
    pub quality: u8,
}

impl Wire for TerrainSample {
    const MIN: usize = <i64 as Wire>::MIN
        + <i64 as Wire>::MIN
        + <Option<i64> as Wire>::MIN
        + <u32 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <Option<Xz> as Wire>::MIN
        + <u64 as Wire>::MIN
        + <u8 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.natural_y.put(out)?;
        self.surface_y.put(out)?;
        self.water_y.put(out)?;
        self.slope_permille.put(out)?;
        self.biome.put(out)?;
        self.soil.put(out)?;
        self.resource.put(out)?;
        self.moisture.put(out)?;
        self.flood_risk.put(out)?;
        self.suitability.put(out)?;
        self.drainage_to.put(out)?;
        self.discharge.put(out)?;
        self.quality.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            natural_y: <i64 as Wire>::get(r)?,
            surface_y: <i64 as Wire>::get(r)?,
            water_y: <Option<i64> as Wire>::get(r)?,
            slope_permille: <u32 as Wire>::get(r)?,
            biome: <u16 as Wire>::get(r)?,
            soil: <u16 as Wire>::get(r)?,
            resource: <u16 as Wire>::get(r)?,
            moisture: <u16 as Wire>::get(r)?,
            flood_risk: <u16 as Wire>::get(r)?,
            suitability: <u16 as Wire>::get(r)?,
            drainage_to: <Option<Xz> as Wire>::get(r)?,
            discharge: <u64 as Wire>::get(r)?,
            quality: <u8 as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TerrainQuery {
    pub request: TerrainRequest,
    pub sample: TerrainSample,
}

impl Wire for TerrainQuery {
    const MIN: usize = <TerrainRequest as Wire>::MIN + <TerrainSample as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.request.put(out)?;
        self.sample.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            request: <TerrainRequest as Wire>::get(r)?,
            sample: <TerrainSample as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HistoryEvent {
    pub id: Hash,
    pub epoch: u32,
    pub stage: u32,
    pub kind: u16,
    pub subject: Hash,
    pub anchor: Vec3,
    pub predecessors: Vec<Hash>,
    pub cause: u16,
    pub parcel: Option<Hash>,
    pub maintenance: u16,
    pub abandoned: bool,
}

impl Wire for HistoryEvent {
    const MIN: usize = <Hash as Wire>::MIN
        + <u32 as Wire>::MIN
        + <u32 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + 4
        + <u16 as Wire>::MIN
        + <Option<Hash> as Wire>::MIN
        + <u16 as Wire>::MIN
        + <bool as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.epoch.put(out)?;
        self.stage.put(out)?;
        self.kind.put(out)?;
        self.subject.put(out)?;
        self.anchor.put(out)?;
        put_vec(&self.predecessors, 64, out)?;
        self.cause.put(out)?;
        self.parcel.put(out)?;
        self.maintenance.put(out)?;
        self.abandoned.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            epoch: <u32 as Wire>::get(r)?,
            stage: <u32 as Wire>::get(r)?,
            kind: <u16 as Wire>::get(r)?,
            subject: <Hash as Wire>::get(r)?,
            anchor: <Vec3 as Wire>::get(r)?,
            predecessors: get_vec(r, 64)?,
            cause: <u16 as Wire>::get(r)?,
            parcel: <Option<Hash> as Wire>::get(r)?,
            maintenance: <u16 as Wire>::get(r)?,
            abandoned: <bool as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HistoryGraph {
    pub region: RegionKey,
    pub final_epoch: u32,
    pub events: Vec<HistoryEvent>,
}

impl Wire for HistoryGraph {
    const MIN: usize = <RegionKey as Wire>::MIN + <u32 as Wire>::MIN + 4;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.region.put(out)?;
        self.final_epoch.put(out)?;
        put_vec(&self.events, 65_536, out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            region: <RegionKey as Wire>::get(r)?,
            final_epoch: <u32 as Wire>::get(r)?,
            events: get_vec(r, 65_536)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ParcelPlan {
    pub id: Hash,
    pub region: RegionKey,
    pub birth_epoch: u32,
    pub history: Hash,
    pub footprint: Aabb,
    pub entrance: Vec3,
    pub road: Hash,
    pub typology: u16,
    pub grade_delta_cm: i32,
    pub maintenance: u16,
    pub abandoned: bool,
}

impl Wire for ParcelPlan {
    const MIN: usize = <Hash as Wire>::MIN
        + <RegionKey as Wire>::MIN
        + <u32 as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Aabb as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + <Hash as Wire>::MIN
        + <u16 as Wire>::MIN
        + <i32 as Wire>::MIN
        + <u16 as Wire>::MIN
        + <bool as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.region.put(out)?;
        self.birth_epoch.put(out)?;
        self.history.put(out)?;
        self.footprint.put(out)?;
        self.entrance.put(out)?;
        self.road.put(out)?;
        self.typology.put(out)?;
        self.grade_delta_cm.put(out)?;
        self.maintenance.put(out)?;
        self.abandoned.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            region: <RegionKey as Wire>::get(r)?,
            birth_epoch: <u32 as Wire>::get(r)?,
            history: <Hash as Wire>::get(r)?,
            footprint: <Aabb as Wire>::get(r)?,
            entrance: <Vec3 as Wire>::get(r)?,
            road: <Hash as Wire>::get(r)?,
            typology: <u16 as Wire>::get(r)?,
            grade_delta_cm: <i32 as Wire>::get(r)?,
            maintenance: <u16 as Wire>::get(r)?,
            abandoned: <bool as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct GradeOverlay {
    pub parcel: Hash,
    pub min_x: i64,
    pub min_z: i64,
    pub max_x: i64,
    pub max_z: i64,
    pub epoch: u32,
    pub delta_cm: i32,
}

impl Wire for GradeOverlay {
    const MIN: usize = <Hash as Wire>::MIN
        + <i64 as Wire>::MIN
        + <i64 as Wire>::MIN
        + <i64 as Wire>::MIN
        + <i64 as Wire>::MIN
        + <u32 as Wire>::MIN
        + <i32 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.parcel.put(out)?;
        self.min_x.put(out)?;
        self.min_z.put(out)?;
        self.max_x.put(out)?;
        self.max_z.put(out)?;
        self.epoch.put(out)?;
        self.delta_cm.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            parcel: <Hash as Wire>::get(r)?,
            min_x: <i64 as Wire>::get(r)?,
            min_z: <i64 as Wire>::get(r)?,
            max_x: <i64 as Wire>::get(r)?,
            max_z: <i64 as Wire>::get(r)?,
            epoch: <u32 as Wire>::get(r)?,
            delta_cm: <i32 as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Component {
    pub id: Hash,
    pub role: u16,
    pub material: MaterialId,
    pub bounds: Aabb,
}

impl Wire for Component {
    const MIN: usize =
        <Hash as Wire>::MIN + <u16 as Wire>::MIN + <MaterialId as Wire>::MIN + <Aabb as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.role.put(out)?;
        self.material.put(out)?;
        self.bounds.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            role: <u16 as Wire>::get(r)?,
            material: <MaterialId as Wire>::get(r)?,
            bounds: <Aabb as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Room {
    pub id: Hash,
    pub bounds: Aabb,
}

impl Wire for Room {
    const MIN: usize = <Hash as Wire>::MIN + <Aabb as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.bounds.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            bounds: <Aabb as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Portal {
    pub id: Hash,
    pub from: Hash,
    pub to: Hash,
    pub opening: Aabb,
    pub kind: u8,
    pub blocked: bool,
    pub waypoints: Vec<Vec3>,
}

impl Wire for Portal {
    const MIN: usize = <Hash as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Aabb as Wire>::MIN
        + <u8 as Wire>::MIN
        + <bool as Wire>::MIN
        + 4;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.from.put(out)?;
        self.to.put(out)?;
        self.opening.put(out)?;
        self.kind.put(out)?;
        self.blocked.put(out)?;
        put_vec(&self.waypoints, 128, out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            from: <Hash as Wire>::get(r)?,
            to: <Hash as Wire>::get(r)?,
            opening: <Aabb as Wire>::get(r)?,
            kind: <u8 as Wire>::get(r)?,
            blocked: <bool as Wire>::get(r)?,
            waypoints: get_vec(r, 128)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct BuildingPlan {
    pub id: Hash,
    pub parcel: Hash,
    pub history: Hash,
    pub origin: Vec3,
    pub bounds: Aabb,
    pub typology: u16,
    pub floors: u16,
    pub components: Vec<Component>,
    pub rooms: Vec<Room>,
    pub portals: Vec<Portal>,
}

impl Wire for BuildingPlan {
    const MIN: usize = <Hash as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + <Aabb as Wire>::MIN
        + <u16 as Wire>::MIN
        + <u16 as Wire>::MIN
        + 4
        + 4
        + 4;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.parcel.put(out)?;
        self.history.put(out)?;
        self.origin.put(out)?;
        self.bounds.put(out)?;
        self.typology.put(out)?;
        self.floors.put(out)?;
        put_vec(&self.components, 65_536, out)?;
        put_vec(&self.rooms, 4_096, out)?;
        put_vec(&self.portals, 8_192, out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            parcel: <Hash as Wire>::get(r)?,
            history: <Hash as Wire>::get(r)?,
            origin: <Vec3 as Wire>::get(r)?,
            bounds: <Aabb as Wire>::get(r)?,
            typology: <u16 as Wire>::get(r)?,
            floors: <u16 as Wire>::get(r)?,
            components: get_vec(r, 65_536)?,
            rooms: get_vec(r, 4_096)?,
            portals: get_vec(r, 8_192)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MeshVertex {
    pub x: i32,
    pub y: i32,
    pub z: i32,
    pub material: MaterialId,
}

impl Wire for MeshVertex {
    const MIN: usize =
        <i32 as Wire>::MIN + <i32 as Wire>::MIN + <i32 as Wire>::MIN + <MaterialId as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.x.put(out)?;
        self.y.put(out)?;
        self.z.put(out)?;
        self.material.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            x: <i32 as Wire>::get(r)?,
            y: <i32 as Wire>::get(r)?,
            z: <i32 as Wire>::get(r)?,
            material: <MaterialId as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MeshSpan {
    pub first_index: u32,
    pub count: u32,
    pub component: Hash,
}

impl Wire for MeshSpan {
    const MIN: usize = <u32 as Wire>::MIN + <u32 as Wire>::MIN + <Hash as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.first_index.put(out)?;
        self.count.put(out)?;
        self.component.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            first_index: <u32 as Wire>::get(r)?,
            count: <u32 as Wire>::get(r)?,
            component: <Hash as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct MeshBatch {
    pub chunk: ChunkKey,
    pub source_hash: Hash,
    pub origin: Vec3,
    pub lod: u8,
    pub vertices: Vec<MeshVertex>,
    pub indices: Vec<u32>,
    pub spans: Vec<MeshSpan>,
}

impl Wire for MeshBatch {
    const MIN: usize = <ChunkKey as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + <u8 as Wire>::MIN
        + 4
        + 4
        + 4;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.chunk.put(out)?;
        self.source_hash.put(out)?;
        self.origin.put(out)?;
        self.lod.put(out)?;
        put_vec(&self.vertices, 1_048_576, out)?;
        put_vec(&self.indices, 3_145_728, out)?;
        put_vec(&self.spans, 65_536, out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            chunk: <ChunkKey as Wire>::get(r)?,
            source_hash: <Hash as Wire>::get(r)?,
            origin: <Vec3 as Wire>::get(r)?,
            lod: <u8 as Wire>::get(r)?,
            vertices: get_vec(r, 1_048_576)?,
            indices: get_vec(r, 3_145_728)?,
            spans: get_vec(r, 65_536)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Collider {
    pub id: Hash,
    pub component: Hash,
    pub source_hash: Hash,
    pub origin: Vec3,
    pub shape: u8,
    pub bounds: Aabb,
    pub vertices: Vec<Vec3>,
}

impl Wire for Collider {
    const MIN: usize = <Hash as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Hash as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + <u8 as Wire>::MIN
        + <Aabb as Wire>::MIN
        + 4;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.id.put(out)?;
        self.component.put(out)?;
        self.source_hash.put(out)?;
        self.origin.put(out)?;
        self.shape.put(out)?;
        self.bounds.put(out)?;
        put_vec(&self.vertices, 64, out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            id: <Hash as Wire>::get(r)?,
            component: <Hash as Wire>::get(r)?,
            source_hash: <Hash as Wire>::get(r)?,
            origin: <Vec3 as Wire>::get(r)?,
            shape: <u8 as Wire>::get(r)?,
            bounds: <Aabb as Wire>::get(r)?,
            vertices: get_vec(r, 64)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct PlayerPose {
    pub author: Hash,
    pub session: SessionId,
    pub seq: u64,
    pub tick: u64,
    pub feet: Vec3,
    pub yaw: i16,
    pub pitch: i16,
    pub velocity: Velocity,
    pub stance: u8,
    pub flags: u16,
}

impl Wire for PlayerPose {
    const MIN: usize = <Hash as Wire>::MIN
        + <SessionId as Wire>::MIN
        + <u64 as Wire>::MIN
        + <u64 as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + <i16 as Wire>::MIN
        + <i16 as Wire>::MIN
        + <Velocity as Wire>::MIN
        + <u8 as Wire>::MIN
        + <u16 as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.author.put(out)?;
        self.session.put(out)?;
        self.seq.put(out)?;
        self.tick.put(out)?;
        self.feet.put(out)?;
        self.yaw.put(out)?;
        self.pitch.put(out)?;
        self.velocity.put(out)?;
        self.stance.put(out)?;
        self.flags.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            author: <Hash as Wire>::get(r)?,
            session: <SessionId as Wire>::get(r)?,
            seq: <u64 as Wire>::get(r)?,
            tick: <u64 as Wire>::get(r)?,
            feet: <Vec3 as Wire>::get(r)?,
            yaw: <i16 as Wire>::get(r)?,
            pitch: <i16 as Wire>::get(r)?,
            velocity: <Velocity as Wire>::get(r)?,
            stance: <u8 as Wire>::get(r)?,
            flags: <u16 as Wire>::get(r)?,
        })
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TerrainTile {
    pub chunk: ChunkKey,
    pub epoch: u32,
    pub layer: u8,
    pub origin: Vec3,
    pub step_cm: u32,
    pub heights: Vec<i64>,
    pub material: MaterialId,
}

impl Wire for TerrainTile {
    const MIN: usize = <ChunkKey as Wire>::MIN
        + <u32 as Wire>::MIN
        + <u8 as Wire>::MIN
        + <Vec3 as Wire>::MIN
        + <u32 as Wire>::MIN
        + 4
        + <MaterialId as Wire>::MIN;
    fn put(&self, out: &mut Vec<u8>) -> Result<()> {
        self.chunk.put(out)?;
        self.epoch.put(out)?;
        self.layer.put(out)?;
        self.origin.put(out)?;
        self.step_cm.put(out)?;
        put_vec(&self.heights, 121, out)?;
        self.material.put(out)?;
        Ok(())
    }
    fn get(r: &mut Reader<'_>) -> Result<Self> {
        Ok(Self {
            chunk: <ChunkKey as Wire>::get(r)?,
            epoch: <u32 as Wire>::get(r)?,
            layer: <u8 as Wire>::get(r)?,
            origin: <Vec3 as Wire>::get(r)?,
            step_cm: <u32 as Wire>::get(r)?,
            heights: get_vec(r, 121)?,
            material: <MaterialId as Wire>::get(r)?,
        })
    }
}

impl TerrainQuery {
    pub const TYPE: u16 = 1;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl HistoryGraph {
    pub const TYPE: u16 = 2;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl ParcelPlan {
    pub const TYPE: u16 = 3;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl BuildingPlan {
    pub const TYPE: u16 = 4;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl Portal {
    pub const TYPE: u16 = 5;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl MeshBatch {
    pub const TYPE: u16 = 6;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl Collider {
    pub const TYPE: u16 = 7;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl MaterialId {
    pub const TYPE: u16 = 8;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl PlayerPose {
    pub const TYPE: u16 = 9;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl TerrainTile {
    pub const TYPE: u16 = 10;
    pub fn encode(&self, manifest: &Manifest) -> Result<Vec<u8>> {
        encode(self, manifest)
    }
    pub fn decode(bytes: &[u8], manifest: &Manifest) -> Result<Self> {
        decode(bytes, manifest)
    }
    pub fn hash(&self, manifest: &Manifest) -> Result<Hash> {
        Ok(record_hash(Self::TYPE, &self.encode(manifest)?))
    }
}

impl Checked for TerrainQuery {
    fn check(&self, m: &Manifest) -> Result<()> {
        let q = &self.request;
        let s = &self.sample;
        epoch(q.epoch, m)?;
        require(q.layer <= 1, RecordError::UnknownKind)?;
        require(
            s.quality <= 1 && s.biome <= 3 && s.soil <= 3 && s.resource <= 3,
            RecordError::UnknownKind,
        )?;
        require(
            [s.moisture, s.flood_risk, s.suitability]
                .into_iter()
                .all(|v| v <= 1000),
            RecordError::OutOfBounds,
        )?;
        require(
            q.layer != 0 || s.natural_y == s.surface_y,
            RecordError::NonCanonical,
        )?;
        for y in [Some(s.natural_y), Some(s.surface_y), s.water_y]
            .into_iter()
            .flatten()
        {
            global(Vec3 { x: q.x, y, z: q.z }, m)?;
        }
        if let Some((x, z)) = s.drainage_to {
            global(Vec3 { x, y: 0, z }, m)?;
        }
        Ok(())
    }
}
impl Checked for HistoryGraph {
    fn check(&self, m: &Manifest) -> Result<()> {
        region(self.region, m)?;
        epoch(self.final_epoch, m)?;
        require(self.events.len() <= 65_536, RecordError::ResourceLimit)?;
        sorted(self.events.iter().map(|e| (e.epoch, e.stage, e.id)))?;
        let mut seen = BTreeMap::new();
        for e in &self.events {
            id(&e.id)?;
            id(&e.subject)?;
            global(e.anchor, m)?;
            require(
                e.epoch <= self.final_epoch && e.maintenance <= 1000,
                RecordError::OutOfBounds,
            )?;
            require(
                Stage::try_from(e.stage).is_ok()
                    && (1..=9).contains(&e.kind)
                    && (1..=7).contains(&e.cause),
                RecordError::UnknownKind,
            )?;
            require(e.predecessors.len() <= 64, RecordError::ResourceLimit)?;
            sorted(e.predecessors.iter().copied())?;
            if let Some(parcel) = e.parcel {
                id(&parcel)?;
            }
            for p in &e.predecessors {
                id(p)?;
                // S1 cross-region references require an explicit external resolver.
                let prior = seen.get(p).ok_or(RecordError::MissingDependency)?;
                require(*prior < (e.epoch, e.stage), RecordError::NonCanonical)?;
            }
            require(
                seen.insert(e.id, (e.epoch, e.stage)).is_none(),
                RecordError::NonCanonical,
            )?;
        }
        Ok(())
    }
}
impl Checked for ParcelPlan {
    fn check(&self, m: &Manifest) -> Result<()> {
        for v in [&self.id, &self.history, &self.road] {
            id(v)?;
        }
        region(self.region, m)?;
        epoch(self.birth_epoch, m)?;
        bounds(self.footprint)?;
        global(self.footprint.min, m)?;
        global(self.footprint.max, m)?;
        global(self.entrance, m)?;
        let p = self.entrance;
        let b = self.footprint;
        require(
            (b.min.x..=b.max.x).contains(&p.x)
                && (b.min.z..=b.max.z).contains(&p.z)
                && (b.min.y..b.max.y).contains(&p.y)
                && (p.x == b.min.x || p.x == b.max.x || p.z == b.min.z || p.z == b.max.z),
            RecordError::OutOfBounds,
        )?;
        require(self.typology == 1, RecordError::UnknownKind)?;
        require(self.maintenance <= 1000, RecordError::OutOfBounds)
    }
}
impl GradeOverlay {
    /// Local value body only: A00 has not allocated a standalone record tag.
    pub fn encode_body(&self, m: &Manifest) -> Result<Vec<u8>> {
        self.check(m)?;
        let mut out = Vec::new();
        self.put(&mut out)?;
        Ok(out)
    }
    pub fn decode_body(bytes: &[u8], m: &Manifest) -> Result<Self> {
        let mut r = Reader { rest: bytes };
        let value = Self::get(&mut r)?;
        require(r.rest.is_empty(), RecordError::BadLength)?;
        value.check(m)?;
        Ok(value)
    }
}
impl Checked for GradeOverlay {
    fn check(&self, m: &Manifest) -> Result<()> {
        id(&self.parcel)?;
        epoch(self.epoch, m)?;
        require(
            self.min_x < self.max_x && self.min_z < self.max_z,
            RecordError::OutOfBounds,
        )?;
        global(
            Vec3 {
                x: self.min_x,
                y: 0,
                z: self.min_z,
            },
            m,
        )?;
        global(
            Vec3 {
                x: self.max_x,
                y: 0,
                z: self.max_z,
            },
            m,
        )
    }
}
impl Checked for Portal {
    fn check(&self, _m: &Manifest) -> Result<()> {
        id(&self.id)?;
        require(self.from != self.to, RecordError::InvalidId)?;
        bounds(self.opening)?;
        require((1..=4).contains(&self.kind), RecordError::UnknownKind)?;
        require(self.waypoints.len() <= 128, RecordError::ResourceLimit)?;
        require(
            self.blocked || !self.waypoints.is_empty(),
            RecordError::NonCanonical,
        )
    }
}
impl Checked for BuildingPlan {
    fn check(&self, m: &Manifest) -> Result<()> {
        self.check_geometry(m, self.typology == 1)
    }
}

impl BuildingPlan {
    // Shared structural validation; only the schema-specific caller decides
    // which classification codes are legal. C1 remains typology 1 only.
    fn check_geometry(&self, m: &Manifest, classification_allowed: bool) -> Result<()> {
        for v in [&self.id, &self.parcel, &self.history] {
            id(v)?;
        }
        global(self.origin, m)?;
        local_bounds(self.bounds, self.origin, m)?;
        require(classification_allowed, RecordError::UnknownKind)?;
        require((1..=256).contains(&self.floors), RecordError::OutOfBounds)?;
        require(
            self.components.len() <= 65_536
                && self.rooms.len() <= 4096
                && self.portals.len() <= 8192,
            RecordError::ResourceLimit,
        )?;
        sorted(self.components.iter().map(|c| c.id))?;
        sorted(self.rooms.iter().map(|r| r.id))?;
        sorted(self.portals.iter().map(|p| p.id))?;
        let mut ids = BTreeSet::new();
        let mut rooms = BTreeSet::new();
        for c in &self.components {
            id(&c.id)?;
            require(ids.insert(c.id), RecordError::NonCanonical)?;
            require((1..=6).contains(&c.role), RecordError::UnknownKind)?;
            local_bounds(c.bounds, self.origin, m)?;
            require(
                contains_bounds(self.bounds, c.bounds),
                RecordError::OutOfBounds,
            )?;
        }
        for r in &self.rooms {
            id(&r.id)?;
            require(ids.insert(r.id), RecordError::NonCanonical)?;
            rooms.insert(r.id);
            local_bounds(r.bounds, self.origin, m)?;
            require(
                contains_bounds(self.bounds, r.bounds),
                RecordError::OutOfBounds,
            )?;
        }
        for p in &self.portals {
            p.check(m)?;
            require(ids.insert(p.id), RecordError::NonCanonical)?;
            for endpoint in [p.from, p.to] {
                require(
                    endpoint == [0; 32] || rooms.contains(&endpoint),
                    RecordError::MissingDependency,
                )?;
            }
            local_bounds(p.opening, self.origin, m)?;
            for v in &p.waypoints {
                translated(self.origin, *v, m)?;
            }
        }
        Ok(())
    }
}
impl Checked for MeshBatch {
    fn check(&self, m: &Manifest) -> Result<()> {
        id(&self.source_hash)?;
        chunk_origin(self.chunk, m)?;
        global(self.origin, m)?;
        require(
            self.vertices.len() <= 1_048_576
                && self.indices.len() <= 3_145_728
                && self.spans.len() <= 65_536,
            RecordError::ResourceLimit,
        )?;
        for v in &self.vertices {
            translated(
                self.origin,
                Vec3 {
                    x: i64::from(v.x),
                    y: i64::from(v.y),
                    z: i64::from(v.z),
                },
                m,
            )?;
        }
        require(self.indices.len() % 3 == 0, RecordError::NonCanonical)?;
        require(
            self.indices
                .iter()
                .all(|&i| (i as usize) < self.vertices.len()),
            RecordError::OutOfBounds,
        )?;
        let mut end = 0u32;
        for span in &self.spans {
            id(&span.component)?;
            require(
                span.first_index == end && span.count > 0 && span.count % 3 == 0,
                RecordError::NonCanonical,
            )?;
            end = end.checked_add(span.count).ok_or(RecordError::Overflow)?;
        }
        require(
            end as usize == self.indices.len(),
            RecordError::NonCanonical,
        )
    }
}
impl Checked for Collider {
    fn check(&self, m: &Manifest) -> Result<()> {
        for v in [&self.id, &self.component, &self.source_hash] {
            id(v)?;
        }
        require(self.shape == 0, RecordError::UnsupportedShape)?;
        require(self.vertices.is_empty(), RecordError::NonCanonical)?;
        global(self.origin, m)?;
        local_bounds(self.bounds, self.origin, m)
    }
}
impl Checked for MaterialId {
    fn check(&self, _m: &Manifest) -> Result<()> {
        Ok(())
    }
}
impl Checked for PlayerPose {
    fn check(&self, m: &Manifest) -> Result<()> {
        id(&self.author)?;
        require(self.session != [0; 16], RecordError::InvalidId)?;
        global(self.feet, m)?;
        require(
            (-18_000..18_000).contains(&self.yaw) && (-9000..=9000).contains(&self.pitch),
            RecordError::OutOfBounds,
        )?;
        require(
            [self.velocity.0, self.velocity.1, self.velocity.2]
                .into_iter()
                .all(|v| v.unsigned_abs() <= 3000),
            RecordError::OutOfBounds,
        )?;
        require(
            self.stance <= 2 && self.flags == 0,
            RecordError::UnknownKind,
        )
    }
}
impl Checked for TerrainTile {
    fn check(&self, m: &Manifest) -> Result<()> {
        epoch(self.epoch, m)?;
        require(self.layer <= 1, RecordError::UnknownKind)?;
        require(
            self.step_cm == 1000 && self.heights.len() == 121,
            RecordError::NonCanonical,
        )?;
        require(
            matches!(self.material, MaterialId::Concrete | MaterialId::Asphalt),
            RecordError::UnknownKind,
        )?;
        require(
            self.origin == chunk_origin(self.chunk, m)?,
            RecordError::NonCanonical,
        )?;
        for (i, &y) in self.heights.iter().enumerate() {
            translated(
                self.origin,
                Vec3 {
                    x: (i % 11) as i64 * 1000,
                    y,
                    z: (i / 11) as i64 * 1000,
                },
                m,
            )?;
        }
        Ok(())
    }
}
impl TerrainTile {
    pub fn indices() -> Vec<u32> {
        let mut out = Vec::with_capacity(600);
        for z in 0..10 {
            for x in 0..10 {
                let a = z * 11 + x;
                let b = a + 1;
                let c = a + 11;
                let d = c + 1;
                out.extend([a, c, b, b, c, d]);
            }
        }
        out
    }
}

/// Explicit non-release city context and versioned architecture record codec.
pub mod development;
