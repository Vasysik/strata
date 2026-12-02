//! Successor-only multi-lot architecture. A04 owns lots/history; A03 owns
//! engineered surfaces/roads. No placement RNG and no official new genesis.
use std::collections::{BTreeMap, BTreeSet};

use strata_core::{Hash, Manifest};
use strata_math::{Aabb, Vec3};
use strata_world::{records as rec, ObjectKey, Stage};

use super::{aabb, add, box_c1, cm, design, err, local, panel, union, vec3, ZERO};

const MAX_LOTS: usize = 4096;
const MAX_ROADS: usize = 8192;
const MAX_POINTS: usize = 4096;
const MAX_ACTIVE: usize = 64;
const FROZEN_004: &str = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b";

/// Proposed registry, not a change to the C1 decoder.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[repr(u16)]
pub enum Kind {
    PanelNine = 1,
    Worker = 2,
    PanelFive = 3,
    PanelSixteen = 4,
    Civic = 5,
    Industrial = 6,
}
/// Proposed A04/A03 integration input. The history event and road refer to
/// upstream graphs; no local history or grade generation.
#[derive(Clone, Debug)]
pub struct Lot {
    pub id: Hash,
    pub construction: Hash,
    pub source_building: Hash,
    pub state_event: Hash,
    pub road: Hash,
    pub birth_epoch: u32,
    pub construction_epoch: u32,
    pub retirement_epoch: Option<u32>,
    pub brief: design::Brief,
    /// Detailed historical use; service briefs may retain the upstream Workshop/Warehouse area policy.
    pub program: design::Purpose,
    pub design: design::Design,
    pub footprint: Aabb,
    pub entrance: Vec3,
    /// Building finished floor; distinct from the immutable parcel boundary.
    pub threshold_y: i64,
    /// A03 exact maximum natural elevation in each approach step rectangle, 1/1000 cm.
    pub approach_max_y1000_cm: Vec<i64>,
    pub natural_anchor: Vec3,
    /// Extrema of engineered terrain under the building footprint, from A03.
    pub grade_min_cm: i64,
    pub grade_max_cm: i64,
    pub maintenance: u16,
    pub abandoned: bool,
    /// Exact upstream street point to entrance, inclusive.
    pub approach: Vec<Vec3>,
}
/// Historical event receipt supplied by A04. State changes do not create a
/// new building identity; replacement must carry a new construction epoch.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct EventRef {
    pub subject: Hash,
    pub epoch: u32,
    pub construction: bool,
}

