//! A07 consumer of the exact A01 DEV-CITY-v1 Rust codec. Not a second codec.
use std::collections::BTreeSet;
use strata_a07_controller::{
    bridge::MAX_BYTES,
    c1::{Cm, Collider, Frame, Id, Portal, TerrainTile},
    scene::{Component, DistrictInput, PlanInput, TileInput},
};
use strata_core::Manifest;
use strata_math::Vec3;
use strata_world::records::{
    development::{DevelopmentContext, DevelopmentGeometry, DevelopmentPlan, CONTEXT_LEN},
    TerrainTile as SourceTile,
};

type Result<T> = std::result::Result<T, &'static str>;

fn need(ok: bool, reason: &'static str) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(reason)
    }
}

fn cm(v: Vec3) -> Cm {
    [v.x, v.y, v.z]
}

struct Reader<'a>(&'a [u8]);

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> Result<&'a [u8]> {
        let v = self.0.get(..n).ok_or("truncated request")?;
        self.0 = &self.0[n..];
        Ok(v)
    }

    fn fixed<const N: usize>(&mut self) -> Result<[u8; N]> {
        self.take(N)?.try_into().map_err(|_| "truncated request")
    }

    fn u32(&mut self) -> Result<u32> {
        Ok(u32::from_le_bytes(self.fixed()?))
    }

    fn i64(&mut self) -> Result<i64> {
        Ok(i64::from_le_bytes(self.fixed()?))
    }

    fn point(&mut self) -> Result<Cm> {
        Ok([self.i64()?, self.i64()?, self.i64()?])
    }

    fn count(&mut self, cap: usize) -> Result<usize> {
        let n = self.u32()? as usize;
        need(n <= cap, "count limit")?;
        Ok(n)
    }

    fn record(&mut self, cap: usize) -> Result<(Id, &'a [u8])> {
        let hash = self.fixed()?;
        need(hash != [0; 32], "zero source hash")?;
        let n = self.count(cap)?;
        need(n > 0, "missing source record")?;
        Ok((hash, self.take(n)?))
    }
}

/// A01 verifies global geometry. A07 projects each collider into its own plan
/// origin using the already verified component bounds, never changing world AABB.
fn plan(
    ctx: &DevelopmentContext,
    expected: Id,
    bytes: &[u8],
    r: &mut Reader<'_>,
    remaining: usize,
) -> Result<(DevelopmentPlan, PlanInput)> {
    let dev = DevelopmentPlan::decode(bytes, ctx).map_err(|_| "DEV plan decode")?;
    let geometry = DevelopmentGeometry::new(ctx, &dev).map_err(|_| "DEV plan hash")?;
    need(
        geometry.source_hash() == expected,
        "DEV plan source mismatch",
    )?;
    let p = &dev.plan;
    let count = r.count(remaining)?;
    need(count == p.components.len(), "incomplete collider closure")?;
    let mut ids = BTreeSet::new();
    let mut components = BTreeSet::new();
    let mut colliders = Vec::with_capacity(count);
    for _ in 0..count {
        let (hash, raw) = r.record(4096)?;
        let c = geometry
            .decode_collider(raw)
            .map_err(|_| "DEV collider decode or source binding")?;
        need(
            geometry
                .collider_hash(&c)
                .map_err(|_| "DEV collider hash")?
                == hash,
            "DEV collider record digest mismatch",
        )?;
        need(
            ids.insert(c.id) && components.insert(c.component),
            "duplicate collider or component",
        )?;
        let i = p
            .components
            .binary_search_by_key(&c.component, |component| component.id)
            .map_err(|_| "missing collider component")?;
        let component = &p.components[i];
        colliders.push(Collider {
            id: c.id,
            component: c.component,
            source_hash: expected,
            origin: cm(p.origin),
            shape: c.shape,
            min: cm(component.bounds.min),
            max: cm(component.bounds.max),
            vertices: vec![],
        });
    }
    colliders.sort_by_key(|c| c.id);
    let input = PlanInput {
        world: ctx.context_id(),
        source_hash: expected,
        render_hash: expected, // exact equality to independent actual GPU set checked by adapter
        origin: cm(p.origin),
        components: p
            .components
            .iter()
            .map(|c| Component {
                id: c.id,
                material: c.material as u16,
                min: cm(c.bounds.min),
                max: cm(c.bounds.max),
            })
            .collect(),
        colliders,
        portals: p
            .portals
            .iter()
            .map(|q| Portal {
                id: q.id,
                from: q.from,
                to: q.to,
                min: cm(q.opening.min),
                max: cm(q.opening.max),
                kind: q.kind,
                blocked: q.blocked,
                waypoints: q.waypoints.iter().copied().map(cm).collect(),
            })
            .collect(),
    };
    Ok((dev, input))
}

