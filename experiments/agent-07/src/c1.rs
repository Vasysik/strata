//! Logical C1 consumer adapter, not canonical codec or hash implementation.
//! Producer verification of record hashes/world identity remains with A01.
use super::{Controller, Ladder, Plane, Solid, World, V};

pub type Id = [u8; 32];
pub type Cm = [i64; 3];

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Error {
    Bounds,
    SourceMismatch,
    UnsupportedShape,
    UnknownKind,
    ResourceLimit,
    InvalidId,
}

#[derive(Clone, Copy)]
pub struct Frame {
    pub origin: Cm,
    pub horizontal_limit: i64,
    pub vertical_limit: i64,
}

impl Frame {
    fn valid_global(self, p: Cm) -> bool {
        let l = self.horizontal_limit;
        let v = self.vertical_limit;
        (1..=1_000_000_000_000).contains(&l)
            && (1..=10_000_000).contains(&v)
            && (-l..l).contains(&p[0])
            && (-v..v).contains(&p[1])
            && (-l..l).contains(&p[2])
    }

    pub fn local(self, origin: Cm, offset: Cm) -> Result<V, Error> {
        let mut p = [0.; 3];
        let mut global = [0; 3];
        for i in 0..3 {
            global[i] = origin[i].checked_add(offset[i]).ok_or(Error::Bounds)?;
            let delta = i128::from(global[i]) - i128::from(self.origin[i]);
            if delta.abs() > 1_000_000 {
                return Err(Error::Bounds);
            }
            p[i] = delta as f64 / 100.;
        }
        if !self.valid_global(global) || !self.valid_global(self.origin) {
            return Err(Error::Bounds);
        }
        Ok(V(p[0], p[1], p[2]))
    }

    pub fn global(self, p: V) -> Result<Cm, Error> {
        if !p.valid() {
            return Err(Error::Bounds);
        }
        let mut out = self.origin;
        for (i, value) in [p.0, p.1, p.2].into_iter().enumerate() {
            let cm = value * 100.;
            let floor = cm.floor();
            let base = out[i].checked_add(floor as i64).ok_or(Error::Bounds)?;
            let frac = cm - floor;
            let round_up = frac > 0.5 || (frac == 0.5 && base.rem_euclid(2) != 0);
            out[i] = base.checked_add(i64::from(round_up)).ok_or(Error::Bounds)?;
        }
        if !self.valid_global(out) || !self.valid_global(self.origin) {
            return Err(Error::Bounds);
        }
        Ok(out)
    }
}

/// Local producer-side pose fields; A01 owns canonical record encoding,
/// A08 supplies authenticated author/session/sequence and enforces 20 Hz.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct PoseSample {
    pub tick: u64,
    pub feet: Cm,
    pub yaw: i16,
    pub pitch: i16,
    pub velocity: [i32; 3],
    pub stance: u8,
}

pub fn pose(
    frame: Frame,
    player: &Controller,
    previous: V,
    elapsed_ticks: u32,
    yaw: i16,
    pitch: i16,
) -> Result<PoseSample, Error> {
    if elapsed_ticks == 0
        || !previous.valid()
        || !(-18000..18000).contains(&yaw)
        || !(-9000..=9000).contains(&pitch)
    {
        return Err(Error::Bounds);
    }
    let delta = (player.position() - previous) * (6000. / f64::from(elapsed_ticks));
    let mut velocity = [0; 3];
    for (i, v) in [delta.0, delta.1, delta.2].into_iter().enumerate() {
        let v = v.round_ties_even();
        if !(-3000.0..=3000.0).contains(&v) {
            return Err(Error::Bounds);
        }
        velocity[i] = v as i32;
    }
    Ok(PoseSample {
        tick: player.ticks(),
        feet: frame.global(player.position())?,
        yaw,
        pitch,
        velocity,
        stance: if player.climbing() {
            2
        } else if player.crouched() {
            1
        } else {
            0
        },
    })
}

