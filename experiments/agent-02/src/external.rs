//! Temporary read-only producer-record projection into the render adapter.
//! A01 owns canonical codecs; browser verifies the actual source record hash
//! and WorldId before passing this bounded packet. No new canonical encoder.
use crate::c1::{
    self, Error, Id, Limits, MaterialId, MeshBatch, Span, TerrainTile, Vertex, WorldSolid,
};
use std::cell::RefCell;

const MAX_PACKET: usize = 8_000_000;
const MAX_CHUNKS: usize = 64;
thread_local! {
    static INPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
    static OUTPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

struct Reader<'a>(&'a [u8]);
impl Reader<'_> {
    fn take<const N: usize>(&mut self) -> Result<[u8; N], Error> {
        let value = self.0.get(..N).ok_or(Error::NonCanonical)?;
        self.0 = &self.0[N..];
        value.try_into().map_err(|_| Error::NonCanonical)
    }
    fn u8(&mut self) -> Result<u8, Error> {
        Ok(self.take::<1>()?[0])
    }
    fn u16(&mut self) -> Result<u16, Error> {
        Ok(u16::from_le_bytes(self.take()?))
    }
    fn u32(&mut self) -> Result<u32, Error> {
        Ok(u32::from_le_bytes(self.take()?))
    }
    fn i32(&mut self) -> Result<i32, Error> {
        Ok(i32::from_le_bytes(self.take()?))
    }
    fn i64(&mut self) -> Result<i64, Error> {
        Ok(i64::from_le_bytes(self.take()?))
    }
    fn point(&mut self) -> Result<[i64; 3], Error> {
        Ok([self.i64()?, self.i64()?, self.i64()?])
    }
    fn count(&mut self, max: usize, item: usize) -> Result<usize, Error> {
        let n = self.u32()? as usize;
        if n > max || n.checked_mul(item).ok_or(Error::Overflow)? > self.0.len() {
            return Err(Error::ResourceLimit);
        }
        Ok(n)
    }
    fn skip(&mut self, n: usize) -> Result<(), Error> {
        self.0 = self.0.get(n..).ok_or(Error::NonCanonical)?;
        Ok(())
    }
}

fn add(a: [i64; 3], b: [i64; 3]) -> Result<[i64; 3], Error> {
    let mut v = [0; 3];
    for axis in 0..3 {
        v[axis] = a[axis].checked_add(b[axis]).ok_or(Error::Overflow)?;
    }
    Ok(v)
}

fn terrain(
    r: &mut Reader<'_>,
    source: Id,
    id: Id,
    limits: Limits,
    lod: u8,
) -> Result<MeshBatch, Error> {
    let chunk = [r.i64()?, r.i64()?];
    let epoch = r.u32()?;
    let layer = r.u8()?;
    let origin = r.point()?;
    let step_cm = r.u32()?;
    if r.count(121, 8)? != 121 {
        return Err(Error::NonCanonical);
    }
    let mut heights = [0; 121];
    for h in &mut heights {
        *h = r.i64()?;
    }
    let material = MaterialId::try_from(r.u16()?)?;
    TerrainTile {
        chunk,
        epoch,
        layer,
        origin,
        step_cm,
        heights,
        material,
    }
    .mesh(source, id, lod, limits)
}

fn mesh(
    r: &mut Reader<'_>,
    source: Id,
    limits: Limits,
    development: bool,
) -> Result<MeshBatch, Error> {
    let chunk = [r.i64()?, r.i64()?];
    let source_hash = r.take::<32>()?;
    let origin = r.point()?;
    let lod = r.u8()?;
    let n = r.count(c1::MAX_VERTICES, 14)?;
    let mut vertices = Vec::with_capacity(n);
    for _ in 0..n {
        vertices.push(Vertex {
            cm: [r.i32()?, r.i32()?, r.i32()?],
            material: MaterialId::try_from(r.u16()?)?,
        });
    }
    let n = r.count(c1::MAX_INDICES, 4)?;
    let mut indices = Vec::with_capacity(n);
    for _ in 0..n {
        indices.push(r.u32()?);
    }
    let n = r.count(c1::MAX_SPANS, 40)?;
    let mut spans = Vec::with_capacity(n);
    for _ in 0..n {
        spans.push(Span {
            first_index: r.u32()?,
            count: r.u32()?,
            component: r.take()?,
        });
    }
    let batch = MeshBatch {
        chunk,
        source_hash,
        origin,
        lod,
        vertices,
        indices,
        spans,
    };
    batch.validate_origin(source, limits, development)?;
    Ok(batch)
}