#[derive(Clone, Debug)]
pub struct Street {
    pub id: Hash,
    /// Ordered A04/A03 engineered street points. Endpoints connect streets.
    pub points: Vec<Vec3>,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Metrics {
    pub lots: usize,
    pub by_kind: [usize; 6],
    pub parcel_area_cm2: u128,
    pub footprint_area_cm2: u128,
    pub storeys: u64,
    pub abandoned: usize,
}
pub struct District {
    lots: BTreeMap<Hash, Lot>,
    streets: BTreeMap<Hash, Street>,
    epoch: u32,
    world: Hash,
}
fn active(l: &Lot, epoch: u32) -> bool {
    l.construction_epoch <= epoch && l.retirement_epoch.is_none_or(|end| epoch < end)
}
fn overlap(a: Aabb, b: Aabb) -> bool {
    a.min.x < b.max.x && b.min.x < a.max.x && a.min.z < b.max.z && b.min.z < a.max.z
}
fn nonzero(id: Hash) -> Result<(), String> {
    if id == ZERO {
        Err("zero upstream ID".into())
    } else {
        Ok(())
    }
}
fn check_path(m: &Manifest, points: &[Vec3]) -> Result<(), String> {
    if !(2..=MAX_POINTS).contains(&points.len()) {
        return Err("invalid upstream path size".into());
    }
    for p in points {
        p.validate(m).map_err(err)?;
    }
    for p in points.windows(2) {
        let dx = p[1].x - p[0].x;
        let dz = p[1].z - p[0].z;
        let h = i128::from(dx).pow(2) + i128::from(dz).pow(2);
        // Proposed pedestrian grade <= 1:4. Actual A03 approval is required.
        if h == 0 || i128::from(p[1].y - p[0].y).pow(2) * 16 > h {
            return Err("non-walkable upstream path".into());
        }
    }
    Ok(())
}
impl District {
    pub fn new(
        m: &Manifest,
        epoch: u32,
        lots: Vec<Lot>,
        streets: Vec<Street>,
        history_events: &BTreeMap<Hash, EventRef>,
    ) -> Result<Self, String> {
        if strata_core::hex(&m.world_id().bytes()) == FROZEN_004 {
            return Err("004 is frozen; successor projection forbidden".into());
        }
        if epoch > m.genesis().final_epoch
            || lots.len() > MAX_LOTS
            || streets.len() > MAX_ROADS
            || streets.is_empty()
        {
            return Err("district resource/epoch limit".into());
        }
        let mut road_map = BTreeMap::new();
        let mut endpoints = BTreeMap::<[i64; 3], Vec<Hash>>::new();
        for road in streets {
            nonzero(road.id)?;
            check_path(m, &road.points)?;
            for p in [road.points[0], *road.points.last().unwrap()] {
                endpoints.entry(cm(p)).or_default().push(road.id);
            }
            if road_map.insert(road.id, road).is_some() {
                return Err("duplicate road".into());
            }
        }
        let mut visited = BTreeSet::new();
        let mut pending = vec![*road_map.keys().next().unwrap()];
        while let Some(id) = pending.pop() {
            if !visited.insert(id) {
                continue;
            }
            let road = &road_map[&id];
            for p in [road.points[0], *road.points.last().unwrap()] {
                // Remove each junction after first traversal, bounded work.
                if let Some(neighbors) = endpoints.remove(&cm(p)) {
                    pending.extend(neighbors.into_iter().filter(|id| !visited.contains(id)));
                }
            }
        }
        if visited.len() != road_map.len() {
            return Err("disconnected district streets".into());
        }
        let mut map = BTreeMap::<Hash, Lot>::new();
        let mut bins = BTreeMap::<(i64, i64), Vec<Hash>>::new();
        for lot in lots {
            nonzero(lot.id)?;
            nonzero(lot.construction)?;
            nonzero(lot.source_building)?;
            let built = history_events
                .get(&lot.construction)
                .ok_or("missing construction event")?;
            let state = history_events
                .get(&lot.state_event)
                .ok_or("missing state event")?;
            if !built.construction
                || built.subject != lot.source_building
                || built.epoch != lot.construction_epoch
                || state.subject != lot.source_building
                || state.epoch < built.epoch
                || (active(&lot, epoch) && state.epoch > epoch)
                || lot.birth_epoch > lot.construction_epoch
                || lot.construction_epoch > m.genesis().final_epoch
                || lot
                    .retirement_epoch
                    .is_some_and(|e| e <= lot.construction_epoch || e > m.genesis().final_epoch)
                || lot.maintenance > 1000
            {
                return Err("missing or inconsistent construction lineage".into());
            }
            lot.footprint.validate().map_err(err)?;
            for p in [
                lot.footprint.min,
                lot.footprint.max,
                lot.entrance,
                lot.natural_anchor,
            ] {
                p.validate(m).map_err(err)?;
            }
            let lo = lot.footprint.min;
            let hi = lot.footprint.max;
            if hi.x - lo.x > 20_000
                || hi.z - lo.z > 20_000
                || lot.natural_anchor.x != (lo.x + hi.x).div_euclid(2)
                || lot.natural_anchor.z != (lo.z + hi.z).div_euclid(2)
                || lot.grade_min_cm < -m.genesis().v
                || lot.grade_min_cm > lot.grade_max_cm
                || lot.grade_min_cm > lot.entrance.y
                || lot.threshold_y != lot.grade_max_cm.max(lot.entrance.y)
                || lot.threshold_y - lot.grade_min_cm > 120
                || lot.entrance.y < lo.y
                || lot.entrance.y >= hi.y
            {
                return Err("invalid lot, natural anchor or engineering grade".into());
            }
            check_path(m, &lot.approach)?;
            let road = road_map.get(&lot.road).ok_or("unknown road access")?;
            if !road.points.contains(&lot.approach[0]) || lot.approach.last() != Some(&lot.entrance)
            {
                return Err("approach not connected to road and entrance".into());
            }
            if lot.program != lot.brief.purpose
                && !matches!(
                    (lot.program, lot.brief.purpose),
                    (design::Purpose::Heating, design::Purpose::Workshop)
                        | (design::Purpose::Substation, design::Purpose::Warehouse)
                )
            {
                return Err("historical use/brief mismatch".into());
            }
            if design::choose(lot.footprint, lot.entrance, &lot.brief)? != lot.design {
                return Err("design does not match causal brief".into());
            }
            placement(&lot)?;
            if map.contains_key(&lot.id) {
                return Err("duplicate lot".into());
            }
            if active(&lot, epoch) {
                for x in lo.x.div_euclid(10_000)..=(hi.x - 1).div_euclid(10_000) {
                    for z in lo.z.div_euclid(10_000)..=(hi.z - 1).div_euclid(10_000) {
                        let group = bins.entry((x, z)).or_default();
                        if group
                            .iter()
                            .any(|id| overlap(map[id].footprint, lot.footprint))
                        {
                            return Err("active historical parcels overlap".into());
                        }
                        group.push(lot.id);
                    }
                }
            }
            map.insert(lot.id, lot);
        }
        Ok(Self {
            lots: map,
            streets: road_map,
            epoch,
            world: m.world_id().bytes(),
        })
    }

