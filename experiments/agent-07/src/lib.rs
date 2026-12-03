//! Experimental local-space character physics, not canonical world state.
use std::ops::{Add, Mul, Sub};

pub mod bridge;
pub mod c1;
mod index;
pub mod scene;
pub mod successor_prism;
#[cfg(feature = "dev-hillside-cut")]
pub mod successor_cut;
#[cfg(target_arch = "wasm32")]
mod wasm;
#[cfg(target_arch = "wasm32")]
mod wasm_scene;

pub const DT: f64 = 1.0 / 60.0;
const EPS: f64 = 1e-8;
const SKIN: f64 = 0.0001;
const RADIUS: f64 = 0.30;
const STAND: f64 = 1.75;
const CROUCH: f64 = 1.10;
const STEP: f64 = 0.32;
const WALKABLE: f64 = std::f64::consts::FRAC_1_SQRT_2; // cos(45 degrees)
const SNAP: f64 = 0.12;

#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct V(pub f64, pub f64, pub f64);
impl Add for V {
    type Output = Self;
    fn add(self, b: Self) -> Self {
        Self(self.0 + b.0, self.1 + b.1, self.2 + b.2)
    }
}
impl Sub for V {
    type Output = Self;
    fn sub(self, b: Self) -> Self {
        Self(self.0 - b.0, self.1 - b.1, self.2 - b.2)
    }
}
impl Mul<f64> for V {
    type Output = Self;
    fn mul(self, s: f64) -> Self {
        Self(self.0 * s, self.1 * s, self.2 * s)
    }
}
impl V {
    fn dot(self, b: Self) -> f64 {
        self.0 * b.0 + self.1 * b.1 + self.2 * b.2
    }
    fn len(self) -> f64 {
        self.dot(self).sqrt()
    }
    fn horizontal(self) -> Self {
        Self(self.0, 0.0, self.2)
    }
    fn valid(self) -> bool {
        [self.0, self.1, self.2]
            .iter()
            .all(|v| v.is_finite() && v.abs() <= 10000.0)
    }
}

#[derive(Clone, Copy, Debug)]
struct Plane {
    n: V,
    d: f64,
}
impl Plane {
    fn new(n: V, d: f64) -> Self {
        let l = n.len();
        Self {
            n: n * (1.0 / l),
            d: d / l,
        }
    }
    // Minkowski expansion for a feet-anchored AABB. Conservative for
    // non-axis-aligned convex polyhedra (missing edge-generated planes).
    fn expanded(self, h: f64) -> f64 {
        self.d + RADIUS * (self.n.0.abs() + self.n.2.abs()) + h * (-self.n.1).max(0.0)
    }
}
#[derive(Clone, Debug)]
struct Solid {
    planes: Vec<Plane>,
    material: u16,
    lo: V,
    hi: V,
}
impl Solid {
    fn aabb(lo: V, hi: V) -> Self {
        Self {
            lo,
            hi,
            material: 0,
            planes: vec![
                Plane::new(V(1., 0., 0.), hi.0),
                Plane::new(V(-1., 0., 0.), -lo.0),
                Plane::new(V(0., 1., 0.), hi.1),
                Plane::new(V(0., -1., 0.), -lo.1),
                Plane::new(V(0., 0., 1.), hi.2),
                Plane::new(V(0., 0., -1.), -lo.2),
            ],
        }
    }
    fn ramp(x0: f64, x1: f64, z0: f64, z1: f64, base: f64, rise: f64) -> Self {
        let slope = rise / (x1 - x0);
        let mut s = Self::aabb(V(x0, -0.5, z0), V(x1, base + rise, z1));
        s.planes
            .push(Plane::new(V(-slope, 1., 0.), base - slope * x0));
        s
    }
    fn contains(&self, p: V, h: f64) -> bool {
        self.planes
            .iter()
            .all(|q| q.n.dot(p) - q.expanded(h) < -EPS)
    }
    // Clip the whole movement segment against expanded halfspaces.
    // Parallel motion on a boundary is tangential, not an entering hit.
    fn sweep(&self, p: V, d: V, h: f64) -> Option<Hit> {
        let mut enter = f64::NEG_INFINITY;
        let mut leave = f64::INFINITY;
        let mut normal = V::default();
        for q in &self.planes {
            let distance = q.n.dot(p) - q.expanded(h);
            let speed = q.n.dot(d);
            if speed.abs() <= EPS {
                if distance >= -EPS {
                    return None;
                }
                continue;
            }
            let t = -distance / speed;
            if speed < 0.0 {
                if t > enter {
                    enter = t;
                    normal = q.n;
                }
            } else {
                if distance >= -EPS {
                    return None;
                }
                leave = leave.min(t);
            }
            if enter >= leave {
                return None;
            }
        }
        if (-EPS..=1.0).contains(&enter) && leave > enter.max(0.0) + EPS {
            Some(Hit {
                t: enter.max(0.0),
                n: normal,
                material: self.material,
            })
        } else {
            None
        }
    }
}
#[derive(Clone, Copy, Debug)]
struct Hit {
    t: f64,
    n: V,
    material: u16,
}