/// DVA1 is bounded local input carrying ORIGINAL record bytes and expected
/// digests from an independently verified producer catalog. No network format.
pub fn project(raw: &[u8]) -> Result<(Id, DistrictInput)> {
    need(raw.len() <= MAX_BYTES, "request limit")?;
    let mut r = Reader(raw);
    need(r.take(4)? == b"DVA1", "request version")?;
    let context_id: Id = r.fixed()?;
    let source_world: Id = r.fixed()?;
    let descriptor = r.take(CONTEXT_LEN)?;
    let ctx = DevelopmentContext::decode(descriptor).map_err(|_| "development descriptor")?;
    need(
        ctx.context_id() == context_id
            && ctx.source_world() == source_world
            && source_world != context_id,
        "context or terrain source mismatch",
    )?;
    // Descriptor layout is A01's fixed 8-byte magic + original 160-byte manifest.
    // Decode the original source manifest without modifying its bytes.
    let source = Manifest::decode(&descriptor[8..168]).map_err(|_| "source manifest")?;
    need(
        source.world_id().bytes() == source_world,
        "source manifest identity",
    )?;
    let revision = r.u32()?;
    need(revision != 0, "revision")?;
    let frame = Frame {
        origin: r.point()?,
        horizontal_limit: source.genesis().l,
        vertical_limit: source.genesis().v,
    };
    let spawn = r.point()?;
    let epoch = source.genesis().final_epoch;
    let mut plans = Vec::new();
    let mut hashes = BTreeSet::new();
    let mut owners = BTreeSet::new();
    let mut subjects = BTreeSet::new();
    let mut parcels = BTreeSet::new();
    let mut component_ids = BTreeSet::new();
    let mut collider_ids = BTreeSet::new();
    let mut portal_ids = BTreeSet::new();
    let mut total = 0;
    let mut portals = 0;
    for _ in 0..r.count(64)? {
        let (hash, bytes) = r.record(8 * 1024 * 1024)?;
        let (dev, input) = plan(&ctx, hash, bytes, &mut r, 65_536 - total)?;
        need(
            hashes.insert(hash)
                && owners.insert(dev.plan.id)
                && subjects.insert(dev.source_building)
                && parcels.insert(dev.plan.parcel),
            "duplicate plan, source subject or active parcel",
        )?;
        need(
            input.components.iter().all(|c| component_ids.insert(c.id))
                && input.colliders.iter().all(|c| collider_ids.insert(c.id))
                && input.portals.iter().all(|p| portal_ids.insert(p.id)),
            "duplicate global geometry identity",
        )?;
        total += input.colliders.len();
        portals += input.portals.len();
        need(portals <= 8192, "portal budget")?;
        plans.push(input);
    }
    plans.sort_by_key(|p| p.source_hash);
    let mut tiles = Vec::new();
    let mut chunks = BTreeSet::new();
    for _ in 0..r.count(64)? {
        let chunk = [r.i64()?, r.i64()?];
        let (expected, bytes) = r.record(1057)?;
        let t = SourceTile::decode(bytes, &source).map_err(|_| "source TerrainTile decode")?;
        need(
            t.hash(&source).map_err(|_| "terrain hash")? == expected
                && t.layer == 0
                && t.epoch == epoch
                && [t.chunk.cx, t.chunk.cz] == chunk
                && chunks.insert(chunk),
            "terrain digest, natural layer, epoch or chunk mismatch",
        )?;
        tiles.push(TileInput {
            world: source_world,
            render_hash: expected,
            tile: TerrainTile {
                chunk,
                origin: cm(t.origin),
                source_hash: expected,
                step_cm: t.step_cm,
                material: t.material as u16,
                heights: t.heights.try_into().map_err(|_| "terrain grid")?,
                layer: t.layer,
                epoch: t.epoch,
            },
        });
    }
    need(
        !tiles.is_empty() && r.0.is_empty(),
        "missing tiles or trailing bytes",
    )?;
    tiles.sort_by_key(|t| t.tile.chunk);
    Ok((
        source_world,
        DistrictInput {
            world: context_id,
            render_world: context_id,
            frame,
            spawn,
            final_epoch: epoch,
            revision,
            plans,
            tiles,
        },
    ))
}