fn building(r: &mut Reader<'_>, source: Id, limits: Limits) -> Result<Vec<MeshBatch>, Error> {
    r.skip(96)?; // building, parcel and history IDs; producer owns semantics
    let origin = r.point()?;
    if !limits.contains(origin) {
        return Err(Error::OutOfBounds);
    }
    r.skip(48)?; // plan bounds
    if r.u16()? != 1 || !(1..=256).contains(&r.u16()?) {
        return Err(Error::UnknownKind);
    }
    let n = r.count(c1::MAX_SPANS, 84)?;
    let mut solids = Vec::with_capacity(n);
    let mut chunks = std::collections::BTreeSet::new();
    let mut overlaps = 0usize;
    for _ in 0..n {
        let id = r.take()?;
        if !(1..=6).contains(&r.u16()?) {
            return Err(Error::UnknownKind);
        }
        let material = MaterialId::try_from(r.u16()?)?;
        let min = add(origin, r.point()?)?;
        let max = add(origin, r.point()?)?;
        if !limits.contains(min)
            || !limits.contains(max)
            || (0..3).any(|axis| min[axis] >= max[axis])
        {
            return Err(Error::OutOfBounds);
        }
        let lo = c1::chunk_of(min);
        let hi = c1::chunk_of([max[0] - 1, max[1], max[2] - 1]);
        if i128::from(hi[0] - lo[0] + 1) * i128::from(hi[1] - lo[1] + 1) > MAX_CHUNKS as i128 {
            return Err(Error::ResourceLimit);
        }
        let count = ((hi[0] - lo[0] + 1) * (hi[1] - lo[1] + 1)) as usize;
        overlaps = overlaps.checked_add(count).ok_or(Error::Overflow)?;
        if overlaps > MAX_PACKET / (36 * crate::STRIDE * 4 + 28) {
            return Err(Error::ResourceLimit);
        }
        for x in lo[0]..=hi[0] {
            for z in lo[1]..=hi[1] {
                chunks.insert([x, z]);
                if chunks.len() > MAX_CHUNKS {
                    return Err(Error::ResourceLimit);
                }
            }
        }
        solids.push(WorldSolid {
            id,
            material,
            min,
            max,
        });
    }
    let rooms = r.count(4096, 80)?;
    r.skip(rooms * 80)?;
    let portals = r.count(8192, 150)?;
    for _ in 0..portals {
        r.skip(144)?; // id/from/to, AABB
        if !(1..=4).contains(&r.u8()?) || r.u8()? > 1 {
            return Err(Error::UnknownKind);
        }
        let waypoints = r.count(128, 24)?;
        r.skip(waypoints * 24)?;
    }
    let mut out = Vec::new();
    for chunk in chunks {
        let base = [chunk[0] * c1::CHUNK_CM, origin[1], chunk[1] * c1::CHUNK_CM];
        if let Some(batch) = c1::clip_solids(chunk, base, source, &solids, limits)? {
            out.push(batch);
        }
    }
    Ok(out)
}

fn project(input: &[u8], kind: u32, limits: Limits, lod: u8) -> Result<Vec<u8>, Error> {
    project_version(input, kind, limits, lod, 1)
}