#[derive(Clone, Copy, Debug)]
struct Ladder {
    lo: V,
    hi: V,
}
impl Ladder {
    fn contains(self, p: V) -> bool {
        p.0 >= self.lo.0
            && p.0 <= self.hi.0
            && p.1 >= self.lo.1
            && p.1 <= self.hi.1
            && p.2 >= self.lo.2
            && p.2 <= self.hi.2
    }
}

#[derive(Clone, Debug)]
pub struct World {
    solids: Vec<Solid>,
    ladders: Vec<Ladder>,
    index: index::Grid,
    fall_limit: f64,
}
impl World {
    fn new(solids: Vec<Solid>, ladders: Vec<Ladder>) -> Self {
        let index = index::Grid::new(&solids);
        let fall_limit = solids.iter().map(|s| s.lo.1).fold(f64::INFINITY, f64::min) - 5.;
        Self {
            solids,
            ladders,
            index,
            fall_limit,
        }
    }

    /// Local diagnostic adapter. Geometry must already be in Y-up meters.
    pub fn from_local_boxes(boxes: &[(V, V)]) -> Option<Self> {
        if boxes.len() > 65_536 {
            return None;
        }
        let mut solids = Vec::with_capacity(boxes.len());
        for &(lo, hi) in boxes {
            if !lo.valid() || !hi.valid() || lo.0 >= hi.0 || lo.1 >= hi.1 || lo.2 >= hi.2 {
                return None;
            }
            solids.push(Solid::aabb(lo, hi));
        }
        Some(Self::new(solids, vec![]))
    }
    /// Hand-authored semantic fixtures only. Door is a gap between jambs;
    /// stairs, corridor, ceiling and ramp are actual collider geometry.
    pub fn fixture() -> Self {
        let mut solids = vec![
            Solid::aabb(V(-20., -2., -10.), V(20., 0., 10.)),
            Solid::aabb(V(-3.1, 0., -4.), V(-2.9, 3., -0.65)),
            Solid::aabb(V(-3.1, 0., 0.65), V(-2.9, 3., 4.)),
            Solid::aabb(V(-3.1, 2.2, -0.65), V(-2.9, 3., 0.65)),
            Solid::aabb(V(-2.9, 0., -1.6), V(3.5, 2.8, -1.4)),
            Solid::aabb(V(-2.9, 0., 1.4), V(3.5, 2.8, 1.6)),
            Solid::aabb(V(1.8, 0., -1.4), V(3.5, 0.6, 1.4)),
            Solid::ramp(3.5, 5.5, -1.4, 1.4, 0.6, 0.8),
            Solid::aabb(V(5.5, 0., -1.4), V(10., 1.4, 1.4)),
            Solid::aabb(V(6.5, 2.65, -1.4), V(8., 3., 1.4)),
            // Ladder landing. Climb beside the slab, then move onto it.
            Solid::aabb(V(11., 2.8, -1.4), V(13., 3.0, 1.4)),
        ];
        for i in 0..3 {
            let x = i as f64 * 0.6;
            solids.push(Solid::aabb(
                V(x, 0., -1.4),
                V(x + 0.6, (i + 1) as f64 * 0.2, 1.4),
            ));
        }
        Self::new(
            solids,
            vec![Ladder {
                lo: V(9.1, 1.39, -0.5),
                hi: V(10.65, 3.8, 0.5),
            }],
        )
    }
    fn free(&self, p: V, h: f64) -> bool {
        p.valid()
            && !self
                .index
                .candidates(p, V::default(), h, self.solids.len())
                .into_iter()
                .any(|i| self.solids[i].contains(p, h))
    }
    fn cast(&self, p: V, d: V, h: f64) -> Option<Hit> {
        self.index
            .candidates(p, d, h, self.solids.len())
            .into_iter()
            .filter_map(|i| self.solids[i].sweep(p, d, h))
            .min_by(|a, b| a.t.total_cmp(&b.t))
    }
    fn slide(&self, mut p: V, mut d: V, h: f64) -> (V, bool, bool) {
        let mut floor = false;
        let mut ceiling = false;
        // Bound contact iterations; discard unresolved remainder, never tunnel.
        for _ in 0..6 {
            if d.len() <= EPS {
                break;
            }
            match self.cast(p, d, h) {
                None => {
                    let next = p + d;
                    if self.free(next, h) {
                        p = next;
                    }
                    break;
                }
                Some(hit) => {
                    let next = p + d * hit.t + hit.n * SKIN;
                    if !self.free(next, h) {
                        break;
                    }
                    p = next;
                    floor |= hit.n.1 >= WALKABLE;
                    ceiling |= hit.n.1 < -0.5;
                    d = d * (1.0 - hit.t);
                    let into = d.dot(hit.n);
                    if into < 0.0 {
                        d = d - hit.n * into;
                    }
                    // Do not turn horizontal input into upward motion on
                    // steep non-walkable faces.
                    if hit.n.1 > EPS && hit.n.1 < WALKABLE && d.1 > 0.0 {
                        d = V(d.0, 0., d.2);
                    }
                }
            }
        }
        (p, floor, ceiling)
    }
    fn land(&self, p: V, h: f64, dist: f64) -> Option<V> {
        let d = V(0., -dist, 0.);
        let hit = self.cast(p, d, h)?;
        if hit.n.1 < WALKABLE {
            return None;
        }
        let q = p + d * hit.t + V(0., SKIN, 0.);
        self.free(q, h).then_some(q)
    }
    fn safe_spawn(&self, anchor: V, h: f64) -> Option<V> {
        if !anchor.valid() {
            return None;
        }
        // Stable bounded search; no arbitrary teleport or world scan.
        for dy in [0., 0.5, 1., 2., 4.] {
            for ring in 0_i32..=4 {
                for x in -ring..=ring {
                    for z in -ring..=ring {
                        if x.abs().max(z.abs()) != ring {
                            continue;
                        }
                        let p = anchor + V(x as f64 * 0.5, dy, z as f64 * 0.5);
                        if self.free(p, h) {
                            if let Some(q) = self.land(p, h, 5.) {
                                return Some(q);
                            }
                        }
                    }
                }
            }
        }
        None
    }
    // Apply the existing 0.5 m admission policy to the *landed* feet, not
    // to the search position. Try the anchor column at every existing height
    // before considering lateral candidates. SKIN remains part of distance.
    fn safe_spawn_near(&self, anchor: V, h: f64) -> Option<V> {
        if !anchor.valid() {
            return None;
        }
        for ring in 0_i32..=1 {
            for dy in [0., 0.5, 1., 2., 4.] {
                for x in -ring..=ring {
                    for z in -ring..=ring {
                        if x.abs().max(z.abs()) != ring {
                            continue;
                        }
                        let p = anchor + V(x as f64 * 0.5, dy, z as f64 * 0.5);
                        if self.free(p, h) {
                            if let Some(q) = self.land(p, h, 5.) {
                                if (q - anchor).len() <= 0.5 {
                                    return Some(q);
                                }
                            }
                        }
                    }
                }
            }
        }
        None
    }
}