// Encode ONLY the existing local AS07 typed projection, with separate AD07
// transport header. Canonical encoding/decoding remains entirely in A01.
#[derive(Default)]
struct Writer(Vec<u8>);

impl Writer {
    fn raw(&mut self, bytes: &[u8]) {
        self.0.extend_from_slice(bytes);
    }

    fn u8(&mut self, v: u8) {
        self.0.push(v);
    }

    fn u16(&mut self, v: u16) {
        self.raw(&v.to_le_bytes());
    }

    fn u32(&mut self, v: u32) {
        self.raw(&v.to_le_bytes());
    }

    fn count(&mut self, n: usize) {
        self.u32(n as u32);
    }

    fn i64(&mut self, v: i64) {
        self.raw(&v.to_le_bytes());
    }

    fn point(&mut self, v: Cm) {
        for x in v {
            self.i64(x);
        }
    }
}

pub fn packet(raw: &[u8]) -> Result<Vec<u8>> {
    let (source, d) = project(raw)?;
    let mut w = Writer::default();
    w.raw(b"AD07");
    w.u16(1);
    w.raw(&source);
    w.raw(b"AS07");
    w.u16(2);
    w.raw(&d.world);
    w.raw(&d.render_world);
    w.point(d.frame.origin);
    w.i64(d.frame.horizontal_limit);
    w.i64(d.frame.vertical_limit);
    w.point(d.spawn);
    w.u32(d.final_epoch);
    w.u32(d.revision);
    w.count(d.plans.len());
    for p in d.plans {
        w.raw(&p.world);
        w.raw(&p.source_hash);
        w.raw(&p.render_hash);
        w.point(p.origin);
        w.count(p.components.len());
        for c in p.components {
            w.raw(&c.id);
            w.u16(c.material);
            w.point(c.min);
            w.point(c.max);
        }
        w.count(p.colliders.len());
        for c in p.colliders {
            w.raw(&c.id);
            w.raw(&c.component);
            w.raw(&c.source_hash);
            w.point(c.origin);
            w.u8(c.shape);
            w.point(c.min);
            w.point(c.max);
        }
        w.count(p.portals.len());
        for q in p.portals {
            w.raw(&q.id);
            w.raw(&q.from);
            w.raw(&q.to);
            w.point(q.min);
            w.point(q.max);
            w.u8(q.kind);
            w.u8(u8::from(q.blocked));
            w.count(q.waypoints.len());
            for v in q.waypoints {
                w.point(v);
            }
        }
    }
    w.count(d.tiles.len());
    for entry in d.tiles {
        let t = entry.tile;
        w.raw(&entry.world);
        w.raw(&entry.render_hash);
        w.raw(&t.source_hash);
        for x in t.chunk {
            w.i64(x);
        }
        w.point(t.origin);
        w.u32(t.epoch);
        w.u8(t.layer);
        w.u32(t.step_cm);
        w.u16(t.material);
        for h in t.heights {
            w.i64(h);
        }
    }
    need(w.0.len() <= MAX_BYTES, "projection limit")?;
    Ok(w.0)
}

