//! Logical C1 adapter, not a canonical codec. Replace local types with A01 types
//! when the approved workspace is available. Source digests are producer inputs.
use super::{cross, dot, sub, tri, unit};

pub type Id = [u8; 32];
pub type Vec3Cm = [i64; 3];
pub const CHUNK_CM: i64 = 10_000;
pub const MAX_VERTICES: usize = 1_048_576;
pub const MAX_INDICES: usize = 3_145_728;
pub const MAX_SPANS: usize = 65_536;
const MAX_RECORD_BYTES: usize = 64 * 1024 * 1024;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    OutOfBounds,
    Overflow,
    InvalidId,
    NonCanonical,
    UnknownKind,
    ResourceLimit,
    MissingDependency,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Limits {
    pub horizontal: i64,
    pub vertical: i64,
}
impl Limits {
    pub fn contains(self, point: Vec3Cm) -> bool {
        (1..=1_000_000_000_000).contains(&self.horizontal)
            && (1..=10_000_000).contains(&self.vertical)
            && (-self.horizontal..self.horizontal).contains(&point[0])
            && (-self.vertical..self.vertical).contains(&point[1])
            && (-self.horizontal..self.horizontal).contains(&point[2])
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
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
    type Error = Error;
    fn try_from(value: u16) -> Result<Self, Error> {
        match value {
            1 => Ok(Self::Concrete),
            2 => Ok(Self::PanelJoint),
            3 => Ok(Self::Asphalt),
            4 => Ok(Self::Steel),
            5 => Ok(Self::Glass),
            6 => Ok(Self::Paint),
            _ => Err(Error::UnknownKind),
        }
    }
}
impl MaterialId {
    // Placeholder albedo lookup only; A06 atlas is the production appearance.
    fn gray(self) -> f32 {
        match self {
            Self::Concrete => 0.53,
            Self::PanelJoint => 0.37,
            Self::Asphalt => 0.30,
            Self::Steel => 0.42,
            Self::Glass => 0.16,
            Self::Paint => 0.66,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Vertex {
    pub cm: [i32; 3],
    pub material: MaterialId,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Span {
    pub first_index: u32,
    pub count: u32,
    pub component: Id,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MeshBatch {
    pub chunk: [i64; 2],
    pub source_hash: Id,
    pub origin: Vec3Cm,
    pub lod: u8,
    pub vertices: Vec<Vertex>,
    pub indices: Vec<u32>,
    pub spans: Vec<Span>,
}

pub fn chunk_of(point: Vec3Cm) -> [i64; 2] {
    [point[0].div_euclid(CHUNK_CM), point[2].div_euclid(CHUNK_CM)]
}

fn chunk_origin(chunk: [i64; 2]) -> Result<Vec3Cm, Error> {
    Ok([
        chunk[0].checked_mul(CHUNK_CM).ok_or(Error::Overflow)?,
        0,
        chunk[1].checked_mul(CHUNK_CM).ok_or(Error::Overflow)?,
    ])
}

fn global(origin: Vec3Cm, local: [i32; 3]) -> Result<Vec3Cm, Error> {
    Ok([
        origin[0]
            .checked_add(i64::from(local[0]))
            .ok_or(Error::Overflow)?,
        origin[1]
            .checked_add(i64::from(local[1]))
            .ok_or(Error::Overflow)?,
        origin[2]
            .checked_add(i64::from(local[2]))
            .ok_or(Error::Overflow)?,
    ])
}

/// Integer subtraction precedes float conversion. Limit the visible relative
/// domain to 10 km per axis, where sub-centimeter float precision is retained.
pub fn rebase(point: Vec3Cm, camera_origin: Vec3Cm) -> Result<[f32; 3], Error> {
    let mut out = [0.; 3];
    for (i, dst) in out.iter_mut().enumerate() {
        let delta = i128::from(point[i]) - i128::from(camera_origin[i]);
        if !(-1_000_000..=1_000_000).contains(&delta) {
            return Err(Error::OutOfBounds);
        }
        *dst = delta as f32 * 0.01;
    }
    Ok(out)
}

impl MeshBatch {
    /// Narrow S1 adapter: batches already clipped/assigned by producers, origin
    /// x/z at chunk minimum, inclusive mesh border. Hash equality is against a
    /// trusted producer-provided digest; not a second hash/serialization codec.
    pub fn validate(&self, expected: Id, limits: Limits) -> Result<(), Error> {
        self.validate_origin(expected, limits, false)
    }

    pub(crate) fn validate_origin(
        &self,
        expected: Id,
        limits: Limits,
        development: bool,
    ) -> Result<(), Error> {
        if expected == [0; 32] || self.source_hash == [0; 32] {
            return Err(Error::InvalidId);
        }
        if self.source_hash != expected {
            return Err(Error::MissingDependency);
        }
        if self.vertices.len() > MAX_VERTICES
            || self.indices.len() > MAX_INDICES
            || self.spans.len() > MAX_SPANS
            || 119 + 14 * self.vertices.len() + 4 * self.indices.len() + 40 * self.spans.len()
                > MAX_RECORD_BYTES
        {
            return Err(Error::ResourceLimit);
        }
        if self.lod > 1 {
            return Err(Error::UnknownKind);
        }
        let base = chunk_origin(self.chunk)?;
        if (!development && (self.origin[0] != base[0] || self.origin[2] != base[2]))
            || !limits.contains(self.origin)
        {
            return Err(Error::OutOfBounds);
        }
        if self.vertices.is_empty() || self.indices.is_empty() || self.spans.is_empty() {
            return Err(Error::NonCanonical);
        }
        for vertex in &self.vertices {
            let point = global(self.origin, vertex.cm)?;
            if !(0..=i128::from(CHUNK_CM)).contains(&(i128::from(point[0]) - i128::from(base[0])))
                || !(0..=i128::from(CHUNK_CM))
                    .contains(&(i128::from(point[2]) - i128::from(base[2])))
                || !limits.contains(point)
            {
                return Err(Error::OutOfBounds);
            }
        }
        if !self.indices.chunks_exact(3).remainder().is_empty()
            || self
                .indices
                .iter()
                .any(|&i| i as usize >= self.vertices.len())
        {
            return Err(Error::NonCanonical);
        }
        let mut next = 0u32;
        for span in &self.spans {
            if span.component == [0; 32] {
                return Err(Error::InvalidId);
            }
            if span.first_index != next || span.count == 0 || span.count.checked_rem(3) != Some(0) {
                return Err(Error::NonCanonical);
            }
            next = next.checked_add(span.count).ok_or(Error::Overflow)?;
        }
        if next as usize != self.indices.len() {
            return Err(Error::NonCanonical);
        }
        Ok(())
    }

    /// Render-only expanded triangle stream for flat normals. Material changes
    /// within a triangle are not supported by this S1 albedo adapter.
    pub fn to_gpu(
        &self,
        expected: Id,
        limits: Limits,
        camera_origin: Vec3Cm,
    ) -> Result<Vec<f32>, Error> {
        self.to_gpu_origin(expected, limits, camera_origin, false)
    }

    fn to_gpu_origin(
        &self,
        expected: Id,
        limits: Limits,
        camera_origin: Vec3Cm,
        development: bool,
    ) -> Result<Vec<f32>, Error> {
        self.validate_origin(expected, limits, development)?;
        let size = self.indices.len() * super::STRIDE;
        if size > super::MAX_FLOATS {
            return Err(Error::ResourceLimit);
        }
        let mut out = Vec::with_capacity(size);
        for triangle in self.indices.chunks_exact(3) {
            let [a, b, c] = [triangle[0], triangle[1], triangle[2]];
            let [a, b, c] = [a, b, c].map(|i| self.vertices[i as usize]);
            if a.material != b.material || a.material != c.material {
                return Err(Error::NonCanonical);
            }
            // Calculate normals in chunk-local space; translation cannot alter them.
            let local = |v: Vertex| v.cm.map(|x| x as f32 * 0.01);
            let normal = cross(sub(local(b), local(a)), sub(local(c), local(a)));
            if dot(normal, normal) == 0. {
                return Err(Error::NonCanonical);
            }
            tri(
                &mut out,
                rebase(global(self.origin, a.cm)?, camera_origin)?,
                rebase(global(self.origin, b.cm)?, camera_origin)?,
                rebase(global(self.origin, c.cm)?, camera_origin)?,
                unit(normal),
                a.material.gray(),
            );
        }
        Ok(out)
    }

    /// Same validated triangles, but the last attribute carries MaterialId
    /// instead of legacy grayscale. Positions are relative to batch origin.
    pub fn to_gpu_material(&self, expected: Id, limits: Limits) -> Result<Vec<f32>, Error> {
        self.to_gpu_material_origin(expected, limits, false)
    }

    pub(crate) fn to_gpu_material_origin(
        &self,
        expected: Id,
        limits: Limits,
        development: bool,
    ) -> Result<Vec<f32>, Error> {
        let mut out = self.to_gpu_origin(expected, limits, self.origin, development)?;
        for (v, &index) in out.chunks_exact_mut(super::STRIDE).zip(&self.indices) {
            v[6] = self.vertices[index as usize].material as u16 as f32;
        }
        Ok(out)
    }
}

/// C1 TerrainTile logical input. Source hash supplied by A03/A01. Component
/// identity for the span is supplied by the caller, not fabricated here.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TerrainTile {
    pub chunk: [i64; 2],
    pub epoch: u32,
    pub layer: u8,
    pub origin: Vec3Cm,
    pub step_cm: u32,
    pub heights: [i64; 121],
    pub material: MaterialId,
}

impl TerrainTile {
    fn planar(&self) -> bool {
        let base = i128::from(self.heights[0]);
        let dx = i128::from(self.heights[10]) - base;
        let dz = i128::from(self.heights[110]) - base;
        self.heights.iter().enumerate().all(|(i, &h)| {
            10 * (i128::from(h) - base) == (i % 11) as i128 * dx + (i / 11) as i128 * dz
        })
    }

    pub fn mesh(
        &self,
        source_hash: Id,
        component: Id,
        requested_lod: u8,
        limits: Limits,
    ) -> Result<MeshBatch, Error> {
        if self.step_cm != 1000
            || self.layer > 1
            || requested_lod > 1
            || !matches!(self.material, MaterialId::Concrete | MaterialId::Asphalt)
        {
            return Err(Error::UnknownKind);
        }
        if self.origin != chunk_origin(self.chunk)? {
            return Err(Error::OutOfBounds);
        }
        let mut vertices = Vec::with_capacity(121);
        for (i, &h) in self.heights.iter().enumerate() {
            vertices.push(Vertex {
                cm: [
                    (i % 11) as i32 * 1000,
                    i32::try_from(h).map_err(|_| Error::Overflow)?,
                    (i / 11) as i32 * 1000,
                ],
                material: self.material,
            });
        }
        // Only exactly planar tiles may simplify: same surface and all 40
        // perimeter segments retained. Nonplanar tiles stay at C1 LOD0.
        let lod = u8::from(requested_lod == 1 && self.planar());
        let mut indices = Vec::with_capacity(if lod == 0 { 600 } else { 120 });
        if lod == 0 {
            for z in 0..10u32 {
                for x in 0..10u32 {
                    let a = z * 11 + x;
                    let (b, c, d) = (a + 1, a + 11, a + 12);
                    indices.extend_from_slice(&[a, c, b, b, c, d]);
                }
            }
        } else {
            let boundary: Vec<u32> = (0..10)
                .map(|z| z * 11)
                .chain((0..10).map(|x| 110 + x))
                .chain((1..=10).rev().map(|z| z * 11 + 10))
                .chain((1..=10).rev())
                .collect();
            for i in 0..boundary.len() {
                indices.extend_from_slice(&[60, boundary[i], boundary[(i + 1) % 40]]);
            }
        }
        let spans = vec![Span {
            first_index: 0,
            count: indices.len() as u32,
            component,
        }];
        let batch = MeshBatch {
            chunk: self.chunk,
            source_hash,
            origin: self.origin,
            lod,
            vertices,
            indices,
            spans,
        };
        batch.validate(source_hash, limits)?;
        Ok(batch)
    }
}

/// A05 solid components, already converted to C1 axes and assigned to chunk.
/// No invented facade/door collision. Spanning solids need producer clipping.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Solid {
    pub id: Id,
    pub material: MaterialId,
    pub min: [i32; 3],
    pub max: [i32; 3],
}

pub fn solids_mesh(
    chunk: [i64; 2],
    origin: Vec3Cm,
    source_hash: Id,
    solids: &[Solid],
    limits: Limits,
) -> Result<MeshBatch, Error> {
    let masks = vec![63u8; solids.len().min(MAX_SPANS)];
    solids_with_faces(chunk, origin, source_hash, solids, &masks, limits)
}

fn solids_with_faces(
    chunk: [i64; 2],
    origin: Vec3Cm,
    source_hash: Id,
    solids: &[Solid],
    masks: &[u8],
    limits: Limits,
) -> Result<MeshBatch, Error> {
    if solids.len() > MAX_SPANS || masks.len() != solids.len() {
        return Err(Error::ResourceLimit);
    }
    let mut batch = MeshBatch {
        chunk,
        source_hash,
        origin,
        lod: 0,
        vertices: Vec::with_capacity(solids.len() * 8),
        indices: Vec::with_capacity(solids.len() * 36),
        spans: Vec::with_capacity(solids.len()),
    };
    let mut last = None;
    for (solid, &mask) in solids.iter().zip(masks) {
        if last.is_some_and(|id| id >= solid.id)
            || (0..3).any(|axis| solid.min[axis] >= solid.max[axis])
        {
            return Err(Error::NonCanonical);
        }
        last = Some(solid.id);
        let [x, y, z] = solid.min;
        let [a, b, c] = solid.max;
        let base = batch.vertices.len() as u32;
        let start = batch.indices.len() as u32;
        for cm in [
            [x, y, z],
            [a, y, z],
            [a, b, z],
            [x, b, z],
            [x, y, c],
            [a, y, c],
            [a, b, c],
            [x, b, c],
        ] {
            batch.vertices.push(Vertex {
                cm,
                material: solid.material,
            });
        }
        let faces = [
            [0, 3, 2, 0, 2, 1],
            [4, 5, 6, 4, 6, 7],
            [0, 4, 7, 0, 7, 3],
            [1, 2, 6, 1, 6, 5],
            [3, 7, 6, 3, 6, 2],
            [0, 1, 5, 0, 5, 4],
        ];
        for (face, indices) in faces.iter().enumerate() {
            if mask & (1 << face) != 0 {
                batch.indices.extend(indices.iter().map(|i| base + i));
            }
        }
        batch.spans.push(Span {
            first_index: start,
            count: batch.indices.len() as u32 - start,
            component: solid.id,
        });
    }
    batch.validate(source_hash, limits)?;
    Ok(batch)
}

/// Full A05 component in global cm, before any render chunk clipping.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct WorldSolid {
    pub id: Id,
    pub material: MaterialId,
    pub min: Vec3Cm,
    pub max: Vec3Cm,
}

/// Clip original faces, never emit an artificial cap at a chunk boundary.
/// Distinct original overlapping components are not boolean-unioned.
pub fn clip_solids(
    chunk: [i64; 2],
    origin: Vec3Cm,
    source_hash: Id,
    solids: &[WorldSolid],
    limits: Limits,
) -> Result<Option<MeshBatch>, Error> {
    if solids.len() > MAX_SPANS {
        return Err(Error::ResourceLimit);
    }
    let base = chunk_origin(chunk)?;
    if origin[0] != base[0] || origin[2] != base[2] || !limits.contains(origin) {
        return Err(Error::OutOfBounds);
    }
    let mut local = Vec::new();
    let mut masks = Vec::new();
    let mut last = None;
    for s in solids {
        if s.id == [0; 32]
            || last.is_some_and(|id| id >= s.id)
            || (0..3).any(|axis| s.min[axis] >= s.max[axis])
        {
            return Err(Error::NonCanonical);
        }
        if !limits.contains(s.min) || !limits.contains(s.max) {
            return Err(Error::OutOfBounds);
        }
        last = Some(s.id);
        let mut lo = s.min;
        let mut hi = s.max;
        for axis in [0, 2] {
            lo[axis] = lo[axis].max(origin[axis]);
            hi[axis] = hi[axis].min(origin[axis] + CHUNK_CM);
        }
        if lo[0] >= hi[0] || lo[2] >= hi[2] {
            continue;
        }
        let mask = u8::from(lo[2] == s.min[2])
            | (u8::from(hi[2] == s.max[2]) << 1)
            | (u8::from(lo[0] == s.min[0]) << 2)
            | (u8::from(hi[0] == s.max[0]) << 3)
            | 48;
        let mut min = [0; 3];
        let mut max = [0; 3];
        for axis in 0..3 {
            min[axis] = i32::try_from(lo[axis] - origin[axis]).map_err(|_| Error::Overflow)?;
            max[axis] = i32::try_from(hi[axis] - origin[axis]).map_err(|_| Error::Overflow)?;
        }
        local.push(Solid {
            id: s.id,
            material: s.material,
            min,
            max,
        });
        masks.push(mask);
    }
    if local.is_empty() {
        return Ok(None);
    }
    solids_with_faces(chunk, origin, source_hash, &local, &masks, limits).map(Some)
}

#[cfg(test)]
mod tests {
    use super::*;
    const LIMITS: Limits = Limits {
        horizontal: 1_000_000_000_000,
        vertical: 10_000_000,
    };
    const HASH: Id = [9; 32];
    const COMPONENT: Id = [8; 32];

    fn tile(chunk: [i64; 2]) -> TerrainTile {
        TerrainTile {
            chunk,
            epoch: 1,
            layer: 1,
            origin: chunk_origin(chunk).unwrap(),
            step_cm: 1000,
            heights: [0; 121],
            material: MaterialId::Concrete,
        }
    }

    #[test]
    fn large_negative_rebase() {
        assert_eq!(chunk_of([-1, 0, -10_001]), [-1, -2]);
        let base = [-999_999_990_000, 10, 999_999_980_000];
        let point = [base[0] + 1, 12, base[2] - 3];
        let rel = rebase(point, base).unwrap();
        assert!((rel[0] - 0.01).abs() < 0.000001);
        assert!((rel[2] + 0.03).abs() < 0.000001);
        assert_eq!(
            rebase([i64::MAX, 0, 0], [i64::MIN, 0, 0]),
            Err(Error::OutOfBounds)
        );
    }

    #[test]
    fn terrain_exact_triangles_and_lod_edges() {
        let west = tile([-1, 0]);
        let east = tile([0, 0]);
        let a = west.mesh(HASH, COMPONENT, 0, LIMITS).unwrap();
        let b = east.mesh(HASH, COMPONENT, 1, LIMITS).unwrap();
        assert_eq!(&a.indices[..6], &[0, 11, 1, 1, 11, 12]);
        assert_eq!(a.indices.len(), 600);
        assert_eq!(b.indices.len(), 120);
        for z in 0..11 {
            let av = a.vertices[z * 11 + 10];
            let bv = b.vertices[z * 11];
            assert_eq!(global(a.origin, av.cm), global(b.origin, bv.cm));
            assert!(b.indices.contains(&((z * 11) as u32)));
        }
        let gpu = b.to_gpu(HASH, LIMITS, [0; 3]).unwrap();
        assert!(gpu.chunks_exact(7).all(|v| v[4] > 0.999));
        let mut uneven = east;
        uneven.heights[60] = 50;
        assert_eq!(uneven.mesh(HASH, COMPONENT, 1, LIMITS).unwrap().lod, 0);
    }

    #[test]
    fn rejects_invalid_mesh_and_material() {
        assert_eq!(MaterialId::try_from(0), Err(Error::UnknownKind));
        assert_eq!(MaterialId::try_from(7), Err(Error::UnknownKind));
        let mut batch = tile([0, 0]).mesh(HASH, COMPONENT, 0, LIMITS).unwrap();
        assert_eq!(
            batch.validate([7; 32], LIMITS),
            Err(Error::MissingDependency)
        );
        batch.indices[0] = 121;
        assert_eq!(batch.validate(HASH, LIMITS), Err(Error::NonCanonical));
        batch.indices[0] = 0;
        batch.spans[0].count -= 3;
        assert_eq!(batch.validate(HASH, LIMITS), Err(Error::NonCanonical));
        batch.spans[0].count += 3;
        batch.origin[0] = 1;
        assert_eq!(batch.validate(HASH, LIMITS), Err(Error::OutOfBounds));
    }

    #[test]
    fn clipped_component_has_no_internal_cap() {
        let solids = [WorldSolid {
            id: COMPONENT,
            material: MaterialId::Concrete,
            min: [-100, 0, 10],
            max: [100, 200, 200],
        }];
        for chunk in [[-1, 0], [0, 0]] {
            let origin = chunk_origin(chunk).unwrap();
            let batch = clip_solids(chunk, origin, HASH, &solids, LIMITS)
                .unwrap()
                .unwrap();
            assert_eq!(batch.indices.len(), 30);
            for triangle in batch.indices.chunks_exact(3) {
                assert!(!triangle
                    .iter()
                    .all(|&i| { origin[0] + i64::from(batch.vertices[i as usize].cm[0]) == 0 }));
            }
            let gpu = batch.to_gpu_material(HASH, LIMITS).unwrap();
            assert!(gpu.chunks_exact(7).all(|v| v[6] == 1.));
        }
    }

    #[test]
    fn solid_spans_preserve_door_gap() {
        let components = [
            Solid {
                id: [1; 32],
                material: MaterialId::Concrete,
                min: [0, 0, 0],
                max: [100, 300, 20],
            },
            Solid {
                id: [2; 32],
                material: MaterialId::Concrete,
                min: [200, 0, 0],
                max: [300, 300, 20],
            },
        ];
        let mesh = solids_mesh([0, 0], [0; 3], HASH, &components, LIMITS).unwrap();
        assert_eq!(mesh.spans.len(), 2);
        for span in &mesh.spans {
            let range = span.first_index as usize..(span.first_index + span.count) as usize;
            let points = &mesh.indices[range];
            assert!(points.iter().all(|&i| {
                let x = mesh.vertices[i as usize].cm[0];
                if span.component == [1; 32] {
                    x <= 100
                } else {
                    x >= 200
                }
            }));
        }
        assert_eq!(mesh.to_gpu(HASH, LIMITS, [0; 3]).unwrap().len(), 72 * 7);
    }
}