#[derive(Clone, Debug)]
pub struct Collider {
    pub id: Id,
    pub component: Id,
    pub source_hash: Id,
    pub origin: Cm,
    pub shape: u8,
    pub min: Cm,
    pub max: Cm,
    pub vertices: Vec<Cm>,
}

#[derive(Clone, Debug)]
pub struct Portal {
    pub id: Id,
    pub from: Id,
    pub to: Id,
    pub min: Cm,
    pub max: Cm,
    pub kind: u8,
    pub blocked: bool,
    pub waypoints: Vec<Cm>,
}

#[derive(Clone, Debug)]
pub struct TerrainTile {
    pub chunk: [i64; 2],
    pub origin: Cm,
    pub source_hash: Id,
    pub step_cm: u32,
    pub heights: [i64; 121],
    pub material: u16,
    pub layer: u8,
    pub epoch: u32,
}

/// Input is one verified building plan plus optionally its adjacent terrain tile.
/// Never substitute missing geometry. Blocked portal solids remain producer-owned.
pub fn world(
    frame: Frame,
    plan_origin: Cm,
    plan_hash: Id,
    colliders: &[Collider],
    portals: &[Portal],
    terrain: Option<(&TerrainTile, Id)>,
) -> Result<World, Error> {
    if colliders.len() > 65_536 || portals.len() > 8192 {
        return Err(Error::ResourceLimit);
    }
    if plan_hash == [0; 32]
        || colliders.windows(2).any(|p| p[0].id >= p[1].id)
        || portals.windows(2).any(|p| p[0].id >= p[1].id)
    {
        return Err(Error::InvalidId);
    }
    let mut solids = Vec::with_capacity(colliders.len() + 200);
    let mut ladders = Vec::new();
    for c in colliders {
        if c.id == [0; 32] || c.component == [0; 32] {
            return Err(Error::InvalidId);
        }
        if c.source_hash != plan_hash || c.origin != plan_origin {
            return Err(Error::SourceMismatch);
        }
        if c.shape != 0 || !c.vertices.is_empty() {
            return Err(Error::UnsupportedShape);
        }
        let lo = frame.local(c.origin, c.min)?;
        let hi = frame.local(c.origin, c.max)?;
        if lo.0 >= hi.0 || lo.1 >= hi.1 || lo.2 >= hi.2 {
            return Err(Error::Bounds);
        }
        solids.push(Solid::aabb(lo, hi));
    }
    for p in portals {
        if p.id == [0; 32] || p.from == p.to {
            return Err(Error::InvalidId);
        }
        if !(1..=4).contains(&p.kind) {
            return Err(Error::UnknownKind);
        }
        if p.waypoints.len() > 128 || (!p.blocked && p.waypoints.is_empty()) {
            return Err(Error::Bounds);
        }
        let lo = frame.local(plan_origin, p.min)?;
        let hi = frame.local(plan_origin, p.max)?;
        if lo.0 >= hi.0 || lo.1 >= hi.1 || lo.2 >= hi.2 {
            return Err(Error::Bounds);
        }
        for &waypoint in &p.waypoints {
            frame.local(plan_origin, waypoint)?;
        }
        if !p.blocked && p.kind == 3 {
            ladders.push(Ladder { lo, hi });
        }
    }
    if let Some((tile, expected)) = terrain {
        append_terrain(frame, tile, expected, &mut solids)?;
    }
    Ok(World::new(solids, ladders))
}

