//! Organic urban development candidate. No canonical record or terrain generator.
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap};
use strata_core::{domain_hash, Hash};

pub type Point = (i64, i64);
const DIR: [Point; 8] = [
    (1, 0),
    (1, 1),
    (0, 1),
    (-1, 1),
    (-1, 0),
    (-1, -1),
    (0, -1),
    (1, -1),
];
const REGION: i64 = 400_000;
const LIMIT: i64 = 1_000_000_000;
const MAX_NODES: usize = 32_768;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Ground {
    pub y_cm: i64,
    pub water: bool,
    pub flood: u16,
    pub suitability: u16,
    pub slope: u32,
}
impl Ground {
    fn dry(self) -> bool {
        !self.water && self.flood < 800
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Window {
    /// Inclusive lattice bounds in cm; both axes align to step.
    pub min: Point,
    pub max: Point,
    pub step: i64,
}
impl Window {
    fn validate(self) -> Result<(), String> {
        if self.step < 1000
            || self.step > 25_000
            || [self.min.0, self.min.1, self.max.0, self.max.1]
                .iter()
                .any(|v| v.unsigned_abs() > LIMIT as u64)
            || self.min.0 >= self.max.0
            || self.min.1 >= self.max.1
            || [self.min.0, self.min.1, self.max.0, self.max.1]
                .iter()
                .any(|v| v.rem_euclid(self.step) != 0)
            || (1 + (self.max.0 - self.min.0) / self.step)
                * (1 + (self.max.1 - self.min.1) / self.step)
                > MAX_NODES as i64
        {
            return Err("invalid or excessive organic planning window".into());
        }
        Ok(())
    }
    fn contains(self, p: Point) -> bool {
        (self.min.0..=self.max.0).contains(&p.0)
            && (self.min.1..=self.max.1).contains(&p.1)
            && p.0.rem_euclid(self.step) == 0
            && p.1.rem_euclid(self.step) == 0
    }
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Mode {
    Road,
    Rail,
}
impl Mode {
    fn grade(self) -> u64 {
        match self {
            Self::Road => 120,
            Self::Rail => 35,
        }
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Route {
    pub points: Vec<Point>,
    pub cost: u64,
    pub length_cm: u64,
    pub max_grade_permille: u64,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RailProposal {
    pub mainline: Route,
    pub west_transfer: Route,
    pub east_transfer: Route,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
struct State(Point, u8);
type Edge = (Point, Point);
fn edge(a: Point, b: Point) -> Edge {
    if a < b {
        (a, b)
    } else {
        (b, a)
    }
}
fn step(p: Point, d: Point, s: i64) -> Point {
    (p.0 + d.0 * s, p.1 + d.1 * s)
}
fn length(a: Point, b: Point) -> u64 {
    let dx = a.0.abs_diff(b.0);
    let dz = a.1.abs_diff(b.1);
    // Exact floor of Euclidean length for bounded integer coordinates.
    (dx * dx + dz * dz).isqrt()
}
fn turn(a: u8, b: u8) -> u8 {
    let d = a.abs_diff(b);
    d.min(8 - d)
}

pub struct Planner<F> {
    sample: F,
    cache: BTreeMap<Point, Ground>,
}
impl<F: FnMut(Point) -> Result<Ground, String>> Planner<F> {
    pub fn new(sample: F) -> Self {
        Self {
            sample,
            cache: BTreeMap::new(),
        }
    }
    fn ground(&mut self, p: Point) -> Result<Ground, String> {
        if let Some(&v) = self.cache.get(&p) {
            return Ok(v);
        }
        if self.cache.len() >= 2_000_000 {
            return Err("planning sample budget exhausted".into());
        }
        let v = (self.sample)(p)?;
        if v.y_cm.unsigned_abs() > 10_000_000 || v.flood > 1000 || v.suitability > 1000 {
            return Err("invalid source terrain sample".into());
        }
        self.cache.insert(p, v);
        Ok(v)
    }
    /// Sample along the actual centerline at <=10m, including diagonal corner
    /// neighbors at every segment. Full-width engineering remains A03's gate.
    fn cost(&mut self, a: Point, b: Point, mode: Mode) -> Result<Option<(u64, u64, u64)>, String> {
        let len = length(a, b);
        if len == 0 {
            return Ok(None);
        }
        let n = len.div_ceil(1000);
        let mut last = None;
        let mut risk = 0_u64;
        let mut grade = 0_u64;
        for i in 0..=n {
            let p = (
                a.0 + (b.0 - a.0) * i as i64 / n as i64,
                a.1 + (b.1 - a.1) * i as i64 / n as i64,
            );
            let g = self.ground(p)?;
            if !g.dry() {
                return Ok(None);
            }
            if let Some((q, y)) = last {
                let run = length(p, q);
                let rise = g.y_cm.abs_diff(y);
                let slope = (rise * 1000).div_ceil(run.max(1));
                if slope > mode.grade() {
                    return Ok(None);
                }
                grade = grade.max(slope);
                if p.0 != q.0
                    && p.1 != q.1
                    && (!self.ground((p.0, q.1))?.dry() || !self.ground((q.0, p.1))?.dry())
                {
                    return Ok(None);
                }
            }
            risk += u64::from(g.flood) + u64::from(1000 - g.suitability) / 2;
            last = Some((p, g.y_cm));
        }
        Ok(Some((
            len * (1000 + grade * 8 + risk / (n + 1)) / 1000,
            len,
            grade,
        )))
    }
    /// A bounded, directional Dijkstra. Rail turns >45° are rejected; even
    /// accepted rail polylines still require A03 curves/clearance/grade receipts.
    /// No wet crossing, tunnel or bridge is inferred from a missing receipt.
    pub fn route(
        &mut self,
        w: Window,
        start: Point,
        end: Point,
        mode: Mode,
        blocked: &BTreeSet<Point>,
    ) -> Result<Option<Route>, String> {
        self.route_avoiding(w, start, end, mode, blocked, &[])
    }
    fn route_avoiding(
        &mut self,
        w: Window,
        start: Point,
        end: Point,
        mode: Mode,
        blocked: &BTreeSet<Point>,
        reserved: &[Edge],
    ) -> Result<Option<Route>, String> {
        w.validate()?;
        if !w.contains(start)
            || !w.contains(end)
            || start == end
            || blocked.contains(&start)
            || blocked.contains(&end)
        {
            return Err("invalid endpoints".into());
        }
        let root = State(start, 8);
        let mut dist = BTreeMap::from([(root, 0_u64)]);
        let mut prev = BTreeMap::new();
        let mut queue = BinaryHeap::from([Reverse((0_u64, root))]);
        let mut edges = BTreeMap::new();
        let goal = loop {
            let Some(Reverse((value, state))) = queue.pop() else {
                return Ok(None);
            };
            if dist.get(&state) != Some(&value) {
                continue;
            }
            if state.0 == end {
                break state;
            }
            for (i, d) in DIR.iter().enumerate() {
                let i = i as u8;
                let b = step(state.0, *d, w.step);
                if !w.contains(b)
                    || blocked.contains(&b)
                    || reserved.iter().any(|&(c, d)| crosses(state.0, b, c, d))
                {
                    continue;
                }
                if state.1 != 8 && mode == Mode::Rail && turn(state.1, i) > 1 {
                    continue;
                }
                let k = edge(state.0, b);
                let c = if let Some(v) = edges.get(&k) {
                    *v
                } else {
                    let v = self.cost(k.0, k.1, mode)?;
                    edges.insert(k, v);
                    v
                };
                let Some((cost, len, _)) = c else { continue };
                let next = State(b, i);
                let bend = if state.1 == 8 {
                    0
                } else {
                    u64::from(turn(state.1, i)) * len / 4
                };
                let total = value + cost + bend;
                if dist.get(&next).is_none_or(|&old| total < old) {
                    dist.insert(next, total);
                    prev.insert(next, state);
                    queue.push(Reverse((total, next)));
                }
            }
        };
        let mut points = vec![goal.0];
        let mut s = goal;
        while s != root {
            s = prev[&s];
            points.push(s.0)
        }
        points.reverse();
        let mut total = 0;
        let mut max_grade = 0;
        for p in points.windows(2) {
            let (_, len, grade) = edges[&edge(p[0], p[1])].ok_or("lost route edge")?;
            total += len;
            max_grade = max_grade.max(grade);
        }
        Ok(Some(Route {
            points,
            cost: dist[&goal],
            length_cm: total,
            max_grade_permille: max_grade,
        }))
    }
    /// Search independent terminal nodes around the historical markets.
    /// No shared trunk nodes or interior segment intersections are admitted.
    /// Transfers are actual routed access proposals, not station geometry.
    pub fn rail_proposal(
        &mut self,
        w: Window,
        trunk: &Route,
    ) -> Result<Option<RailProposal>, String> {
        w.validate()?;
        if trunk.points.len() < 2 || trunk.points.iter().any(|&p| !w.contains(p)) {
            return Err("invalid source trunk".into());
        }
        let blocked = trunk.points.iter().copied().collect::<BTreeSet<_>>();
        let reserved = trunk
            .points
            .windows(2)
            .map(|p| edge(p[0], p[1]))
            .collect::<Vec<_>>();
        let start = trunk.points[0];
        let end = *trunk.points.last().unwrap();
        let mut candidates = |origin: Point| -> Result<Vec<Point>, String> {
            let mut list = Vec::new();
            for x in -2..=2 {
                for z in -2..=2 {
                    let p = step(origin, (x, z), w.step);
                    if !w.contains(p)
                        || blocked.contains(&p)
                        || p.0.div_euclid(REGION) != origin.0.div_euclid(REGION)
                    {
                        continue;
                    }
                    let g = self.ground(p)?;
                    if g.dry() && g.suitability > 100 {
                        list.push((length(origin, p), 1000 - g.suitability, p))
                    }
                }
            }
            list.sort_unstable();
            Ok(list.into_iter().take(6).map(|(_, _, p)| p).collect())
        };
        let west = candidates(start)?;
        let east = candidates(end)?;
        let mut best: Option<(u64, RailProposal)> = None;
        for a in west {
            for &b in &east {
                let Some(mainline) =
                    self.route_avoiding(w, a, b, Mode::Rail, &blocked, &reserved)?
                else {
                    continue;
                };
                let rail_edges = mainline
                    .points
                    .windows(2)
                    .map(|p| edge(p[0], p[1]))
                    .collect::<Vec<_>>();
                let nodes = mainline.points.iter().copied().collect::<BTreeSet<_>>();
                let mut west_blocked = nodes.clone();
                west_blocked.remove(&a);
                let mut east_blocked = nodes;
                east_blocked.remove(&b);
                let Some(west_transfer) =
                    self.route_avoiding(w, start, a, Mode::Road, &west_blocked, &rail_edges)?
                else {
                    continue;
                };
                let Some(east_transfer) =
                    self.route_avoiding(w, end, b, Mode::Road, &east_blocked, &rail_edges)?
                else {
                    continue;
                };
                let cost = mainline.cost + west_transfer.cost + east_transfer.cost;
                if best.as_ref().is_none_or(|(old, _)| cost < *old) {
                    best = Some((
                        cost,
                        RailProposal {
                            mainline,
                            west_transfer,
                            east_transfer,
                        },
                    ))
                }
            }
        }
        Ok(best.map(|(_, v)| v))
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Town {
    pub id: u8,
    pub anchor: Point,
    /// Demand from an explicit upstream historical economic model, not terrain density.
    pub population_targets: [u32; 7],
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Street {
    pub id: Hash,
    pub parent: Option<Hash>,
    pub born: u32,
    pub a: Point,
    pub b: Point,
    pub width_cm: i64,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Use {
    Housing,
    Workshop,
    Public,
}
impl Use {
    pub fn name(self) -> &'static str {
        match self {
            Self::Housing => "housing",
            Self::Workshop => "workshop",
            Self::Public => "public",
        }
    }
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Lot {
    pub id: Hash,
    pub street: Hash,
    pub born: u32,
    pub purpose: Use,
    /// Ordered footprint, exact integer corners; not an axis-aligned C1 ParcelPlan.
    pub corners: [Point; 4],
    pub entrance: Point,
    pub road_attachment: Point,
    pub width_cm: i64,
    pub depth_cm: i64,
    pub capacity: u32,
    pub grade_min_cm: i64,
    pub grade_max_cm: i64,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct StateFrame {
    pub epoch: u32,
    pub population_target: u32,
    pub housed: u32,
    pub housing: u32,
    pub workshop_jobs: u32,
    pub public_capacity: u32,
    pub streets: usize,
    pub lots: usize,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct District {
    pub town: Town,
    pub streets: Vec<Street>,
    pub lots: Vec<Lot>,
    pub frames: Vec<StateFrame>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RegionSummary {
    pub region: Point,
    pub street_ids: Vec<Hash>,
    pub lot_ids: Vec<Hash>,
}
type Rect = [i64; 4];
fn rect(points: &[Point], margin: i64) -> Rect {
    [
        points.iter().map(|p| p.0).min().unwrap() - margin,
        points.iter().map(|p| p.1).min().unwrap() - margin,
        points.iter().map(|p| p.0).max().unwrap() + margin,
        points.iter().map(|p| p.1).max().unwrap() + margin,
    ]
}
fn overlap(a: Rect, b: Rect) -> bool {
    a[0] < b[2] && b[0] < a[2] && a[1] < b[3] && b[1] < a[3]
}
fn key(context: &Hash, town: u8, epoch: u32, label: &str, points: &[Point]) -> Hash {
    let mut b = context.to_vec();
    b.push(town);
    b.extend_from_slice(&epoch.to_le_bytes());
    b.extend_from_slice(label.as_bytes());
    for p in points {
        b.extend_from_slice(&p.0.to_le_bytes());
        b.extend_from_slice(&p.1.to_le_bytes());
    }
    domain_hash(b"STRATA/organic-development/v1", &b)
}
struct LotRequest<'a> {
    context: &'a Hash,
    town: u8,
    purpose: Use,
    epoch: u32,
}
impl<F: FnMut(Point) -> Result<Ground, String>> Planner<F> {
    fn lot(
        &mut self,
        request: LotRequest<'_>,
        s: &Street,
        side: i64,
        roads: &[Street],
        lots: &[Lot],
    ) -> Result<Option<Lot>, String> {
        let LotRequest {
            context,
            town,
            purpose: use_kind,
            epoch,
        } = request;
        let (width, depth, capacity) = match (use_kind, epoch) {
            (Use::Housing, 1) => (1200, 1000, 12),
            (Use::Housing, 2) => (1600, 1300, 40),
            (Use::Housing, _) => (1800, 1500, 108),
            (Use::Workshop, _) => (1800, 1800, 32),
            (Use::Public, _) => (1600, 1800, 60),
        };
        let len = length(s.a, s.b) as i64;
        if len < width + 600 {
            return Ok(None);
        }
        let dx = s.b.0 - s.a.0;
        let dz = s.b.1 - s.a.1;
        let center = ((s.a.0 + s.b.0) / 2, (s.a.1 + s.b.1) / 2);
        // Integer rotation using the actual segment direction. Margin is
        // deliberately conservative for bounding-box overlap checks.
        let point = |u: i64, v: i64| {
            (
                center.0 + (dx * u - dz * v * side) / len,
                center.1 + (dz * u + dx * v * side) / len,
            )
        };
        let near = s.width_cm / 2 + 600;
        let corners = [
            point(-width / 2, near),
            point(width / 2, near),
            point(width / 2, near + depth),
            point(-width / 2, near + depth),
        ];
        let footprint = rect(&corners, 100);
        if lots
            .iter()
            .any(|l| overlap(footprint, rect(&l.corners, 100)))
            || roads
                .iter()
                .any(|r| overlap(footprint, rect(&[r.a, r.b], r.width_cm / 2 + 100)))
        {
            // An axis-aligned rectangle conservatively encloses a diagonal
            // road, so use a narrower exact separating test for road strips.
            if lots
                .iter()
                .any(|l| overlap(footprint, rect(&l.corners, 100)))
                || roads.iter().any(|r| road_hits(r, &corners))
            {
                return Ok(None);
            }
        }
        let entrance = point(0, near);
        let mut probes = corners.to_vec();
        probes.push(point(0, near + depth / 2));
        for i in 0..4 {
            let a = corners[i];
            let b = corners[(i + 1) % 4];
            probes.push(((a.0 + b.0) / 2, (a.1 + b.1) / 2));
        }
        let mut lo = i64::MAX;
        let mut hi = i64::MIN;
        for p in probes {
            let g = self.ground(p)?;
            if !g.dry() || g.suitability <= 100 || g.slope > 120 {
                return Ok(None);
            }
            lo = lo.min(g.y_cm);
            hi = hi.max(g.y_cm);
        }
        if hi - lo > 200 || self.cost(center, entrance, Mode::Road)?.is_none() {
            return Ok(None);
        }
        Ok(Some(Lot {
            id: key(context, town, epoch, "lot", &corners),
            street: s.id,
            born: epoch,
            purpose: use_kind,
            corners,
            entrance,
            road_attachment: center,
            width_cm: width,
            depth_cm: depth,
            capacity,
            grade_min_cm: lo,
            grade_max_cm: hi,
        }))
    }
    /// Chronological connected frontage growth. The first era is contour-
    /// sensitive; industrial/rail era aligns new branches to trade bearing;
    /// later infill uses existing street sides before extending the graph.
    pub fn district(
        &mut self,
        context: Hash,
        town: Town,
        w: Window,
        trade_bearing: Point,
    ) -> Result<District, String> {
        w.validate()?;
        if !w.contains(town.anchor)
            || town.population_targets[0] != 0
            || town.population_targets.iter().any(|&v| v > 20_000)
        {
            return Err("invalid town demand/window".into());
        }
        if trade_bearing == (0, 0)
            || trade_bearing.0.unsigned_abs() > 1
            || trade_bearing.1.unsigned_abs() > 1
        {
            return Err("invalid unit trade bearing".into());
        }
        let mut streets: Vec<Street> = Vec::new();
        let mut lots: Vec<Lot> = Vec::new();
        let mut nodes = BTreeMap::from([(town.anchor, None)]);
        let mut used = BTreeSet::new();
        let mut sides = BTreeSet::new();
        let mut frames = vec![];
        let mut cache = BTreeMap::new();
        for epoch in 0..=6 {
            let demand = town.population_targets[epoch as usize];
            if epoch > 0 && epoch < 6 {
                // Capacity targets come from historical inputs; preserve
                // unmet demand when suitable sites cannot be found.
                for purpose in [Use::Housing, Use::Workshop, Use::Public] {
                    let need = match purpose {
                        Use::Housing => demand,
                        Use::Workshop => {
                            if epoch >= 2 {
                                demand / 8
                            } else {
                                0
                            }
                        }
                        Use::Public => {
                            if epoch >= 3 {
                                demand / 4
                            } else {
                                0
                            }
                        }
                    };
                    while lots
                        .iter()
                        .filter(|l| l.purpose == purpose)
                        .map(|l| l.capacity)
                        .sum::<u32>()
                        < need
                        && streets.len() < 256
                    {
                        let mut placed = false;
                        for s in &streets {
                            for side in [-1, 1] {
                                if sides.contains(&(s.id, side)) {
                                    continue;
                                }
                                if let Some(l) = self.lot(
                                    LotRequest {
                                        context: &context,
                                        town: town.id,
                                        purpose,
                                        epoch,
                                    },
                                    s,
                                    side,
                                    &streets,
                                    &lots,
                                )? {
                                    sides.insert((s.id, side));
                                    lots.push(l);
                                    placed = true;
                                    break;
                                }
                            }
                            if placed {
                                break;
                            }
                        }
                        if placed {
                            continue;
                        }
                        let mut best = None;
                        for (&a, &parent) in &nodes {
                            for (i, d) in DIR.iter().enumerate() {
                                let b = step(a, *d, w.step);
                                let k = edge(a, b);
                                if !w.contains(b) || used.contains(&k) || nodes.contains_key(&b) {
                                    continue;
                                }
                                let width = if epoch <= 1 { 500 } else { 800 };
                                let temp = Street {
                                    id: [0; 32],
                                    parent,
                                    born: epoch,
                                    a,
                                    b,
                                    width_cm: width,
                                };
                                if lots.iter().any(|l| road_hits(&temp, &l.corners))
                                    || streets.iter().any(|s| crosses(s.a, s.b, a, b))
                                {
                                    continue;
                                }
                                let c = if let Some(v) = cache.get(&k) {
                                    *v
                                } else {
                                    let v = self.cost(k.0, k.1, Mode::Road)?;
                                    cache.insert(k, v);
                                    v
                                };
                                let Some((cost, len, grade)) = c else {
                                    continue;
                                };
                                let g = self.ground(b)?;
                                if g.suitability <= 100 {
                                    continue;
                                }
                                let distance = length(town.anchor, b);
                                let alignment =
                                    (d.0 * trade_bearing.0 + d.1 * trade_bearing.1).unsigned_abs();
                                let cross =
                                    (d.0 * trade_bearing.1 - d.1 * trade_bearing.0).unsigned_abs();
                                let era_penalty = if epoch == 1 {
                                    grade * 100
                                } else if epoch <= 3 {
                                    cross * 250 / (alignment + 1)
                                } else if i % 2 == 1 {
                                    150
                                } else {
                                    0
                                };
                                let score = (
                                    cost * 1000 / len
                                        + distance / 50
                                        + era_penalty
                                        + u64::from(1000 - g.suitability) * 3,
                                    a,
                                    b,
                                );
                                if best.as_ref().is_none_or(|(old, _)| score < *old) {
                                    best = Some((score, temp))
                                }
                            }
                        }
                        let Some((_, mut s)) = best else { break };
                        s.id = key(&context, town.id, epoch, "street", &[s.a, s.b]);
                        used.insert(edge(s.a, s.b));
                        nodes.insert(s.b, Some(s.id));
                        streets.push(s);
                    }
                }
            }
            let cap = |p| {
                lots.iter()
                    .filter(|l| l.purpose == p)
                    .map(|l| l.capacity)
                    .sum::<u32>()
            };
            frames.push(StateFrame {
                epoch,
                population_target: demand,
                housed: demand.min(cap(Use::Housing)),
                housing: cap(Use::Housing),
                workshop_jobs: cap(Use::Workshop),
                public_capacity: cap(Use::Public),
                streets: streets.len(),
                lots: lots.len(),
            });
        }
        Ok(District {
            town,
            streets,
            lots,
            frames,
        })
    }
}
fn cross(a: Point, b: Point, c: Point) -> i128 {
    i128::from(b.0 - a.0) * i128::from(c.1 - a.1) - i128::from(b.1 - a.1) * i128::from(c.0 - a.0)
}
fn crosses(a: Point, b: Point, c: Point, d: Point) -> bool {
    if [a, b].contains(&c) || [a, b].contains(&d) {
        return false;
    }
    let s = cross(a, b, c);
    let t = cross(a, b, d);
    let u = cross(c, d, a);
    let v = cross(c, d, b);
    s.signum() * t.signum() < 0 && u.signum() * v.signum() < 0
}
fn road_hits(s: &Street, corners: &[Point; 4]) -> bool {
    // Conservative separating axes: road tangent/normal and lot edges.
    // Axis-aligned bounding boxes alone reject valid diagonal frontage.
    let dx = s.b.0 - s.a.0;
    let dz = s.b.1 - s.a.1;
    let len = length(s.a, s.b) as i64;
    let half = s.width_cm / 2 + 100;
    let off = (-dz * half / len, dx * half / len);
    let strip = [
        (s.a.0 + off.0, s.a.1 + off.1),
        (s.b.0 + off.0, s.b.1 + off.1),
        (s.b.0 - off.0, s.b.1 - off.1),
        (s.a.0 - off.0, s.a.1 - off.1),
    ];
    for poly in [&strip, corners] {
        for i in 0..4 {
            let a = poly[i];
            let b = poly[(i + 1) % 4];
            let axis = (b.1 - a.1, a.0 - b.0);
            let range = |p: &[Point; 4]| {
                let vs = p.map(|q| {
                    i128::from(axis.0) * i128::from(q.0) + i128::from(axis.1) * i128::from(q.1)
                });
                (*vs.iter().min().unwrap(), *vs.iter().max().unwrap())
            };
            let x = range(&strip);
            let y = range(corners);
            if x.1 <= y.0 || y.1 <= x.0 {
                return false;
            }
        }
    }
    true
}
impl District {
    /// Pure projection, both adjacent regions see the same shared object ID.
    /// Only the bounded generated district is available, not infinite coverage.
    pub fn region_summary(&self, r: Point) -> RegionSummary {
        if r.0.unsigned_abs() > LIMIT as u64 / REGION as u64 + 1
            || r.1.unsigned_abs() > LIMIT as u64 / REGION as u64 + 1
        {
            return RegionSummary {
                region: r,
                street_ids: vec![],
                lot_ids: vec![],
            };
        }
        let bounds = [
            r.0 * REGION,
            r.1 * REGION,
            (r.0 + 1) * REGION,
            (r.1 + 1) * REGION,
        ];
        let mut street_ids = self
            .streets
            .iter()
            .filter(|s| overlap(bounds, rect(&[s.a, s.b], s.width_cm / 2)))
            .map(|s| s.id)
            .collect::<Vec<_>>();
        let mut lot_ids = self
            .lots
            .iter()
            .filter(|l| overlap(bounds, rect(&l.corners, 1)))
            .map(|l| l.id)
            .collect::<Vec<_>>();
        street_ids.sort_unstable();
        lot_ids.sort_unstable();
        RegionSummary {
            region: r,
            street_ids,
            lot_ids,
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    fn ground(p: Point) -> Result<Ground, String> {
        Ok(Ground {
            y_cm: p.0 / 100,
            water: false,
            flood: 0,
            suitability: 700,
            slope: 10,
        })
    }
    fn window() -> Window {
        Window {
            min: (-20000, -20000),
            max: (20000, 20000),
            step: 2500,
        }
    }
    #[test]
    fn bends_and_barriers() {
        let mut p = Planner::new(|q| {
            Ok(Ground {
                water: q.0 == 0 && q.1.abs() < 7500,
                ..ground(q)?
            })
        });
        let r = p
            .route(
                window(),
                (-15000, 0),
                (15000, 0),
                Mode::Road,
                &BTreeSet::new(),
            )
            .unwrap()
            .unwrap();
        assert!(r
            .points
            .windows(2)
            .any(|p| p[0].0 != p[1].0 && p[0].1 != p[1].1));
        assert!(r.points.iter().all(|p| p.0 != 0 || p.1.abs() >= 7500));
        assert_eq!(
            r,
            p.route(
                window(),
                (-15000, 0),
                (15000, 0),
                Mode::Road,
                &BTreeSet::new()
            )
            .unwrap()
            .unwrap()
        );
        let mut p = Planner::new(|q| {
            Ok(Ground {
                water: q.0 == 0,
                ..ground(q)?
            })
        });
        assert!(p
            .route(
                window(),
                (-15000, 0),
                (15000, 0),
                Mode::Road,
                &BTreeSet::new()
            )
            .unwrap()
            .is_none());
    }
    #[test]
    fn chronological_frontage() {
        let t = Town {
            id: 0,
            anchor: (0, 0),
            population_targets: [0, 24, 80, 180, 260, 400, 80],
        };
        let a = Planner::new(ground)
            .district([1; 32], t, window(), (1, 1))
            .unwrap();
        assert_eq!(
            a,
            Planner::new(ground)
                .district([1; 32], t, window(), (1, 1))
                .unwrap()
        );
        assert!(a.lots.len() > 5 && a.frames[5].housing >= a.frames[1].housing);
        assert!(a.lots.iter().any(|l| l.born == 1));
        for l in &a.lots {
            let s = a.streets.iter().find(|s| s.id == l.street).unwrap();
            assert!(s.born <= l.born);
            assert!(a.streets.iter().all(|s| !road_hits(s, &l.corners)));
        }
        for (i, l) in a.lots.iter().enumerate() {
            assert!(a.lots[i + 1..]
                .iter()
                .all(|r| !overlap(rect(&l.corners, 100), rect(&r.corners, 100))))
        }
        let west = a.region_summary((-1, 0));
        let east = a.region_summary((0, 0));
        assert_eq!(east, a.region_summary((0, 0)));
        assert_eq!(west, a.region_summary((-1, 0)));
    }
    #[test]
    fn rejects_bad_input() {
        let mut p = Planner::new(ground);
        let mut w = window();
        w.step = 0;
        assert!(p
            .route(w, (0, 0), (2500, 0), Mode::Rail, &BTreeSet::new())
            .is_err());
    }
}