#[cfg(target_arch = "wasm32")]
mod wasm {
    use super::*;
    use std::cell::RefCell;

    thread_local! {
        static INPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
        static OUTPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
    }

    #[no_mangle]
    pub extern "C" fn a07_admission_reserve(n: u32) -> *mut u8 {
        OUTPUT.with(|v| v.borrow_mut().clear());
        INPUT.with(|v| {
            let mut v = v.borrow_mut();
            v.clear();
            if n == 0 || n as usize > MAX_BYTES {
                return std::ptr::null_mut();
            }
            v.resize(n as usize, 0);
            v.as_mut_ptr()
        })
    }

    #[no_mangle]
    pub extern "C" fn a07_admission_project() -> u32 {
        let input = INPUT.with(|v| std::mem::take(&mut *v.borrow_mut()));
        OUTPUT.with(|v| {
            let mut v = v.borrow_mut();
            v.clear();
            match packet(&input) {
                Ok(bytes) => {
                    *v = bytes;
                    0
                }
                Err(_) => 1,
            }
        })
    }

    #[no_mangle]
    pub extern "C" fn a07_admission_output_len() -> u32 {
        OUTPUT.with(|v| v.borrow().len() as u32)
    }

    #[no_mangle]
    pub extern "C" fn a07_admission_output_ptr() -> *const u8 {
        OUTPUT.with(|v| v.borrow().as_ptr())
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use strata_world::fixture_development;

    // These are A01's own codec golden inputs, not a city or a route.
    #[test]
    fn exact_a01_plan_and_collider_admission() {
        let (ctx, dev) = fixture_development::sample();
        let (_, collider) = fixture_development::geometry(&ctx, &dev);
        let g = DevelopmentGeometry::new(&ctx, &dev).unwrap();
        let hash = g.source_hash();
        let bytes = dev.encode(&ctx).unwrap();
        let cbytes = g.encode_collider(&collider).unwrap();
        let chash = g.collider_hash(&collider).unwrap();
        let mut w = Writer::default();
        w.count(1);
        w.raw(&chash);
        w.count(cbytes.len());
        w.raw(&cbytes);
        let (_, actual) = plan(&ctx, hash, &bytes, &mut Reader(&w.0), 65_536).unwrap();
        assert_eq!(actual.source_hash, hash);
        assert_eq!(actual.colliders[0].component, collider.component);
        assert_eq!(actual.colliders[0].min, cm(collider.bounds.min));
        assert!(plan(&ctx, [9; 32], &bytes, &mut Reader(&w.0), 65_536).is_err());
        assert!(plan(&ctx, hash, &bytes, &mut Reader(&[0; 4]), 65_536).is_err());
        w.0[4] ^= 1;
        assert!(plan(&ctx, hash, &bytes, &mut Reader(&w.0), 65_536).is_err());
        w.0[4] ^= 1;
        let last = w.0.len() - 1;
        w.0[last] ^= 1;
        assert!(plan(&ctx, hash, &bytes, &mut Reader(&w.0), 65_536).is_err());
        let mut wrong_schema = bytes;
        wrong_schema[0] = 1;
        assert!(plan(&ctx, hash, &wrong_schema, &mut Reader(&w.0), 65_536).is_err());
    }

    #[test]
    fn truncated_request_fails_closed() {
        for n in 0..350 {
            assert!(packet(&vec![0; n]).is_err());
        }
    }
}