pub(crate) fn append_terrain(
    frame: Frame,
    tile: &TerrainTile,
    expected: Id,
    solids: &mut Vec<Solid>,
) -> Result<(), Error> {
    if tile.source_hash != expected || expected == [0; 32] {
        return Err(Error::SourceMismatch);
    }
    if tile.step_cm != 1000
        || !matches!(tile.material, 1 | 3)
        || tile.layer > 1
        || tile.origin[1] != 0
        || tile.chunk[0].checked_mul(10_000) != Some(tile.origin[0])
        || tile.chunk[1].checked_mul(10_000) != Some(tile.origin[2])
    {
        return Err(Error::Bounds);
    }
    let mut points = Vec::with_capacity(121);
    for z in 0..11 {
        for x in 0..11 {
            points.push(frame.local(
                tile.origin,
                [x as i64 * 1000, tile.heights[z * 11 + x], z as i64 * 1000],
            )?);
        }
    }
    // C1 exact top triangles. Each extends down to a common local bottom
    // for the existing convex sweep. Expanded halfspaces are conservative
    // near triangle edges; seam traversal still needs physical validation.
    let bottom = points.iter().map(|p| p.1).fold(f64::INFINITY, f64::min) - 50.;
    for z in 0..10 {
        for x in 0..10 {
            let a = z * 11 + x;
            let b = a + 1;
            let c = a + 11;
            let d = c + 1;
            for (a, b, c) in [(a, c, b), (b, c, d)] {
                let mut solid = triangle(points[a], points[b], points[c], bottom);
                solid.material = tile.material;
                solids.push(solid);
            }
        }
    }
    Ok(())
}

fn cross(a: V, b: V) -> V {
    V(
        a.1 * b.2 - a.2 * b.1,
        a.2 * b.0 - a.0 * b.2,
        a.0 * b.1 - a.1 * b.0,
    )
}

fn triangle(a: V, b: V, c: V, bottom: f64) -> Solid {
    let lo = V(a.0.min(b.0).min(c.0), bottom, a.2.min(b.2).min(c.2));
    let hi = V(
        a.0.max(b.0).max(c.0),
        a.1.max(b.1).max(c.1),
        a.2.max(b.2).max(c.2),
    );
    let mut solid = Solid::aabb(lo, hi);
    let n = cross(b - a, c - a);
    solid.planes.push(Plane::new(n, n.dot(a)));
    for (p, q, opposite) in [(a, b, c), (b, c, a), (c, a, b)] {
        let edge = q - p;
        let mut n = V(edge.2, 0., -edge.0);
        if n.dot(opposite - p) > 0. {
            n = n * -1.;
        }
        solid.planes.push(Plane::new(n, n.dot(p)));
    }
    solid
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::Input;

    #[test]
    fn large_origin_and_flat_terrain() {
        let frame = Frame {
            origin: [-900_000_000_000, 0, 0],
            horizontal_limit: 1_000_000_000_000,
            vertical_limit: 10_000_000,
        };
        assert_eq!(
            frame.local(frame.origin, [-1, 25, 100]),
            Ok(V(-0.01, 0.25, 1.))
        );
        assert_eq!(
            frame.global(V(0.125, -0.125, 1.)),
            Ok([-899_999_999_988, -12, 100])
        );
        let odd = Frame {
            origin: [-1, 1, 1],
            ..frame
        };
        assert_eq!(odd.global(V(0.125, -0.125, 0.125)), Ok([12, -12, 14]));
        let tile = TerrainTile {
            chunk: [-90_000_000, 0],
            origin: frame.origin,
            source_hash: [2; 32],
            step_cm: 1000,
            heights: [100; 121],
            material: 1,
            layer: 0,
            epoch: 0,
        };
        let w = world(
            frame,
            frame.origin,
            [1; 32],
            &[],
            &[],
            Some((&tile, [2; 32])),
        )
        .unwrap();
        let mut c = Controller::spawn(&w, V(5., 3., 5.)).unwrap();
        for _ in 0..100 {
            assert!(c.tick(&w, Input::default()));
        }
        assert!((c.position().1 - 1.).abs() < 0.001);
        assert!(matches!(
            world(
                frame,
                frame.origin,
                [1; 32],
                &[],
                &[],
                Some((&tile, [3; 32]))
            ),
            Err(Error::SourceMismatch)
        ));
    }
}

// Isolated, opt-in A03 natural-region triangle admission. No C1 records are made.
#[cfg(feature = "dev-region-walk")]
#[path = "region_walk.rs"]
pub mod region_walk;