    pub fn metrics(&self) -> Metrics {
        let mut m = Metrics {
            lots: 0,
            by_kind: [0; 6],
            parcel_area_cm2: 0,
            footprint_area_cm2: 0,
            storeys: 0,
            abandoned: 0,
        };
        for l in self.lots.values().filter(|l| active(l, self.epoch)) {
            m.lots += 1;
            m.by_kind[l.design.kind as usize - 1] += 1;
            m.parcel_area_cm2 += (l.footprint.max.x - l.footprint.min.x) as u128
                * (l.footprint.max.z - l.footprint.min.z) as u128;
            m.footprint_area_cm2 += l.design.width_cm as u128
                * u128::from(l.design.sections)
                * l.design.depth_cm as u128;
            m.storeys += u64::from(l.design.floors);
            m.abandoned += usize::from(l.abandoned);
        }
        m
    }
    /// Deterministic near-set selection; does not allocate any room/solid.
    /// Caller must stream beyond this budget, never silently truncate a scene.
    pub fn near(&self, x: i64, z: i64, radius_cm: u32) -> Result<Vec<Hash>, String> {
        if radius_cm > 100_000 {
            return Err("active radius limit".into());
        }
        let r = u64::from(radius_cm);
        let mut out = Vec::new();
        for l in self.lots.values().filter(|l| active(l, self.epoch)) {
            let dx = x.abs_diff(x.clamp(l.footprint.min.x, l.footprint.max.x));
            let dz = z.abs_diff(z.clamp(l.footprint.min.z, l.footprint.max.z));
            if dx <= r
                && dz <= r
                && u128::from(dx).pow(2) + u128::from(dz).pow(2) <= u128::from(r).pow(2)
            {
                out.push(l.id);
            }
        }
        if out.len() > MAX_ACTIVE {
            return Err("near set exceeds streaming budget".into());
        }
        Ok(out)
    }
    pub fn lot(&self, id: Hash) -> Option<&Lot> {
        self.lots.get(&id).filter(|l| active(l, self.epoch))
    }
    pub fn streets(&self) -> impl Iterator<Item = &Street> {
        self.streets.values()
    }
    /// Only requested lots get full interiors. Eviction is caller-owned.
    pub fn building(&self, m: &Manifest, id: Hash) -> Result<BuildingDraft, String> {
        if m.world_id().bytes() != self.world {
            return Err("world mismatch".into());
        }
        project(m, self.lot(id).ok_or("inactive or missing lot")?)
    }
}

/// Explicit provisional records, not C1 bytes. No sourceHash is fabricated
/// for unsupported typologies. A01 approval/codec is needed before export.
pub struct BuildingDraft {
    pub plan: rec::BuildingPlan,
    pub source_building: Hash,
    pub state_event: Hash,
    pub exterior_components: BTreeSet<Hash>,
    /// Global approach-to-door routes, not physics acceptance.
    pub entry_paths: BTreeMap<Hash, Vec<Vec3>>,
    pub room_kinds: BTreeMap<Hash, &'static str>,
    pub road: Hash,
    pub approach: Vec<Vec3>,
    pub maintenance: u16,
    pub abandoned: bool,
}
impl BuildingDraft {
    /// Shared source coverage, including approaches and overhangs.
    /// No duplicate building owner for a plan crossing chunk boundaries.
    pub fn chunk_coverage(&self) -> Result<Vec<strata_world::ChunkKey>, String> {
        let a = add(cm(self.plan.origin), cm(self.plan.bounds.min))?;
        let b = add(cm(self.plan.origin), cm(self.plan.bounds.max))?;
        let mut chunks = Vec::new();
        for cx in a[0].div_euclid(10_000)..=(b[0] - 1).div_euclid(10_000) {
            for cz in a[2].div_euclid(10_000)..=(b[2] - 1).div_euclid(10_000) {
                chunks.push(strata_world::ChunkKey { cx, cz });
            }
        }
        Ok(chunks)
    }

