//! Successor urban growth. These are development plan IDs, NOT C1 record IDs.
//! Natural terrain is supplied by A03; this module never generates terrain.
use std::collections::{BTreeMap, BTreeSet};
use strata_core::{domain_hash, Hash};

pub type Point = (i64, i64);
pub type Position = [i64; 3];
const BLOCK: i64 = 10_000;
const HALF_LOT: i64 = 1_200;
const MAX_RADIUS: i64 = 8;
const MAX_LOTS: usize = 256;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Ground {
    pub y: i64,
    pub water: bool,
    pub slope: u32,
    pub flood: u16,
    pub suitability: u16,
}
impl Ground {
    fn suitable(self) -> bool {
        !self.water && self.flood < 800 && self.slope <= 120 && self.suitability > 100
    }
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TownSeed {
    pub town: u8,
    pub origin: Point,
    pub catchment: u32,
    pub ore: u32,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Input {
    pub source_world: Hash,
    pub towns: [TownSeed; 2],
    pub trunk: Vec<Point>,
    pub rail: Vec<Point>,
}
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub enum Use {
    Cottage,
    Worker,
    Panel,
    Workshop,
    School,
    Clinic,
    Heat,
    Substation,
}
impl Use {
    pub fn name(self) -> &'static str {
        match self {
            Self::Cottage => "cottage",
            Self::Worker => "worker-housing",
            Self::Panel => "panel-nine",
            Self::Workshop => "workshop",
            Self::School => "school",
            Self::Clinic => "clinic",
            Self::Heat => "heating",
            Self::Substation => "substation",
        }
    }
    pub fn housing(self) -> u32 {
        match self {
            Self::Cottage => 12,
            Self::Worker => 40,
            Self::Panel => 108,
            _ => 0,
        }
    }
    pub fn jobs(self) -> u32 {
        match self {
            Self::Workshop => 32,
            Self::School => 12,
            Self::Clinic => 10,
            Self::Heat | Self::Substation => 6,
            _ => 0,
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Event {
    pub id: Hash,
    pub town: u8,
    pub epoch: u32,
    pub stage: u8,
    pub kind: &'static str,
    pub subject: Hash,
    pub predecessors: Vec<Hash>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Street {
    pub id: Hash,
    pub event: Hash,
    pub born: u32,
    pub a: Point,
    pub b: Point,
    pub samples: Vec<Position>,
    pub rail_intersection: bool,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Block {
    pub id: Hash,
    pub event: Hash,
    pub born: u32,
    pub corner: Point,
    pub streets: [Hash; 4],
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Lot {
    pub id: Hash,
    pub building: Hash,
    pub event: Hash,
    pub block: Hash,
    pub street: Hash,
    pub use_kind: Use,
    pub born: u32,
    pub renovated: u32,
    pub bounds: [i64; 4],
    pub entrance: Position,
    pub approach: Vec<Position>,
    pub pad_relief_cm: u32,
    pub occupancy: u32,
    pub maintenance: u16,
    pub abandoned: bool,
}
#[derive(Clone, Debug, Default, PartialEq, Eq)]
pub struct Metrics {
    pub target_population: u32,
    pub population: u32,
    pub housing: u32,
    pub jobs: u32,
    pub workshop_jobs: u32,
    pub mined: u32,
    pub ore_remaining: u32,
    pub migration: i32,
    pub unmet_housing: u32,
    pub unmet_workshop_jobs: u32,
    pub rejected_blocks: u32,
    pub rejected_lots: u32,
    pub infill: u32,
    pub expansion: u32,
    pub replacements: u32,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct TownFrame {
    pub town: u8,
    pub origin: Point,
    pub blocks: Vec<Block>,
    pub streets: Vec<Street>,
    pub lots: Vec<Lot>,
    pub metrics: Metrics,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Frame {
    pub epoch: u32,
    pub towns: Vec<TownFrame>,
}
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct City {
    pub source_world: Hash,
    pub frames: Vec<Frame>,
    pub events: Vec<Event>,
}

fn add(a: Point, b: Point) -> Point {
    (a.0 + b.0, a.1 + b.1)
}
fn key(world: &Hash, town: u8, label: &str, p: Point, revision: u32) -> Hash {
    let mut bytes = world.to_vec();
    bytes.push(town);
    bytes.extend_from_slice(&p.0.to_le_bytes());
    bytes.extend_from_slice(&p.1.to_le_bytes());
    bytes.extend_from_slice(&revision.to_le_bytes());
    bytes.extend_from_slice(label.as_bytes());
    domain_hash(b"STRATA/urban-development/v1", &bytes)
}
fn event(
    events: &mut Vec<Event>,
    town: u8,
    epoch: u32,
    stage: u8,
    kind: &'static str,
    subject: Hash,
    mut predecessors: Vec<Hash>,
) -> Hash {
    predecessors.sort_unstable();
    predecessors.dedup();
    let mut bytes = subject.to_vec();
    bytes.extend_from_slice(&epoch.to_le_bytes());
    bytes.extend_from_slice(kind.as_bytes());
    let id = domain_hash(b"STRATA/urban-development/event/v1", &bytes);
    events.push(Event {
        id,
        town,
        epoch,
        stage,
        kind,
        subject,
        predecessors,
    });
    id
}
fn ordered(a: Point, b: Point) -> (Point, Point) {
    if a < b {
        (a, b)
    } else {
        (b, a)
    }
}
fn perimeter(p: Point) -> [(Point, Point); 4] {
    let a = p;
    let b = add(p, (BLOCK, 0));
    let c = add(p, (0, BLOCK));
    let d = add(p, (BLOCK, BLOCK));
    [ordered(a, b), ordered(b, d), ordered(c, d), ordered(a, c)]
}
fn segment_distance(p: Point, a: Point, b: Point) -> i64 {
    let (xmin, xmax) = (a.0.min(b.0), a.0.max(b.0));
    let (zmin, zmax) = (a.1.min(b.1), a.1.max(b.1));
    (xmin - p.0).max(0).max(p.0 - xmax) + (zmin - p.1).max(0).max(p.1 - zmax)
}
fn on_route(p: Point, route: &[Point]) -> bool {
    route
        .windows(2)
        .any(|s| segment_distance(p, s[0], s[1]) == 0)
}
fn line(
    a: Point,
    b: Point,
    step: i64,
    sample: &mut impl FnMut(Point) -> Result<Ground, String>,
) -> Result<Option<Vec<Position>>, String> {
    let distance = (a.0 - b.0).abs() + (a.1 - b.1).abs();
    if distance == 0 || (a.0 != b.0 && a.1 != b.1) {
        return Err("invalid axis-aligned street or approach".into());
    }
    let count = (distance + step - 1) / step;
    let mut points: Vec<Position> = Vec::new();
    for i in 0..=count {
        let p = (a.0 + (b.0 - a.0) * i / count, a.1 + (b.1 - a.1) * i / count);
        let g = sample(p)?;
        if !g.suitable() {
            return Ok(None);
        }
        let v = [p.0, g.y, p.1];
        if let Some(old) = points.last() {
            let run = (old[0] - v[0]).abs() + (old[2] - v[2]).abs();
            if (old[1] - v[1]).abs() * 1000 > run * 120 {
                return Ok(None);
            }
        }
        points.push(v);
    }
    Ok(Some(points))
}
#[derive(Clone)]
struct Site {
    center: Point,
    edge: usize,
    approach: Vec<Position>,
    relief: u32,
}
#[derive(Clone)]
struct Prepared {
    paths: [Vec<Position>; 4],
    sites: Vec<Site>,
}
fn prepare(
    p: Point,
    input: &Input,
    sample: &mut impl FnMut(Point) -> Result<Ground, String>,
) -> Result<Option<Prepared>, String> {
    let mut paths = Vec::new();
    for (a, b) in perimeter(p) {
        let Some(path) = line(a, b, 1000, sample)? else {
            return Ok(None);
        };
        paths.push(path);
    }
    let mut sites = Vec::new();
    for dx in [2500, 7500] {
        for dz in [2500, 7500] {
            let center = add(p, (dx, dz));
            let mut min = i64::MAX;
            let mut max = i64::MIN;
            let mut valid = true;
            for x in [-HALF_LOT, 0, HALF_LOT] {
                for z in [-HALF_LOT, 0, HALF_LOT] {
                    let g = sample(add(center, (x, z)))?;
                    valid &= g.suitable();
                    min = min.min(g.y);
                    max = max.max(g.y);
                }
            }
            if !valid || max - min > 200 {
                continue;
            }
            let xsign = if dx == 2500 { -1 } else { 1 };
            let zsign = if dz == 2500 { -1 } else { 1 };
            let choices = [
                (
                    if xsign < 0 { 3 } else { 1 },
                    add(center, (xsign * 2500, 0)),
                    add(center, (xsign * HALF_LOT, 0)),
                ),
                (
                    if zsign < 0 { 0 } else { 2 },
                    add(center, (0, zsign * 2500)),
                    add(center, (0, zsign * HALF_LOT)),
                ),
            ];
            for (edge, from, to) in choices {
                // A reserved rail frontage is never used as a pedestrian entrance.
                if on_route(from, &input.rail) {
                    continue;
                }
                let Some(approach) = line(from, to, 100, sample)? else {
                    continue;
                };
                let floor = approach.last().unwrap()[1];
                if (floor - min).abs().max((max - floor).abs()) > 100 {
                    continue;
                }
                sites.push(Site {
                    center,
                    edge,
                    approach,
                    relief: (max - min) as u32,
                });
                break;
            }
        }
    }
    if sites.is_empty() {
        return Ok(None);
    }
    Ok(Some(Prepared {
        paths: paths.try_into().map_err(|_| "perimeter")?,
        sites,
    }))
}

struct District {
    seed: TownSeed,
    town_id: Hash,
    last: Option<Hash>,
    blocks: BTreeMap<Point, Block>,
    roads: BTreeMap<(Point, Point), Street>,
    lots: BTreeMap<Point, Lot>,
    cache: BTreeMap<Point, Option<Prepared>>,
    metrics: Metrics,
}
impl District {
    fn new(world: &Hash, seed: TownSeed) -> Self {
        Self {
            town_id: key(world, seed.town, "town", seed.origin, 0),
            metrics: Metrics {
                ore_remaining: seed.ore,
                ..Metrics::default()
            },
            seed,
            last: None,
            blocks: BTreeMap::new(),
            roads: BTreeMap::new(),
            lots: BTreeMap::new(),
            cache: BTreeMap::new(),
        }
    }
    fn snapshot(&self) -> TownFrame {
        TownFrame {
            town: self.seed.town,
            origin: self.seed.origin,
            blocks: self.blocks.values().cloned().collect(),
            streets: self.roads.values().cloned().collect(),
            lots: self.lots.values().cloned().collect(),
            metrics: self.metrics.clone(),
        }
    }
    fn housing(&self) -> u32 {
        self.lots.values().map(|l| l.use_kind.housing()).sum()
    }
    fn count(&self, use_kind: Use) -> u32 {
        self.lots
            .values()
            .filter(|l| l.use_kind == use_kind)
            .count() as u32
    }
    fn inside(&self, p: Point) -> bool {
        let r = self.seed.origin.0.div_euclid(400_000);
        p.0 >= r * 400_000
            && p.0 + BLOCK < (r + 1) * 400_000
            && p.1 >= 0
            && p.1 + BLOCK < 400_000
            && (p.0 - self.seed.origin.0).abs() <= MAX_RADIUS * BLOCK
            && (p.1 - self.seed.origin.1).abs() <= MAX_RADIUS * BLOCK
    }
    fn frontier(&self) -> BTreeSet<Point> {
        let mut candidates = BTreeSet::new();
        if self.blocks.is_empty() {
            for dx in [-BLOCK, 0] {
                for dz in [-BLOCK, 0] {
                    candidates.insert(add(self.seed.origin, (dx, dz)));
                }
            }
        } else {
            for &p in self.blocks.keys() {
                for delta in [(-BLOCK, 0), (BLOCK, 0), (0, -BLOCK), (0, BLOCK)] {
                    candidates.insert(add(p, delta));
                }
            }
        }
        candidates.retain(|p| self.inside(*p) && !self.blocks.contains_key(p));
        candidates
    }
    fn rank(&self, p: Point, use_kind: Use, input: &Input) -> (i64, i64, Point) {
        let center_distance = (p.0 - self.seed.origin.0).abs() + (p.1 - self.seed.origin.1).abs();
        let route_distance = input
            .trunk
            .windows(2)
            .map(|s| segment_distance(p, s[0], s[1]))
            .min()
            .unwrap_or(center_distance);
        (
            if use_kind == Use::Workshop {
                route_distance
            } else {
                center_distance
            },
            center_distance,
            p,
        )
    }
    fn allocate(
        &mut self,
        input: &Input,
        epoch: u32,
        use_kind: Use,
        events: &mut Vec<Event>,
        sample: &mut impl FnMut(Point) -> Result<Ground, String>,
    ) -> Result<bool, String> {
        if self.lots.len() >= MAX_LOTS {
            return Ok(false);
        }
        let mut infill = Vec::new();
        for p in self.blocks.keys() {
            if let Some(Some(prepared)) = self.cache.get(p) {
                for s in &prepared.sites {
                    if !self.lots.contains_key(&s.center) {
                        infill.push((*p, s.clone()));
                    }
                }
            }
        }
        infill.sort_by_key(|(_, s)| self.rank(s.center, use_kind, input));
        let (corner, site) = if let Some(first) = infill.into_iter().next() {
            self.metrics.infill += 1;
            first
        } else {
            let mut frontier: Vec<_> = self.frontier().into_iter().collect();
            frontier.sort_by_key(|p| self.rank(*p, use_kind, input));
            let mut selected = None;
            for p in frontier {
                if let std::collections::btree_map::Entry::Vacant(entry) = self.cache.entry(p) {
                    let prepared = prepare(p, input, sample)?;
                    if let Some(ref plan) = prepared {
                        self.metrics.rejected_lots += 4 - plan.sites.len() as u32;
                    } else {
                        self.metrics.rejected_blocks += 1;
                    }
                    entry.insert(prepared);
                }
                if let Some(Some(plan)) = self.cache.get(&p) {
                    let mut sites = plan.sites.clone();
                    sites.sort_by_key(|s| self.rank(s.center, use_kind, input));
                    selected = Some((p, sites.remove(0), plan.clone()));
                    break;
                }
            }
            let Some((p, site, plan)) = selected else {
                return Ok(false);
            };
            let mut street_ids = [[0; 32]; 4];
            let mut causes = Vec::new();
            for (i, (a, b)) in perimeter(p).into_iter().enumerate() {
                let road = self.roads.entry((a, b)).or_insert_with(|| {
                    let axis = if a.0 == b.0 { "street-z" } else { "street-x" };
                    let id = key(&input.source_world, self.seed.town, axis, a, 0);
                    let ev = event(
                        events,
                        self.seed.town,
                        epoch,
                        2,
                        "street",
                        id,
                        self.last.into_iter().collect(),
                    );
                    let rail_intersection = plan.paths[i]
                        .iter()
                        .any(|v| on_route((v[0], v[2]), &input.rail));
                    Street {
                        id,
                        event: ev,
                        born: epoch,
                        a,
                        b,
                        samples: plan.paths[i].clone(),
                        rail_intersection,
                    }
                });
                street_ids[i] = road.id;
                causes.push(road.event);
            }
            let id = key(&input.source_world, self.seed.town, "block", p, 0);
            let ev = event(events, self.seed.town, epoch, 3, "block", id, causes);
            self.blocks.insert(
                p,
                Block {
                    id,
                    event: ev,
                    born: epoch,
                    corner: p,
                    streets: street_ids,
                },
            );
            self.metrics.expansion += 1;
            (p, site)
        };
        let block = &self.blocks[&corner];
        let id = key(&input.source_world, self.seed.town, "lot", site.center, 0);
        let building = key(
            &input.source_world,
            self.seed.town,
            "building",
            site.center,
            epoch,
        );
        let ev = event(
            events,
            self.seed.town,
            epoch,
            4,
            "construction",
            building,
            vec![block.event, self.last.unwrap()],
        );
        self.lots.insert(
            site.center,
            Lot {
                id,
                building,
                event: ev,
                block: block.id,
                street: block.streets[site.edge],
                use_kind,
                born: epoch,
                renovated: epoch,
                bounds: [
                    site.center.0 - HALF_LOT,
                    site.center.1 - HALF_LOT,
                    site.center.0 + HALF_LOT,
                    site.center.1 + HALF_LOT,
                ],
                entrance: *site.approach.last().unwrap(),
                approach: site.approach,
                pad_relief_cm: site.relief,
                occupancy: 0,
                maintenance: 1000,
                abandoned: false,
            },
        );
        Ok(true)
    }
    fn advance(
        &mut self,
        input: &Input,
        epoch: u32,
        events: &mut Vec<Event>,
        sample: &mut impl FnMut(Point) -> Result<Ground, String>,
    ) -> Result<(), String> {
        let old = self.metrics.population;
        let capacity = self.seed.catchment * 30;
        let access = self.seed.catchment;
        let target = match epoch {
            1 => 30 + access / 4,
            2 => old + access + self.metrics.ore_remaining.min(100),
            3 => old + access * 2,
            4 => old + access * 3 / 2,
            5 => old + access,
            6 => old / 5,
            _ => return Err("epoch outside development contract".into()),
        }
        .min(capacity);
        self.metrics.target_population = target;
        self.metrics.infill = 0;
        self.metrics.expansion = 0;
        self.metrics.replacements = 0;
        self.metrics.mined = 0;
        let kind = match epoch {
            1 => "settlement",
            2 => "road-market",
            3 => "rail-market",
            4 => "growth",
            5 => "modernization",
            _ => "decline",
        };
        self.last = Some(event(
            events,
            self.seed.town,
            epoch,
            1,
            kind,
            self.town_id,
            self.last.into_iter().collect(),
        ));
        if epoch < 6 {
            if epoch == 5 && self.housing() < target {
                let early: Vec<_> = self
                    .lots
                    .iter()
                    .filter(|(_, l)| l.use_kind.housing() > 0 && l.born <= 2)
                    .map(|(p, _)| *p)
                    .collect();
                for p in early.iter().take(early.len() / 2) {
                    if self.housing() >= target {
                        break;
                    }
                    let l = self.lots.get_mut(p).unwrap();
                    l.building = key(&input.source_world, self.seed.town, "building", *p, epoch);
                    l.event = event(
                        events,
                        self.seed.town,
                        epoch,
                        4,
                        "replacement",
                        l.building,
                        vec![l.event, self.last.unwrap()],
                    );
                    l.use_kind = Use::Panel;
                    l.renovated = epoch;
                    self.metrics.replacements += 1;
                }
            }
            let residential = match epoch {
                1 => Use::Cottage,
                2 => Use::Worker,
                _ => Use::Panel,
            };
            while self.housing() < target {
                if !self.allocate(input, epoch, residential, events, sample)? {
                    break;
                }
            }
            let housed = target.min(self.housing());
            if epoch == 1 && housed == 0 {
                return Err(format!(
                    "town {}: no dry connected settlement frontage",
                    self.seed.town
                ));
            }
            // Market and transport demand can support workshops without ore.
            // No extraction is attributed unless actual source reserves exist.
            let workshop_target = if epoch >= 2 {
                housed / 8 + access / 2
            } else {
                0
            };
            while self.count(Use::Workshop) * Use::Workshop.jobs() < workshop_target {
                if !self.allocate(input, epoch, Use::Workshop, events, sample)? {
                    break;
                }
            }
            self.metrics.workshop_jobs = self.count(Use::Workshop) * Use::Workshop.jobs();
            self.metrics.unmet_workshop_jobs =
                workshop_target.saturating_sub(self.metrics.workshop_jobs);
            self.metrics.mined = self
                .metrics
                .ore_remaining
                .min(self.count(Use::Workshop) * 10);
            self.metrics.ore_remaining -= self.metrics.mined;
            for (use_kind, threshold, service_capacity) in [
                (Use::School, 120, 240),
                (Use::Clinic, 240, 400),
                (Use::Heat, 160, 320),
                (Use::Substation, 200, 500),
            ] {
                let need = if housed >= threshold {
                    housed.div_ceil(service_capacity)
                } else {
                    0
                };
                while self.count(use_kind) < need {
                    if !self.allocate(input, epoch, use_kind, events, sample)? {
                        break;
                    }
                }
            }
        } else {
            self.metrics.workshop_jobs = 0;
            self.metrics.unmet_workshop_jobs = 0;
        }
        self.metrics.housing = self.housing();
        self.metrics.population = target.min(self.metrics.housing);
        self.metrics.migration = self.metrics.population as i32 - old as i32;
        self.metrics.unmet_housing = target - self.metrics.population;
        let mut residents = self.metrics.population;
        for l in self.lots.values_mut() {
            l.occupancy = residents.min(l.use_kind.housing());
            residents -= l.occupancy;
            if epoch == 6 {
                l.maintenance = 150;
                l.abandoned = l.occupancy == 0;
                l.event = event(
                    events,
                    self.seed.town,
                    epoch,
                    4,
                    if l.abandoned { "closure" } else { "decay" },
                    l.building,
                    vec![l.event, self.last.unwrap()],
                );
            }
        }
        self.metrics.jobs = self
            .lots
            .values()
            .filter(|l| !l.abandoned)
            .map(|l| l.use_kind.jobs())
            .sum::<u32>()
            .min(self.metrics.population);
        Ok(())
    }
}

/// Read-only development simulation, using an explicit terrain callback.
/// Reverse town order is supported to check deterministic independent growth.
pub fn grow(
    input: &Input,
    reverse: bool,
    mut terrain: impl FnMut(Point) -> Result<Ground, String>,
) -> Result<City, String> {
    if input.towns[0].town != 0
        || input.towns[1].town != 1
        || input.towns.iter().any(|s| {
            s.catchment == 0
                || s.catchment > 256
                || s.ore > 5120
                || s.origin.0 % 5000 != 0
                || s.origin.1 % 5000 != 0
                || !(0..400_000).contains(&s.origin.1)
        })
        || !(-400_000..0).contains(&input.towns[0].origin.0)
        || !(0..400_000).contains(&input.towns[1].origin.0)
    {
        return Err("invalid bounded town seeds".into());
    }
    for route in [&input.trunk, &input.rail] {
        if route.len() < 2
            || route.len() > 512
            || route
                .iter()
                .any(|&(x, z)| !(-400_000..400_000).contains(&x) || !(0..400_000).contains(&z))
            || route.first() != Some(&input.towns[0].origin)
            || route.last() != Some(&input.towns[1].origin)
            || route.windows(2).any(|s| {
                (s[0].0 - s[1].0).abs() + (s[0].1 - s[1].1).abs() != 25_000
                    || s[0].0 != s[1].0 && s[0].1 != s[1].1
            })
        {
            return Err("invalid coarse transport path".into());
        }
    }
    let mut towns = input
        .towns
        .clone()
        .map(|s| District::new(&input.source_world, s));
    let mut cache = BTreeMap::new();
    let mut sample = |p| {
        if let Some(&v) = cache.get(&p) {
            return Ok(v);
        }
        let v = terrain(p)?;
        if !(-10_000_000..=10_000_000).contains(&v.y) {
            return Err("terrain height outside development limits".into());
        }
        cache.insert(p, v);
        Ok(v)
    };
    let mut events = Vec::new();
    let mut frames = vec![Frame {
        epoch: 0,
        towns: towns.iter().map(District::snapshot).collect(),
    }];
    for epoch in 1..=6 {
        for i in if reverse { [1, 0] } else { [0, 1] } {
            towns[i].advance(input, epoch, &mut events, &mut sample)?;
        }
        frames.push(Frame {
            epoch,
            towns: towns.iter().map(District::snapshot).collect(),
        });
    }
    events.sort_unstable_by_key(|e| (e.epoch, e.stage, e.id));
    Ok(City {
        source_world: input.source_world,
        frames,
        events,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    fn input() -> Input {
        let path: Vec<_> = (-4..=4).map(|x| (x * 25_000, 100_000)).collect();
        Input {
            source_world: [7; 32],
            towns: [
                TownSeed {
                    town: 0,
                    origin: path[0],
                    catchment: 180,
                    ore: 100,
                },
                TownSeed {
                    town: 1,
                    origin: path[8],
                    catchment: 180,
                    ore: 0,
                },
            ],
            trunk: path.clone(),
            rail: path,
        }
    }
    fn flat(_: Point) -> Result<Ground, String> {
        Ok(Ground {
            y: 20000,
            water: false,
            slope: 0,
            flood: 0,
            suitability: 600,
        })
    }
    #[test]
    fn growth_is_order_independent_and_causal() {
        let a = grow(&input(), false, flat).unwrap();
        assert_eq!(a, grow(&input(), true, flat).unwrap());
        assert_eq!(a.frames.len(), 7);
        let mut seen = BTreeMap::new();
        for e in &a.events {
            for p in &e.predecessors {
                assert!(seen[p] < (e.epoch, e.stage));
            }
            assert!(seen.insert(e.id, (e.epoch, e.stage)).is_none());
        }
        for f in &a.frames {
            for t in &f.towns {
                assert_eq!(
                    t.metrics.population,
                    t.lots.iter().map(|l| l.occupancy).sum::<u32>()
                );
                assert!(t.metrics.population <= t.metrics.housing);
                assert!(t.metrics.jobs <= t.metrics.population);
                let mut connected = BTreeSet::from([t.origin]);
                loop {
                    let n = connected.len();
                    for s in &t.streets {
                        if connected.contains(&s.a) || connected.contains(&s.b) {
                            connected.extend([s.a, s.b]);
                        }
                    }
                    if connected.len() == n {
                        break;
                    }
                }
                assert!(t
                    .streets
                    .iter()
                    .all(|s| connected.contains(&s.a) && connected.contains(&s.b)));
                for l in &t.lots {
                    assert!(t.streets.iter().any(|s| s.id == l.street));
                    assert_eq!(l.approach.last(), Some(&l.entrance));
                }
                for (i, l) in t.lots.iter().enumerate() {
                    for other in &t.lots[i + 1..] {
                        assert!(
                            l.bounds[2] <= other.bounds[0]
                                || other.bounds[2] <= l.bounds[0]
                                || l.bounds[3] <= other.bounds[1]
                                || other.bounds[3] <= l.bounds[1]
                        );
                    }
                }
            }
        }
        for t in &a.frames[5].towns {
            assert!(
                t.lots.len() > 20
                    && t.blocks.len() > 1
                    && t.metrics.housing >= t.metrics.population
            );
            assert!(t.lots.iter().any(|l| l.use_kind == Use::Workshop));
            assert!(t.lots.iter().any(|l| l.use_kind == Use::School));
            assert!(t.lots.iter().any(|l| l.born == 1));
        }
        assert!(a.frames[6]
            .towns
            .iter()
            .all(|t| t.lots.iter().any(|l| l.abandoned)));
        assert!(a.frames.iter().all(|f| f.towns[1].metrics.mined == 0));
    }
    #[test]
    fn rejects_water_without_fallback() {
        assert!(grow(&input(), false, |p| Ok(Ground {
            water: true,
            ..flat(p)?
        }))
        .is_err());
    }
    #[test]
    fn rejects_bad_transport() {
        let mut i = input();
        i.trunk[1].1 += 1;
        assert!(grow(&i, false, flat).is_err());
    }
}