#[derive(Clone, Copy, Debug, Default)]
pub struct Input {
    pub x: f64,
    pub z: f64,
    pub sprint: bool,
    pub crouch: bool,
    pub climb: f64,
    pub jump: bool,
}
fn axis(v: f64) -> f64 {
    if v.is_finite() {
        v.clamp(-1., 1.)
    } else {
        0.
    }
}

#[derive(Clone, Debug)]
pub struct Controller {
    pos: V,
    vy: f64,
    height: f64,
    grounded: bool,
    last_safe: V,
    anchor: V,
    clock: u64,
    ticks: u64,
    jump_held: bool,
    climbing: bool,
    recovery_count: u64,
}
impl Controller {
    pub fn spawn(world: &World, anchor: V) -> Option<Self> {
        let pos = world.safe_spawn(anchor, STAND)?;
        Some(Self::at_spawn(anchor, pos))
    }

    // Only scene admission uses the strict road-anchor budget. Legacy spawn
    // and recovery retain their original search and ordering.
    fn spawn_near(world: &World, anchor: V) -> Option<Self> {
        let pos = world.safe_spawn_near(anchor, STAND)?;
        Some(Self::at_spawn(anchor, pos))
    }

    fn at_spawn(anchor: V, pos: V) -> Self {
        Self {
            pos,
            vy: 0.,
            height: STAND,
            grounded: true,
            last_safe: pos,
            anchor,
            clock: 0,
            ticks: 0,
            jump_held: false,
            climbing: false,
            recovery_count: 0,
        }
    }
    pub fn position(&self) -> V {
        self.pos
    }
    pub fn grounded(&self) -> bool {
        self.grounded
    }
    pub fn crouched(&self) -> bool {
        self.height == CROUCH
    }
    pub fn climbing(&self) -> bool {
        self.climbing
    }
    pub fn recovery_count(&self) -> u64 {
        self.recovery_count
    }
    /// Supporting surface material, or 0 if airborne/unknown.
    pub fn contact_material(&self, world: &World) -> u16 {
        if !self.grounded {
            return 0;
        }
        world
            .cast(self.pos, V(0., -SNAP, 0.), self.height)
            .filter(|hit| hit.n.1 >= WALKABLE)
            .map_or(0, |hit| hit.material)
    }
    pub fn ticks(&self) -> u64 {
        self.ticks
    }
    pub fn eye(&self) -> V {
        self.pos + V(0., self.height - 0.12, 0.)
    }
    pub fn recover(&mut self, world: &World) -> bool {
        let h = self.height;
        if let Some(p) = world
            .safe_spawn(self.last_safe, h)
            .or_else(|| world.safe_spawn(self.anchor, h))
        {
            self.pos = p;
            self.vy = 0.;
            self.climbing = false;
            self.grounded = true;
            self.last_safe = p;
            self.clock = 0;
            self.recovery_count = self.recovery_count.saturating_add(1);
            true
        } else {
            false
        }
    }
    /// Integer nanosecond accumulator, scaled by 60 for exact tick count.
    /// Drop elapsed time over 250 ms and all background/unfocused time.
    /// Caller must clear latched input on blur/pointer lock loss.
    pub fn advance(&mut self, world: &World, elapsed_ns: u64, input: Input, focused: bool) -> bool {
        self.advance_observed(world, elapsed_ns, input, focused, |_| {})
    }