    /// Collision geometry comes from the same component bounds as rendering.
    pub fn collision_bounds(&self) -> impl Iterator<Item = (Hash, Aabb)> + '_ {
        self.plan.components.iter().map(|c| (c.id, c.bounds))
    }
}
fn placement(l: &Lot) -> Result<([i64; 3], u8), String> {
    let hall = matches!(l.design.kind, Kind::Civic | Kind::Industrial);
    let service = matches!(
        l.brief.purpose,
        design::Purpose::Heating | design::Purpose::Substation
    );
    let valid = if service {
        l.design.kind == Kind::Industrial
            && l.design.sections == 1
            && (800..=2200).contains(&l.design.width_cm)
            && (800..=2000).contains(&l.design.depth_cm)
    } else if hall {
        l.design.sections == 1
            && (1200..=3000).contains(&l.design.width_cm)
            && (1200..=4000).contains(&l.design.depth_cm)
    } else {
        (1..=4).contains(&l.design.sections)
            && (1200..=1800).contains(&l.design.width_cm)
            && l.design.width_cm % 100 == 0
            && l.design.depth_cm == panel::DEPTH
    };
    if !valid {
        return Err("invalid historical dimensions".into());
    }
    let w = i64::from(l.design.width_cm) * i64::from(l.design.sections);
    let depth = i64::from(l.design.depth_cm);
    let (a, b) = (l.footprint.min, l.footprint.max);
    let x = (a.x + b.x).div_euclid(2);
    let z = (a.z + b.z).div_euclid(2);
    let e = l.entrance;
    let (origin, turn, side, front) = match (e.x, e.z) {
        (u, v) if u == x && v == a.z => {
            ([x - w / 2, l.threshold_y, v + 400], 0, b.x - a.x, b.z - a.z)
        }
        (u, v) if u == a.x && v == z => {
            ([u + 400, l.threshold_y, z + w / 2], 1, b.z - a.z, b.x - a.x)
        }
        (u, v) if u == x && v == b.z => {
            ([x + w / 2, l.threshold_y, v - 400], 2, b.x - a.x, b.z - a.z)
        }
        (u, v) if u == b.x && v == z => {
            ([u - 400, l.threshold_y, z - w / 2], 3, b.z - a.z, b.x - a.x)
        }
        _ => return Err("entrance is not on centered road-facing edge".into()),
    };
    if side < w + 200 || front < depth + 410 {
        return Err("historical lot too small".into());
    }
    Ok((origin, turn))
}
/// A narrow elevation transition over the existing four metre approach.
/// No modification to natural terrain and no claim of swept-body clearance.
fn approach_steps(
    p: &mut panel::BuildingPlan,
    rise: i32,
    bottom: i32,
    threshold: i64,
    natural: &[i64],
) -> Result<Vec<(i32, i32, i32)>, String> {
    if !(0..=120).contains(&rise) {
        return Err("unsupported threshold rise".into());
    }
    let i = p
        .solids
        .iter()
        .position(|s| s.id == "101/approach-slab")
        .ok_or("missing approach slab")?;
    let slab = p.solids.remove(i);
    let count = (rise + 9) / 10 + 1;
    if natural.len() != count as usize {
        return Err("missing exact approach profile".into());
    }
    let mut steps = Vec::new();
    let mut previous = -rise;
    for n in 0..count {
        let start = -400 + 400 * n / count;
        let end = -400 + 400 * (n + 1) / count;
        let support = natural[n as usize].div_euclid(1000)
            + i64::from(natural[n as usize].rem_euclid(1000) != 0);
        let top = (n * 10 - rise)
            .min(0)
            .max(i32::try_from(support - threshold).map_err(err)?)
            .max(previous);
        if top > 0 || top - previous > 10 {
            return Err("natural profile exceeds approach clearance/riser limit".into());
        }
        previous = top;
        let mut s = slab.clone();
        s.id = format!("101/approach-slab/panel/{}/0", start + 400);
        s.bounds.min[1] = start;
        s.bounds.max[1] = end;
        s.bounds.min[2] = bottom.min(top - 15);
        s.bounds.max[2] = top;
        p.solids.push(s);
        steps.push((start, end, top));
    }
    Ok(steps)
}
fn step_height(steps: &[(i32, i32, i32)], z: i32) -> i32 {
    steps
        .iter()
        .find(|&&(a, b, _)| a <= z && z < b)
        .map_or(0, |&(_, _, top)| top)
}
fn project(m: &Manifest, l: &Lot) -> Result<BuildingDraft, String> {
    let (origin, turn) = placement(l)?;
    let site = panel::SiteFixture {
        parcel: 101,
        sections: l.design.sections,
        width: l.design.width_cm,
    };
    let mut p = match l.program {
        design::Purpose::School | design::Purpose::Clinic => {
            panel::generate_public_program(site, l.design.depth_cm, l.program)
        }
        design::Purpose::Heating | design::Purpose::Substation => {
            // Keep the accepted footprint, approach and height; the detailed
            // use is supplied by A04, not inferred from a random seed.
            panel::generate_service_program(site, l.design.depth_cm, l.program)
        }
        design::Purpose::Workshop | design::Purpose::Warehouse => {
            panel::generate_industrial_program(
                site,
                l.design.depth_cm,
                l.program,
                l.brief.technology == design::Technology::AdvancedFrame
                    && l.brief.max_height_cm >= 565,
            )
        }
        _ => match l.design.kind {
            Kind::Civic | Kind::Industrial => {
                panel::generate_hall(site, l.design.depth_cm, l.design.kind == Kind::Industrial)
            }
            Kind::Worker => panel::generate_worker(site),
            _ => panel::generate_levels(site, i32::from(l.design.floors), false),
        },
    }?;
    if l.program != design::Purpose::Housing {
        let area: u64 = p
            .rooms
            .iter()
            .filter(|r| r.kind != "circulation")
            .map(|r| {
                (r.bounds.max[0] - r.bounds.min[0]) as u64
                    * (r.bounds.max[1] - r.bounds.min[1]) as u64
            })
            .sum();
        let needed = u64::from(l.brief.capacity)
            .checked_mul(l.brief.min_unit_area_cm2)
            .ok_or("program area overflow")?;
        if area < needed {
            return Err(format!(
                "functional program area {area} below historical demand {needed}"
            ));
        }
    }
    // Foundation only under building footprint, no flat parcel or excavation.
    let bottom = i32::try_from((l.grade_min_cm - l.threshold_y).min(-60)).map_err(err)?;
    for s in &mut p.solids {
        if s.id.ends_with("/footing") {
            s.bounds.min[2] = bottom;
        }
    }
    let rise = i32::try_from(l.threshold_y - l.entrance.y).map_err(err)?;
    let steps = approach_steps(
        &mut p,
        rise,
        bottom,
        l.threshold_y,
        &l.approach_max_y1000_cm,
    )?;
    let center = l.design.width_cm * i32::from(l.design.sections) / 2;
    p.nodes
        .insert("101/outside".into(), [center, -400, steps[0].2]);
    for (name, point) in &mut p.nodes {
        if name != "101/outside" && point[1] < 0 && name.ends_with("approach") {
            point[2] = step_height(&steps, point[1]);
        }
    }
    for e in &mut p.portals {
        if e.from == "101/outside" || e.from.ends_with("approach") {
            for q in &mut e.waypoints {
                if q[1] < 0 {
                    q[2] = step_height(&steps, q[1]);
                }
            }
        }
    }
    panel::validate(&p)?;
    let mut seen = BTreeSet::new();
    let mut key = |stage, parent, slot| -> Result<Hash, String> {
        let id = ObjectKey {
            stage,
            parent,
            anchor: l.natural_anchor,
            birth_epoch: l.construction_epoch,
            slot,
        }
        .id(m)
        .map_err(err)?
        .bytes();
        if id == ZERO || !seen.insert(id) {
            return Err("duplicate semantic slot".into());
        }
        Ok(id)
    };
    let id = key(Stage::Building, l.id, 0)?;
    let mut components = Vec::new();
    let mut exterior_components = BTreeSet::new();
    let mut rooms = Vec::new();
    let mut room_ids = BTreeMap::new();
    let mut room_kinds = BTreeMap::new();
    let mut lo = [i64::MAX; 3];
    let mut hi = [i64::MIN; 3];
    for s in &p.solids {
        let bounds = box_c1(s.bounds, turn);
        let a = add(origin, cm(bounds.min))?;
        let b = add(origin, cm(bounds.max))?;
        vec3(a).validate(m).map_err(err)?;
        vec3(b).validate(m).map_err(err)?;
        let lot = l.footprint;
        if a[0] < lot.min.x || b[0] > lot.max.x || a[2] < lot.min.z || b[2] > lot.max.z {
            return Err("solid outside historical lot".into());
        }
        union(&mut lo, &mut hi, bounds);
        let cid = key(
            Stage::Component,
            id,
            super::slots::candidate_slot(Stage::Component, &s.id)?,
        )?;
        if [
            "-facade",
            "-end",
            "core-front",
            "core-rear",
            "roof-",
            "parapet-",
            "balcony-",
            "footing",
            "approach-slab",
        ]
        .iter()
        .any(|name| s.id.contains(name))
        {
            exterior_components.insert(cid);
        }
        let role = if s.id.contains("roof-") {
            4
        } else {
            super::role(s)
        };
        components.push(rec::Component {
            id: cid,
            role,
            material: super::material(s)?,
            bounds,
        });
    }
    for r in &p.rooms {
        let rid = key(
            Stage::Room,
            id,
            super::slots::candidate_slot(Stage::Room, &r.id)?,
        )?;
        let bounds = box_c1(r.bounds, turn);
        union(&mut lo, &mut hi, bounds);
        room_ids.insert(r.id.clone(), rid);
        room_kinds.insert(rid, r.kind);
        rooms.push(rec::Room { id: rid, bounds });
    }
    let mut portals = Vec::new();
    let mut entry_paths = BTreeMap::new();
    for e in &p.portals {
        let from = *room_ids.get(&e.from).unwrap_or(&ZERO);
        let to = *room_ids.get(&e.to).unwrap_or(&ZERO);
        if from == ZERO && to == ZERO {
            continue;
        }
        let (kind, opening) = if let Some(name) = &e.opening {
            let o = p
                .openings
                .iter()
                .find(|o| &o.id == name)
                .ok_or("missing opening")?;
            (1, box_c1(o.bounds, turn))
        } else {
            let mut a = [i64::MAX; 3];
            let mut b = [i64::MIN; 3];
            for &q in &e.waypoints {
                let v = local(q, turn);
                union(
                    &mut a,
                    &mut b,
                    aabb(
                        [v[0] - 30, v[1], v[2] - 30],
                        [v[0] + 30, v[1] + 175, v[2] + 30],
                    ),
                );
            }
            (
                if p.nodes[&e.from][2] != p.nodes[&e.to][2] {
                    2
                } else {
                    4
                },
                aabb(a, b),
            )
        };
        let label = format!("{}->{}", e.from, e.to);
        let pid = key(
            Stage::Portal,
            id,
            super::slots::candidate_slot(Stage::Portal, &label)?,
        )?;
        let mut waypoints = vec![vec3(local(p.nodes[&e.from], turn))];
        waypoints.extend(e.waypoints.iter().map(|&q| vec3(local(q, turn))));
        waypoints.push(vec3(local(p.nodes[&e.to], turn)));
        if from == ZERO && kind == 1 {
            let door_x = e
                .waypoints
                .first()
                .ok_or("exterior door waypoint missing")?[0];
            let first_mid = (steps[0].0 + steps[0].1) / 2;
            let mut path = vec![[center, -400, -rise], [center, first_mid, steps[0].2]];
            for &(start, end, top) in &steps {
                path.push([door_x, (start + end) / 2, top]);
            }
            path.push([door_x, 0, 0]);
            let mut global = l.approach.clone();
            for point in path {
                let v = vec3(add(origin, local(point, turn))?);
                if global.last() != Some(&v) {
                    global.push(v);
                }
            }
            entry_paths.insert(pid, global);
            // The runtime portal uses the same staircase and boundary point.
            waypoints = vec![vec3(local([center, first_mid, steps[0].2], turn))];
            waypoints.extend(
                steps
                    .iter()
                    .map(|&(a, b, top)| vec3(local([door_x, (a + b) / 2, top], turn))),
            );
            waypoints.push(vec3(local([door_x, 0, 0], turn)));
            waypoints.push(vec3(local(p.nodes[&e.to], turn)));
            waypoints.dedup();
        }
        portals.push(rec::Portal {
            id: pid,
            from,
            to,
            opening,
            kind,
            blocked: false,
            waypoints,
        });
    }
    components.sort_by_key(|c| c.id);
    rooms.sort_by_key(|r| r.id);
    portals.sort_by_key(|p| p.id);
    Ok(BuildingDraft {
        plan: rec::BuildingPlan {
            id,
            parcel: l.id,
            history: l.construction,
            origin: vec3(origin),
            bounds: aabb(lo, hi),
            typology: l.design.kind as u16,
            floors: l.design.floors,
            components,
            rooms,
            portals,
        },
        source_building: l.source_building,
        state_event: l.state_event,
        exterior_components,
        entry_paths,
        room_kinds,
        road: l.road,
        approach: l.approach.clone(),
        maintenance: l.maintenance,
        abandoned: l.abandoned,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use strata_world::fixture::dev_manifest;

    fn data() -> (Manifest, Vec<Lot>, Vec<Street>, BTreeMap<Hash, EventRef>) {
        let m = dev_manifest([42; 32]);
        let briefs = [
            (design::Purpose::Housing, design::Technology::LowRise, 2),
            (design::Purpose::Housing, design::Technology::Panel, 8),
            (design::Purpose::Housing, design::Technology::Panel, 14),
            (
                design::Purpose::Housing,
                design::Technology::AdvancedFrame,
                28,
            ),
            (design::Purpose::School, design::Technology::Frame, 20),
            (design::Purpose::Workshop, design::Technology::Frame, 30),
        ];
        let mut lots = Vec::new();
        let mut points = Vec::new();
        let mut events = BTreeMap::new();
        for (i, (purpose, technology, capacity)) in briefs.into_iter().enumerate() {
            let x = (i as i64 - 3) * 3600;
            let id = [(i + 1) as u8; 32];
            let event = [(i + 21) as u8; 32];
            let source_building = [(i + 41) as u8; 32];
            events.insert(
                event,
                EventRef {
                    subject: source_building,
                    epoch: (i + 1) as u32,
                    construction: true,
                },
            );
            let road = vec3([x, 100, -500]);
            points.push(road);
            let footprint = aabb([x - 1700, 0, 0], [x + 1700, 1000, 3600]);
            let entrance = vec3([x, 100, 0]);
            let brief = design::Brief {
                purpose,
                technology,
                capacity,
                min_unit_area_cm2: if i < 4 { 500_000 } else { 60_000 },
                gross_area_budget_cm2: 100_000_000,
                max_storeys: 16,
                max_height_cm: 5000,
                max_span_cm: 3000,
                max_sections: 1,
                access_width_cm: 300,
                lineage: event,
            };
            let design = design::choose(footprint, entrance, &brief).unwrap();
            lots.push(Lot {
                id,
                construction: event,
                source_building,
                state_event: event,
                road: [80; 32],
                birth_epoch: (i + 1) as u32,
                construction_epoch: (i + 1) as u32,
                retirement_epoch: None,
                brief,
                program: purpose,
                design,
                footprint,
                entrance,
                threshold_y: 100,
                approach_max_y1000_cm: vec![100_000],
                natural_anchor: vec3([x, 50, 1800]),
                grade_min_cm: 40,
                grade_max_cm: 100,
                maintenance: 500,
                abandoned: i == 5,
                approach: vec![road, vec3([x, 100, 0])],
            });
        }
        (
            m,
            lots,
            vec![Street {
                id: [80; 32],
                points,
            }],
            events,
        )
    }
    #[test]
    fn chronological_lots_and_geometry() {
        let (m, lots, roads, events) = data();
        let early = District::new(&m, 2, lots.clone(), roads.clone(), &events).unwrap();
        assert_eq!(early.metrics().lots, 2);
        assert!(early.building(&m, [3; 32]).is_err());
        let d = District::new(&m, 6, lots, roads, &events).unwrap();
        assert_eq!(d.metrics().by_kind, [1; 6]);
        assert_eq!(d.metrics().abandoned, 1);
        assert_eq!(d.metrics().storeys, 28);
        assert_eq!(d.near(-10800, 0, 100).unwrap(), vec![[1; 32]]);
        let mut all = BTreeSet::new();
        for i in 1..=6 {
            let b = d.building(&m, [i; 32]).unwrap();
            assert!(all.insert(b.plan.id));
            assert_eq!(b.plan.history, [(i + 20); 32]);
            assert_eq!(b.collision_bounds().count(), b.plan.components.len());
            assert!(!b.chunk_coverage().unwrap().is_empty());
            assert!(!b.exterior_components.is_empty());
            assert!(b.plan.rooms.len() >= 3 && !b.plan.portals.is_empty());
            for c in &b.plan.components {
                assert!(all.insert(c.id));
            }
            assert_eq!(b.plan, d.building(&m, [i; 32]).unwrap().plan);
        }
    }
    #[test]
    fn rejects_overlap_missing_lineage_and_disconnected_road() {
        let (m, lots, roads, events) = data();
        let mut bad = lots.clone();
        bad[1].footprint = bad[0].footprint;
        bad[1].entrance = bad[0].entrance;
        bad[1].natural_anchor = bad[0].natural_anchor;
        bad[1].approach = bad[0].approach.clone();
        assert!(District::new(&m, 6, bad, roads.clone(), &events).is_err());
        assert!(District::new(&m, 6, lots.clone(), roads.clone(), &BTreeMap::new()).is_err());
        let mut broken = roads.clone();
        broken.push(Street {
            id: [81; 32],
            points: vec![vec3([90000, 100, 0]), vec3([91000, 100, 0])],
        });
        assert!(District::new(&m, 6, lots, broken, &events).is_err());
    }
    #[test]
    fn order_and_retirement() {
        let (m, mut lots, roads, events) = data();
        lots[0].retirement_epoch = Some(4);
        let a = District::new(&m, 6, lots.clone(), roads.clone(), &events).unwrap();
        lots.reverse();
        let b = District::new(&m, 6, lots, roads, &events).unwrap();
        assert_eq!(a.metrics(), b.metrics());
        assert_eq!(a.metrics().lots, 5);
        assert!(a.lot([1; 32]).is_none());
        assert_eq!(a.near(0, 0, 30000).unwrap(), b.near(0, 0, 30000).unwrap());
        assert_eq!(
            a.building(&m, [4; 32]).unwrap().plan,
            b.building(&m, [4; 32]).unwrap().plan
        );
    }
    #[test]
    fn replacement_and_decay_have_correct_identity() {
        let (m, mut lots, roads, mut events) = data();
        let base = District::new(&m, 6, lots.clone(), roads.clone(), &events)
            .unwrap()
            .building(&m, [1; 32])
            .unwrap();
        events.insert(
            [90; 32],
            EventRef {
                subject: lots[0].source_building,
                epoch: 6,
                construction: false,
            },
        );
        lots[0].state_event = [90; 32];
        lots[0].maintenance = 100;
        let decayed = District::new(&m, 6, lots.clone(), roads.clone(), &events)
            .unwrap()
            .building(&m, [1; 32])
            .unwrap();
        assert_eq!(base.plan, decayed.plan);
        assert_ne!(base.state_event, decayed.state_event);
        lots[0].construction_epoch = 5;
        lots[0].construction = [91; 32];
        lots[0].state_event = [91; 32];
        lots[0].source_building = [92; 32];
        events.insert(
            [91; 32],
            EventRef {
                subject: [92; 32],
                epoch: 5,
                construction: true,
            },
        );
        let replacement = District::new(&m, 6, lots, roads, &events)
            .unwrap()
            .building(&m, [1; 32])
            .unwrap();
        assert_eq!(base.plan.parcel, replacement.plan.parcel);
        assert_ne!(base.plan.id, replacement.plan.id);
        assert_ne!(base.plan.history, replacement.plan.history);
    }
    #[test]
    fn actual_boundary_is_not_raised_with_threshold() {
        let (m, mut lots, roads, events) = data();
        lots[0].grade_max_cm = 132;
        lots[0].threshold_y = 132;
        lots[0].approach_max_y1000_cm = vec![104_001, 110_000, 120_000, 130_000, 132_000];
        let original = lots[0].entrance;
        let b = District::new(&m, 6, lots, roads, &events)
            .unwrap()
            .building(&m, [1; 32])
            .unwrap();
        assert_eq!(b.plan.origin.y, 132);
        assert_eq!(b.approach.last(), Some(&original));
        assert_eq!(b.entry_paths.len(), 2);
        for path in b.entry_paths.values() {
            assert!(path.contains(&original));
            assert_eq!(path.last().unwrap().y, 132);
            assert!(path.windows(2).all(|p| p[1].y - p[0].y <= 10));
        }
    }
}