fn project_version(
    input: &[u8],
    kind: u32,
    limits: Limits,
    lod: u8,
    schema: u16,
) -> Result<Vec<u8>, Error> {
    if schema != 1 && (schema != 2 || kind != 6 || lod != 0) {
        return Err(Error::UnknownKind);
    }
    if lod > 1 || (lod != 0 && kind != 10) {
        return Err(Error::UnknownKind);
    }
    let mut r = Reader(input);
    let world = r.take::<32>()?;
    let source = r.take::<32>()?;
    let component = r.take::<32>()?;
    if world == [0; 32] || source == [0; 32] || r.u16()? != schema || r.take::<32>()? != world {
        return Err(Error::InvalidId);
    }
    let batches = match kind {
        4 => building(&mut r, source, limits)?,
        6 => vec![mesh(&mut r, source, limits, schema == 2)?],
        10 => vec![terrain(&mut r, source, component, limits, lod)?],
        _ => return Err(Error::UnknownKind),
    };
    if !r.0.is_empty() || batches.is_empty() {
        return Err(Error::NonCanonical);
    }
    let mut out = Vec::new();
    out.extend_from_slice(&(batches.len() as u32).to_le_bytes());
    for batch in batches {
        let gpu = if schema == 2 {
            batch.to_gpu_material_origin(source, limits, true)?
        } else {
            batch.to_gpu_material(source, limits)?
        };
        if out.len() + 28 + gpu.len() * 4 > MAX_PACKET {
            return Err(Error::ResourceLimit);
        }
        for v in batch.origin {
            out.extend_from_slice(&v.to_le_bytes());
        }
        out.extend_from_slice(&(gpu.len() as u32).to_le_bytes());
        for v in gpu {
            out.extend_from_slice(&v.to_le_bytes());
        }
    }
    Ok(out)
}

/// A single-call scratch buffer. JS copies immediately; no pointer retained
/// across allocation or calls. All browser inputs are length-bounded.
#[no_mangle]
pub extern "C" fn render_input(len: usize) -> *mut u8 {
    if !(130..=MAX_PACKET).contains(&len) {
        return std::ptr::null_mut();
    }
    INPUT.with(|input| {
        let mut input = input.borrow_mut();
        input.resize(len, 0);
        input.as_mut_ptr()
    })
}

#[no_mangle]
pub extern "C" fn render_project(kind: u32, horizontal: i64, vertical: i64) -> usize {
    render_project_lod(kind, horizontal, vertical, 0)
}

/// Render-only planar terrain LOD. Existing C1 records and default ABI unchanged.
#[no_mangle]
pub extern "C" fn render_project_lod(kind: u32, horizontal: i64, vertical: i64, lod: u32) -> usize {
    let result = INPUT.with(|input| {
        let lod = u8::try_from(lod).map_err(|_| Error::UnknownKind)?;
        project(
            &input.borrow(),
            kind,
            Limits {
                horizontal,
                vertical,
            },
            lod,
        )
    });
    OUTPUT.with(|output| {
        let mut output = output.borrow_mut();
        *output = result.unwrap_or_default();
        output.len()
    })
}

/// Projection only: browser must first execute A01 DEV-CITY-v1 verifyMesh.
/// No rewriting schema/context or passing development bytes to the C1 entrypoint.
#[no_mangle]
pub extern "C" fn render_project_development_mesh(horizontal: i64, vertical: i64) -> usize {
    let result = INPUT.with(|input| {
        project_version(
            &input.borrow(),
            6,
            Limits {
                horizontal,
                vertical,
            },
            0,
            2,
        )
    });
    OUTPUT.with(|output| {
        let mut output = output.borrow_mut();
        *output = result.unwrap_or_default();
        output.len()
    })
}

#[no_mangle]
pub extern "C" fn render_output() -> *const u8 {
    OUTPUT.with(|output| output.borrow().as_ptr())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rejects_truncated_or_foreign_record() {
        let limits = Limits {
            horizontal: 100_000,
            vertical: 10_000,
        };
        assert!(project(&[], 10, limits, 0).is_err());
        let mut bytes = vec![1; 130];
        bytes[96..98].copy_from_slice(&1u16.to_le_bytes());
        bytes[98] = 2;
        assert!(project(&bytes, 10, limits, 0).is_err());
        bytes[98] = 1;
        assert!(project(&bytes, 10, limits, 0).is_err());
    }
}