    pub fn advance_observed(
        &mut self,
        world: &World,
        elapsed_ns: u64,
        input: Input,
        focused: bool,
        mut observe: impl FnMut(&Self),
    ) -> bool {
        if !focused {
            self.clock = 0;
            self.jump_held = false;
            return true;
        }
        self.clock += elapsed_ns.min(250_000_000) * 60;
        while self.clock >= 1_000_000_000 {
            self.clock -= 1_000_000_000;
            if !self.tick(world, input) {
                self.clock = 0;
                return false;
            }
            observe(self);
        }
        true
    }
    pub fn tick(&mut self, world: &World, input: Input) -> bool {
        if (!world.free(self.pos, self.height) || self.pos.1 < world.fall_limit)
            && !self.recover(world)
        {
            return false;
        }
        if input.crouch {
            self.height = CROUCH;
        } else if world.free(self.pos, STAND) {
            self.height = STAND;
        }
        let mut wish = V(axis(input.x), 0., axis(input.z));
        let len = wish.len();
        if len > 1. {
            wish = wish * (1. / len);
        }
        let speed = if self.crouched() {
            2.
        } else if input.sprint {
            6.
        } else {
            3.5
        };
        let planar = wish * (speed * DT);
        let climb = axis(input.climb);
        let climbing = climb.abs() > EPS && world.ladders.iter().any(|l| l.contains(self.pos));
        let jumping = input.jump && !self.jump_held && self.grounded && !self.crouched();
        self.jump_held = input.jump;
        if climbing {
            self.vy = climb * 2.5;
        } else if jumping {
            self.vy = 4.5;
            self.grounded = false;
        } else {
            self.vy = (self.vy - 9.81 * DT).max(-30.);
        }
        let start = self.pos;
        let (mut pos, mut floor, ceiling) =
            world.slide(start, planar + V(0., self.vy * DT, 0.), self.height);
        // Only grounded characters may step up; compare actual progress.
        let progress = |p: V| (p - start).horizontal().dot(wish);
        if self.grounded
            && !climbing
            && len > EPS
            && progress(pos) + SKIN < progress(start + planar)
        {
            let up = V(0., STEP, 0.);
            let raised = start + up;
            if world.cast(start, up, self.height).is_none() && world.free(raised, self.height) {
                let (across, _, _) = world.slide(raised, planar, self.height);
                if let Some(landing) = world.land(across, self.height, STEP + SNAP) {
                    if progress(landing) > progress(pos) + SKIN && landing.1 >= start.1 - SNAP {
                        pos = landing;
                        floor = true;
                    }
                }
            }
        }
        if !climbing && self.vy <= 0. && (self.grounded || floor) {
            if let Some(q) = world.land(pos, self.height, SNAP) {
                pos = q;
                floor = true;
            }
        }
        self.pos = pos;
        self.climbing = climbing;
        self.grounded = floor && !climbing;
        if self.grounded || (ceiling && self.vy > 0.) {
            self.vy = 0.;
        }
        if self.grounded && world.free(pos, self.height) {
            self.last_safe = pos;
        }
        self.ticks = self.ticks.saturating_add(1);
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn ground() -> Solid {
        Solid::aabb(V(-30., -2., -30.), V(30., 0., 30.))
    }
    fn world(extra: Vec<Solid>) -> World {
        let mut solids = vec![ground()];
        solids.extend(extra);
        World::new(solids, vec![])
    }
    fn spawn(w: &World, p: V) -> Controller {
        Controller::spawn(w, p).unwrap()
    }
    fn forward() -> Input {
        Input {
            x: 1.,
            ..Input::default()
        }
    }
    #[test]
    fn jump_rising_edge_and_sprint() {
        let w = world(vec![]);
        let mut c = spawn(&w, V(-5., 1., 0.));
        let input = Input {
            x: 1.,
            sprint: true,
            jump: true,
            ..Input::default()
        };
        let mut max_y = 0.0_f64;
        for _ in 0..120 {
            assert!(c.tick(&w, input));
            max_y = max_y.max(c.pos.1);
        }
        assert!((0.9..1.2).contains(&max_y));
        assert!(c.grounded());
        assert!((c.pos.0 - 7.).abs() < 0.01);
    }
    #[test]
    fn indexed_cast_matches_full_scan() {
        let solids = (0..1000)
            .map(|i| {
                let x = f64::from(i % 50) * 4. - 100.;
                let z = f64::from(i / 50) * 4. - 40.;
                Solid::aabb(V(x, 0., z), V(x + 1., 3., z + 1.))
            })
            .collect();
        let w = World::new(solids, vec![]);
        for i in 0..100 {
            let p = V(f64::from(i) - 60., 0.5, -42.);
            let d = V(0., 0., 5.);
            let brute = w
                .solids
                .iter()
                .filter_map(|s| s.sweep(p, d, STAND))
                .min_by(|a, b| a.t.total_cmp(&b.t));
            let actual = w.cast(p, d, STAND);
            assert_eq!(brute.map(|h| (h.t, h.n)), actual.map(|h| (h.t, h.n)));
            assert!(w.index.candidates(p, d, STAND, 1000).len() < 20);
        }
    }
    #[test]
    fn swept_thin_wall_property_negative_coords() {
        for i in 1..=128 {
            let x = -(i as f64) * 0.03;
            let w = world(vec![Solid::aabb(V(x, 0., -4.), V(x + 0.001, 4., 4.))]);
            let (p, _, _) = w.slide(V(x - 2., SKIN, 0.), V(i as f64 * 10., 0., 0.), STAND);
            assert!(p.0 <= x - RADIUS && p.0 > x - 2.);
            assert!(w.free(p, STAND));
        }
    }
    #[test]
    fn swept_floor_and_gravity() {
        let w = world(vec![]);
        let (p, f, _) = w.slide(V(-2., 10., -1.), V(0., -100., 0.), STAND);
        assert!(f && p.1 >= 0. && p.1 < 0.001);
        let mut c = spawn(&w, V(-2., 1., -1.));
        for _ in 0..600 {
            assert!(c.tick(&w, Input::default()));
        }
        assert!(c.grounded() && c.position().1.abs() < 0.001);
        c.pos.1 = 4.;
        c.grounded = false;
        for _ in 0..180 {
            c.tick(&w, Input::default());
        }
        assert!(c.grounded() && c.pos.1.abs() < 0.001);
    }
    #[test]
    fn step_and_tall_obstacle() {
        let w = world(vec![
            Solid::aabb(V(0., 0., -2.), V(1., 0.2, 2.)),
            Solid::aabb(V(1., 0., -2.), V(2., 0.4, 2.)),
            Solid::aabb(V(2., 0., -2.), V(3., 1.5, 2.)),
        ]);
        let mut c = spawn(&w, V(-1., 1., 0.));
        for _ in 0..120 {
            c.tick(&w, forward());
        }
        assert!(c.pos.0 > 1.2 && c.pos.0 <= 2. - RADIUS + EPS);
        assert!((c.pos.1 - 0.4).abs() < 0.002 && c.grounded);
    }
    #[test]
    fn slope_walk_and_steep_reject() {
        let w = world(vec![Solid::ramp(0., 4., -2., 2., 0., 1.)]);
        let mut c = spawn(&w, V(-1., 1., 0.));
        for _ in 0..60 {
            c.tick(&w, forward());
        }
        assert!(c.pos.0 > 1. && c.pos.1 > 0.3 && c.pos.1 < 1.1);
        let steep = world(vec![Solid::ramp(0., 1., -2., 2., 0., 3.)]);
        let mut d = spawn(&steep, V(-1., 1., 0.));
        for _ in 0..90 {
            d.tick(&steep, forward());
        }
        assert!(d.pos.1 < 0.35);
    }
    #[test]
    fn cannot_stand_under_ceiling() {
        let w = world(vec![Solid::aabb(V(0., 1.3, -2.), V(3., 2., 2.))]);
        let mut c = spawn(&w, V(-1., 1., 0.));
        for _ in 0..60 {
            c.tick(
                &w,
                Input {
                    crouch: true,
                    ..forward()
                },
            );
        }
        assert!(c.pos.0 > 0.5 && c.crouched());
        c.tick(&w, Input::default());
        assert!(c.crouched() && w.free(c.pos, c.height));
        for _ in 0..100 {
            c.tick(&w, forward());
        }
        assert!(c.pos.0 > 3.3 && !c.crouched());
    }
    #[test]
    fn ladder_and_release() {
        let mut w = world(vec![]);
        w.ladders.push(Ladder {
            lo: V(-1., 0., -1.),
            hi: V(1., 4., 1.),
        });
        let mut c = spawn(&w, V(0., 1., 0.));
        for _ in 0..60 {
            c.tick(
                &w,
                Input {
                    climb: 1.,
                    ..Input::default()
                },
            );
        }
        assert!((c.pos.1 - 2.5).abs() < 0.002 && !c.grounded());
        for _ in 0..180 {
            c.tick(&w, Input::default());
        }
        assert!(c.grounded() && c.pos.1 < 0.002);
    }
    #[test]
    fn fixed_step_and_focus_loss() {
        let w = world(vec![]);
        let mut a = spawn(&w, V(-5., 1., 0.));
        let mut b = a.clone();
        for _ in 0..100 {
            a.advance(&w, 10_000_000, forward(), true);
        }
        for _ in 0..50 {
            b.advance(&w, 20_000_000, forward(), true);
        }
        assert_eq!(a.ticks(), 60);
        assert_eq!(a.pos, b.pos);
        let before = a.pos;
        a.advance(&w, 100_000_000_000, forward(), false);
        assert_eq!(a.pos, before);
        assert_eq!(a.ticks(), 60);
        a.advance(&w, 17_000_000, Input::default(), true);
        assert_eq!(a.ticks(), 61);
        assert_eq!(a.pos, before);
    }
    #[test]
    fn spawn_and_recover_and_invalid_input() {
        let w = world(vec![Solid::aabb(V(-0.2, 0., -0.2), V(0.2, 3., 0.2))]);
        let mut c = spawn(&w, V(0., 0., 0.));
        assert!(w.free(c.pos, STAND) && c.grounded());
        let safe = c.pos;
        c.pos = V(0., 1., 0.);
        assert!(c.tick(
            &w,
            Input {
                x: f64::NAN,
                z: f64::INFINITY,
                ..Input::default()
            }
        ));
        assert!(w.free(c.pos, STAND) && (c.pos - safe).len() < 0.002);
        assert!(Controller::spawn(&w, V(f64::NAN, 0., 0.)).is_none());
        assert!(Controller::spawn(&w, V(9000., 0., 9000.)).is_none());
    }
    #[test]
    fn bounded_scene_spawn_prefers_anchor_and_keeps_skin_in_budget() {
        let w = World::from_local_boxes(&[
            (V(-10., -1., -10.), V(10., 0., 10.)),
            (V(-0.2, 0., -0.2), V(0.2, 0.1, 0.2)),
        ])
        .unwrap();
        let c = Controller::spawn_near(&w, V(0., 0., 0.)).unwrap();
        assert_eq!(c.position().0, 0.);
        assert_eq!(c.position().2, 0.);
        assert!((c.position().1 - 0.1001).abs() < EPS);
        assert!(w.free(c.position(), STAND));
        assert_eq!(c.recovery_count(), 0);
        let high = World::from_local_boxes(&[(V(-10., -1., -10.), V(10., 0.5, 10.))]).unwrap();
        assert!(Controller::spawn_near(&high, V(0., 0., 0.)).is_none());
    }

    #[test]
    fn fixture_door_and_jamb() {
        let w = World::fixture();
        let mut c = spawn(&w, V(-5., 1., 0.));
        for _ in 0..65 {
            c.tick(&w, forward());
        }
        assert!(c.pos.0 > -2. && w.free(c.pos, c.height));
        let mut d = spawn(&w, V(-5., 1., 2.));
        for _ in 0..100 {
            d.tick(&w, forward());
        }
        assert!(d.pos.0 <= -3.1 - RADIUS + EPS);
    }
}

#[cfg(feature="dev-west-edge")]
pub mod successor_west_edge;
