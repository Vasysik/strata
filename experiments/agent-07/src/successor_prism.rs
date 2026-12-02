//! Successor-only upright convex geometry. This typed, local interface is
//! downstream of authenticated/digest-checked source records, not a byte codec.
use super::{Plane, Solid, World, V};
use crate::c1::{Cm, Error, Frame, Id};
use std::collections::BTreeSet;

const MAX_VERTICES: usize = 32;
const MAX_SOLIDS: usize = 65_536;
const ZERO: Id = [0; 32];

/// Exact source-space centimetres, relative to `origin` (not to the local frame).
/// Footprint is an ordered, strictly convex XZ ring, without closing duplicate.
/// Its exact XYZ bounds are independently supplied by the admitted component.
#[derive(Clone, Debug)]
pub struct VerifiedVerticalPrism {
    pub context: Id,
    pub source_plan: Id,
    pub collider: Id,
    pub component: Id,
    pub origin: Cm,
    pub min: Cm,
    pub max: Cm,
    pub footprint: Vec<[i64; 2]>,
    pub material: u16,
}

fn cross(a: [i64; 2], b: [i64; 2], p: [i64; 2]) -> i128 {
    let a = a.map(i128::from);
    let b = b.map(i128::from);
    let p = p.map(i128::from);
    (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
}

impl VerifiedVerticalPrism {
    fn solid(&self, frame: Frame) -> Result<Solid, Error> {
        let n = self.footprint.len();
        if !(3..=MAX_VERTICES).contains(&n) {
            return Err(Error::ResourceLimit);
        }
        let lo = frame.local(self.origin, self.min)?;
        let hi = frame.local(self.origin, self.max)?;
        if lo.0 >= hi.0 || lo.1 >= hi.1 || lo.2 >= hi.2 {
            return Err(Error::Bounds);
        }
        let mut min = [i64::MAX; 2];
        let mut max = [i64::MIN; 2];
        for &[x, z] in &self.footprint {
            min[0] = min[0].min(x);
            min[1] = min[1].min(z);
            max[0] = max[0].max(x);
            max[1] = max[1].max(z);
        }
        if min != [self.min[0], self.min[2]] || max != [self.max[0], self.max[2]] {
            return Err(Error::SourceMismatch);
        }
        // Source bounds check above caps differences in the integer predicates
        // below, even when local offsets nearly cancel a very distant origin.
        let mut ring = self.footprint.clone();
        let winding = cross(ring[0], ring[1], ring[2]).signum();
        if winding == 0 {
            return Err(Error::UnsupportedShape);
        }
        for i in 0..n {
            let j = (i + 1) % n;
            if (0..n).any(|k| k != i && k != j && cross(ring[i], ring[j], ring[k]).signum() != winding) {
                return Err(Error::UnsupportedShape);
            }
        }
        // Stable plane order, independent of start vertex or winding.
        if winding < 0 {
            ring.reverse();
        }
        let first = (0..n).min_by_key(|&i| ring[i]).expect("verified nonempty ring");
        ring.rotate_left(first);
        let mut result = Solid::aabb(lo, hi);
        result.material = self.material;
        for i in 0..n {
            let a = ring[i];
            let b = ring[(i + 1) % n];
            let pa = frame.local(self.origin, [a[0], self.min[1], a[1]])?;
            // CCW in (x,z) means right-hand 2D normal points outward.
            let normal = V((b[1] - a[1]) as f64, 0.0, -(b[0] - a[0]) as f64);
            // Axis faces in Solid::aabb already supply these exact directions.
            if normal.0 != 0.0 && normal.2 != 0.0 {
                result.planes.push(Plane::new(normal, normal.dot(pa)));
            }
        }
        // For the existing feet-anchored world-aligned box, Minkowski
        // expansion is exact for an upright prism: the XZ facet normals are
        // the union of ring normals and square normals; +/-Y cap separately.
        // lo/hi are retained for broadphase only, never instead of ring planes.
        Ok(result)
    }
}

impl World {
    /// Append source-verified successor solids to a frame-local world.
    ///
    /// The caller must independently verify original source bytes, digests,
    /// slot membership, complete plan closure and render identity BEFORE
    /// constructing the typed records. Equality below guards the handoff,
    /// not source authenticity. No legacy C1/AD07/AS07 byte is changed.
    pub fn with_verified_vertical_prisms(
        mut self,
        frame: Frame,
        context: Id,
        expected_plan_sources: &BTreeSet<Id>,
        prisms: &[VerifiedVerticalPrism],
    ) -> Result<Self, Error> {
        if context == ZERO {
            return Err(Error::SourceMismatch);
        }
        if prisms.len() > MAX_SOLIDS.saturating_sub(self.solids.len()) {
            return Err(Error::ResourceLimit);
        }
        let mut colliders = BTreeSet::new();
        let mut components = BTreeSet::new();
        let mut order: Vec<_> = prisms.iter().collect();
        order.sort_by_key(|p| (p.source_plan, p.collider));
        for record in order {
            if record.context != context
                || record.source_plan == ZERO
                || !expected_plan_sources.contains(&record.source_plan)
                || !(1..=6).contains(&record.material)
            {
                return Err(Error::SourceMismatch);
            }
            if record.collider == ZERO
                || record.component == ZERO
                || !colliders.insert(record.collider)
                || !components.insert(record.component)
            {
                return Err(Error::InvalidId);
            }
            self.solids.push(record.solid(frame)?);
        }
        Ok(Self::new(self.solids, self.ladders))
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{Controller, Input, STAND};

    const FRAME: Frame = Frame {
        origin: [4_000_000, 0, -6_000_000],
        horizontal_limit: 1_000_000_000_000,
        vertical_limit: 10_000_000,
    };

    fn diamond() -> VerifiedVerticalPrism {
        VerifiedVerticalPrism {
            context: [1; 32],
            source_plan: [2; 32],
            collider: [3; 32],
            component: [4; 32],
            origin: FRAME.origin,
            min: [-100, 0, -100],
            max: [100, 200, 100],
            footprint: vec![[100, 0], [0, 100], [-100, 0], [0, -100]],
            material: 2,
        }
    }

    fn from_record(record: VerifiedVerticalPrism) -> World {
        World::from_local_boxes(&[(V(-20., -1., -20.), V(20., 0., 20.))])
            .unwrap()
            .with_verified_vertical_prisms(FRAME, [1; 32], &BTreeSet::from([[2; 32]]), &[record])
            .unwrap()
    }

    #[test]
    fn exact_expansion_preserves_broadphase_corner_and_contact() {
        let world = from_record(diamond());
        assert!(world.cast(V(1.5, 0.1, -3.), V(0., 0., 6.), STAND).is_none());
        assert!(world.cast(V(1.20, 0.1, 0.8), V(0., 0., 1.), STAND).is_none());
        let face = world.cast(V(2., 0.1, 2.), V(-3., 0., -3.), STAND).unwrap();
        assert!((face.t - 0.4).abs() < 1e-10);
        assert!(face.n.0 > 0.7 && face.n.2 > 0.7);
        let tip = world.cast(V(2., 0.1, 0.), V(-1., 0., 0.), STAND).unwrap();
        assert!((tip.t - 0.7).abs() < 1e-10);
        assert_eq!(tip.n, V(1., 0., 0.));
        let top = world.cast(V(0., 4., 0.), V(0., -3., 0.), STAND).unwrap();
        assert!((top.t - 2. / 3.).abs() < 1e-10);
        assert_eq!(top.n, V(0., 1., 0.));
    }

    #[test]
    fn existing_controller_walks_past_prism_but_not_through_face() {
        let world = from_record(diamond());
        let mut corner = Controller::spawn(&world, V(1.5, 0., -3.)).unwrap();
        let mut blocked = Controller::spawn(&world, V(0., 0., -3.)).unwrap();
        let input = Input { z: 1., ..Input::default() };
        for _ in 0..180 {
            assert!(corner.tick(&world, input));
            assert!(blocked.tick(&world, input));
        }
        assert!(corner.position().2 > 1.);
        assert!((-1.31..=-1.29).contains(&blocked.position().2));
        assert_eq!(corner.recovery_count(), 0);
        assert_eq!(blocked.recovery_count(), 0);
    }

    #[test]
    fn rejects_tampered_extent_concavity_duplicate_and_wrong_context() {
        let mut wrong_extent = diamond();
        wrong_extent.max[0] += 1;
        assert_eq!(wrong_extent.solid(FRAME).unwrap_err(), Error::SourceMismatch);
        let mut concave = diamond();
        concave.footprint.insert(1, [1, 1]);
        assert_eq!(concave.solid(FRAME).unwrap_err(), Error::UnsupportedShape);
        let mut duplicate = diamond();
        duplicate.footprint.push(duplicate.footprint[0]);
        assert_eq!(duplicate.solid(FRAME).unwrap_err(), Error::UnsupportedShape);
        let records = [diamond()];
        let world = World::from_local_boxes(&[]).unwrap();
        assert!(matches!(
            world.with_verified_vertical_prisms(FRAME, [5; 32], &BTreeSet::from([[2; 32]]), &records),
            Err(Error::SourceMismatch)
        ));
    }
}

const SOURCE_XZ_DEN: i128 = 1_000_000;

/// The A00 raw development export provides global XZ centimetre numerators
/// (denominator 1,000,000) and signed global integer Y centimetres. This is
/// downstream of source verification, not a C1/DEV-CITY plan or packet.
#[derive(Clone, Debug)]
pub struct VerifiedRationalVerticalPrism {
    pub context: Id,
    pub source_decision: Id,
    pub collider: Id,
    pub corners_xz_numerator_cm: [[i64; 2]; 4],
    pub y_range_cm: [i64; 2],
    pub material: u16,
}

impl VerifiedRationalVerticalPrism {
    fn solid(&self, frame: Frame) -> Result<Solid, Error> {
        let [y0, y1] = self.y_range_cm;
        if y0 >= y1 {
            return Err(Error::Bounds);
        }
        let lo_y = frame.local([frame.origin[0], y0, frame.origin[2]], [0; 3])?.1;
        let hi_y = frame.local([frame.origin[0], y1, frame.origin[2]], [0; 3])?.1;
        let mut ring = self.corners_xz_numerator_cm;
        let offsets = [i128::from(frame.origin[0]), i128::from(frame.origin[2])]
            .map(|x| x * SOURCE_XZ_DEN);
        let limit = i128::from(frame.horizontal_limit) * SOURCE_XZ_DEN;
        let local = |p: [i64; 2]| -> Result<V, Error> {
            let g = p.map(i128::from);
            if g.iter().any(|&v| v < -limit || v >= limit) {
                return Err(Error::Bounds);
            }
            let delta = [g[0] - offsets[0], g[1] - offsets[1]];
            if delta.iter().any(|v| v.abs() > 1_000_000 * SOURCE_XZ_DEN) {
                return Err(Error::Bounds);
            }
            // Subtract the frame origin in integer space, only then convert.
            // Neither cell floor nor integer-centimetre snapping is performed.
            Ok(V(delta[0] as f64 / 100_000_000., 0., delta[1] as f64 / 100_000_000.))
        };
        let mut lo = V(f64::INFINITY, lo_y, f64::INFINITY);
        let mut hi = V(f64::NEG_INFINITY, hi_y, f64::NEG_INFINITY);
        for &p in &ring {
            let v = local(p)?;
            lo.0 = lo.0.min(v.0);
            lo.2 = lo.2.min(v.2);
            hi.0 = hi.0.max(v.0);
            hi.2 = hi.2.max(v.2);
        }
        let wind = cross(ring[0], ring[1], ring[2]).signum();
        if wind == 0 || (0..4).any(|i| {
            (2..4).any(|k| cross(ring[i], ring[(i+1)%4], ring[(i+k)%4]).signum() != wind)
        }) {
            return Err(Error::UnsupportedShape);
        }
        if wind < 0 {
            ring.reverse();
        }
        let first = (0..4).min_by_key(|&i| ring[i]).expect("quad is nonempty");
        ring.rotate_left(first);
        let mut solid = Solid::aabb(lo, hi);
        solid.material = self.material;
        for i in 0..4 {
            let a = ring[i];
            let b = ring[(i+1)%4];
            let normal = V((b[1]-a[1]) as f64, 0., -(b[0]-a[0]) as f64);
            if normal.0 != 0. && normal.2 != 0. {
                solid.planes.push(Plane::new(normal, normal.dot(local(a)?)));
            }
        }
        Ok(solid)
    }
}

impl World {
    /// Apply checked raw developer records. The verifier retains responsibility
    /// for the expected source decisions, hashes, closure and independent renderer.
    pub fn with_verified_rational_vertical_prisms(
        mut self,
        frame: Frame,
        context: Id,
        expected_decisions: &BTreeSet<Id>,
        prisms: &[VerifiedRationalVerticalPrism],
    ) -> Result<Self, Error> {
        if context == ZERO {
            return Err(Error::SourceMismatch);
        }
        if prisms.len() > MAX_SOLIDS.saturating_sub(self.solids.len()) {
            return Err(Error::ResourceLimit);
        }
        let mut ids = BTreeSet::new();
        let mut order: Vec<_> = prisms.iter().collect();
        order.sort_by_key(|p| (p.source_decision, p.collider));
        for record in order {
            if record.context != context || record.source_decision == ZERO
                || !expected_decisions.contains(&record.source_decision)
                || !(1..=6).contains(&record.material)
            {
                return Err(Error::SourceMismatch);
            }
            if record.collider == ZERO || !ids.insert(record.collider) {
                return Err(Error::InvalidId);
            }
            self.solids.push(record.solid(frame)?);
        }
        Ok(Self::new(self.solids, self.ladders))
    }
}

impl World {
    /// Build a local world from a separately verified carrier window.
    /// Caller validates canonical byte records, source identity and all seams.
    pub fn from_verified_successor_terrain(
        frame: Frame,
        tiles: &[crate::c1::TerrainTile],
    ) -> Result<Self, Error> {
        if tiles.is_empty() || tiles.len() > 200 {
            return Err(Error::ResourceLimit);
        }
        let mut keys = BTreeSet::new();
        let mut order: Vec<_> = tiles.iter().collect();
        order.sort_by_key(|t| t.chunk);
        let mut solids = Vec::new();
        for t in order {
            if !keys.insert(t.chunk) || t.layer != 0 {
                return Err(Error::SourceMismatch);
            }
            crate::c1::append_terrain(frame, t, t.source_hash, &mut solids)?;
        }
        Ok(Self::new(solids, vec![]))
    }

    /// Check the exact current controller shape without moving/recovering it.
    pub fn successor_pose_clear(&self, player: &crate::Controller) -> bool {
        self.free(player.position(), player.height)
    }
}

impl crate::Controller {
    /// Bounded successor spawn, not legacy fallback that may move farther away.
    pub fn spawn_successor_near(world: &World, anchor: V) -> Option<Self> {
        Self::spawn_near(world, anchor)
    }
}
