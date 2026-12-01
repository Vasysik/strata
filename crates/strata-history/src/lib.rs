//! Historical producer. A03 supplies shared TerrainSample values; no terrain generator or codec here.
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap};
use strata_core::{Hash, Manifest};
use strata_math::{Grid, Vec3};
use strata_world::{edge_id, grid_id, ObjectKey, Stage};
use strata_world::records::TerrainSample;
pub const STEP_CM: i64 = 25_000;
pub type Cell = (i64, i64);
pub type Region = (i64, i64);
pub const YEARS: [u32; 7] = [0, 20, 45, 70, 95, 120, 155];
pub const ERAS: [&str; 7] = ["Nature", "Settlement", "Industry", "Rail and panel housing", "Urban expansion", "Megastructure", "Decline"];
#[derive(Clone, Copy)]
pub struct Sample {
    pub x: i64,
    pub y: i64,
    pub natural_cm: i64,
    pub slope_permille: u32,
    pub flood_risk: u16,
    pub suitability: u16,
    pub minerals: u16,
    pub water: bool,
}
impl Sample {
    fn from_query(x: i64, z: i64, s: TerrainSample) -> Self {
        Self {
            x, y: z, natural_cm: s.natural_y, slope_permille: s.slope_permille,
            flood_risk: s.flood_risk, suitability: s.suitability,
            // Resource enum from A03, not a physical reserve estimate.
            minerals: if s.resource == 2 { 1000 } else if s.resource == 1 { 250 } else { 0 },
            water: s.water_y.is_some() || s.biome != 1,
        }
    }
}

pub fn id(m: &Manifest, stage: Stage, parent: Hash, anchor: Vec3, epoch: u32, slot: u64) -> Hash {
    ObjectKey { stage, parent, anchor, birth_epoch: epoch, slot }.id(m).expect("bounded reference region").bytes()
}
pub fn anchor(s: &Sample) -> Vec3 {
    Vec3 { x: s.x * STEP_CM, y: s.natural_cm, z: s.y * STEP_CM }
}
pub fn region(p: Cell) -> Region {
    (p.0.div_euclid(16), p.1.div_euclid(16))
}
pub fn land(s: &Sample) -> bool {
    !s.water && s.flood_risk < 800 && s.slope_permille <= 160
}
fn neighbors(p: Cell) -> [Cell; 4] {
    [(p.0 - 1, p.1), (p.0, p.1 - 1), (p.0, p.1 + 1), (p.0 + 1, p.1)]
}
fn route(m: &Manifest, map: &BTreeMap<Cell, Sample>, start: Cell, end: Cell, rail: bool) -> Option<Vec<Cell>> {
    let node_id = |p: Cell| {
        let a = anchor(&map[&p]);
        // One 250m sample per canonical 100m chunk; no new semantic object/slot.
        grid_id(Grid::Chunk, m, a.x.div_euclid(10_000), a.z.div_euclid(10_000)).unwrap()
    };
    let mut heap = BinaryHeap::from([Reverse((0u64, node_id(start), start))]);
    let mut dist = BTreeMap::from([(start, 0u64)]);
    let mut prev = BTreeMap::new();
    while let Some(Reverse((cost, _, p))) = heap.pop() {
        if dist.get(&p) != Some(&cost) {
            continue;
        }
        if p == end {
            let mut path = vec![p];
            while *path.last()? != start {
                path.push(*prev.get(path.last()?)?);
            }
            path.reverse();
            return Some(path);
        }
        for q in neighbors(p) {
            let Some(s) = map.get(&q).filter(|s| land(s)) else { continue };
            let rise = s.natural_cm.abs_diff(map[&p].natural_cm);
            if rise > if rail { 1500 } else { 3500 } {
                continue;
            }
            let next = cost + 100 + rise / if rail { 5 } else { 15 } + u64::from(s.flood_risk) / 10;
            if dist.get(&q).is_none_or(|&d| next < d || (next == d && prev.get(&q).is_some_and(|&old| node_id(p) < node_id(old)))) {
                dist.insert(q, next);
                prev.insert(q, p);
                heap.push(Reverse((next, node_id(q), q)));
            }
        }
    }
    None
}
pub struct Landscape {
    pub cells: BTreeMap<Cell, Sample>,
    pub sites: [Cell; 2],
    pub road: Vec<Cell>,
    pub rail: Option<Vec<Cell>>,
}
pub fn landscape(m: &Manifest, query: &impl Fn(i64, i64) -> Result<TerrainSample, String>) -> Result<Landscape, String> {
    // Exactly the reference pair (-1,0),(0,0), no search into another region.
    {
        let mut cells = BTreeMap::new();
        for z in 0..16 {
            for x in -16..16 {
                let q = query(x * STEP_CM, z * STEP_CM)?;
                let s = Sample::from_query(x, z, q);
                cells.insert((x, z), s);
            }
        }
        let mut candidates = [Vec::new(), Vec::new()];
        for (&p, s) in &cells {
            if land(s) && s.suitability > 100 && p.0 != 0 && p.0 != 16 && p.1.rem_euclid(16) != 0 {
                candidates[usize::from(p.0 > 0)].push((Reverse(s.suitability), p));
            }
        }
        for group in &mut candidates {
            group.sort_unstable();
            group.truncate(12);
        }
        for &(_, a) in &candidates[0] {
            for &(_, b) in &candidates[1] {
                if let Some(road) = route(m, &cells, a, b, false) {
                    let rail = route(m, &cells, a, b, true);
                    if rail.is_none() {
                        continue;
                    }
                    let reserved: BTreeSet<_> = road.iter().chain(rail.iter().flatten()).copied().collect();
                    let viable = [a, b].iter().all(|&site| neighbors(site).iter().any(|q| {
                        region(*q) == region(site) && q.0.rem_euclid(16) != 0 && q.1.rem_euclid(16) != 0 && !reserved.contains(q) && cells.get(q).is_some_and(land)
                    }) && cells.iter().filter(|(p, s)| {
                        region(**p) == region(site) && land(s) && !reserved.contains(*p)
                            && p.0.rem_euclid(16) != 0 && p.1.rem_euclid(16) != 0
                            && neighbors(**p).iter().any(|q| road.contains(q))
                    }).count() >= 4);
                    if viable {
                        return Ok(Landscape { cells, sites: [a, b], road, rail });
                    }
                }
            }
        }
    }
    Err("no suitable connected A03 pair for this seed; no fabricated terrain".into())
}
#[derive(Clone, Debug)]
pub struct Event {
    pub id: Hash,
    pub subject: Hash,
    pub parcel: Option<Hash>,
    pub at: Vec3,
    pub epoch: u32,
    pub kind: u16,
    pub cause: u16,
    pub prev: Vec<Hash>,
    pub stage: u32,
    pub maintenance: u16,
    pub abandoned: bool,
}
#[derive(Clone, Debug)]
pub struct Parcel {
    pub id: Hash,
    pub history: Hash,
    pub road: Hash,
    pub cell: Cell,
    pub at: Vec3,
    pub entry: Vec3,
    pub road_at: Vec3,
    pub epoch: u32,
    pub built: u32,
    pub typology: u16, // 1 panel-nine; 2/3/4 experimental cottage/factory/mega.
    pub grade: i32,
    pub maintenance: u16,
    pub abandoned: bool,
    pub capacity: u32,
}
#[derive(Clone, Copy, Debug, Default)]
pub struct Economy {
    pub stock: u32,
    pub deposit: u32,
    pub population: u32,
    pub housing: u32,
    pub jobs: u32,
    pub mined: u32,
    pub imported: u32,
    pub exported: u32,
    pub consumed: u32,
    pub migration: i32,
    pub freight: u32,
    pub maintenance: u16,
    pub land_available: u32,
}
pub struct History {
    pub world: Hash,
    pub towns: [Hash; 2],
    pub edge: Hash,
    pub trunk: Hash,
    pub rail: Hash,
    pub events: Vec<Event>,
    pub parcels: Vec<Vec<Parcel>>,
    pub economics: Vec<[Economy; 2]>,
}
fn event(m: &Manifest, subject: (Hash, Option<Hash>), at: Vec3, epoch: u32, reason: (u16, u16), prev: Option<Hash>, state: (u16, bool)) -> Event {
    let (subject, parcel) = subject;
    let (kind, cause) = reason;
    let (maintenance, abandoned) = state;
    let stage = match kind {
        3 => 4,
        4 => 5,
        5 => 6,
        _ if parcel.is_some() => 7,
        _ => 3,
    };
    Event { id: id(m, Stage::HistoryEvent, subject, at, epoch, u64::from(kind) << 32), subject, parcel, at, epoch, kind, cause, prev: prev.into_iter().collect(), stage, maintenance, abandoned }
}
pub fn simulate(
    m: &Manifest,
    l: &Landscape,
    reverse: bool,
    query: &impl Fn(i64, i64) -> Result<TerrainSample, String>,
    validate_panel: &impl Fn(&Parcel) -> bool,
) -> Result<History, String> {
    let regions = l.sites.map(region);
    let edge = edge_id(m, Grid::Region, regions[0], regions[1]).expect("adjacent pair");
    let site_at = l.sites.map(|p| anchor(&l.cells[&p]));
    let town = std::array::from_fn::<_, 2, _>(|i| id(m, Stage::Settlement, grid_id(Grid::Region, m, regions[i].0, regions[i].1).unwrap(), site_at[i], 1, 0));
    let trunk = id(m, Stage::TrunkRoute, edge, site_at[0], 2, 0);
    let rail = id(m, Stage::TrunkRoute, edge, site_at[0], 3, 1);
    let reserved: BTreeSet<_> = l.road.iter().chain(l.rail.iter().flatten()).copied().collect();
    let mut events = Vec::new();
    let mut parcels: Vec<Parcel> = Vec::new();
    let mut frames = vec![Vec::new()];
    let mut economy = [Economy::default(); 2];
    let initial: [u32; 2] = std::array::from_fn(|i| l.cells.iter().filter(|(p, s)| region(**p) == regions[i] && land(s)).map(|(_, s)| u32::from(s.minerals) / 50).sum());
    let mut ore = initial;
    for i in 0..2 {
        economy[i].deposit = initial[i];
    }
    let mut last = [[0; 32]; 2];
    let mut economics = vec![economy];
    let mut trunk_event = None;
    let mut rail_event = None;
    for epoch in 1..=6u32 {
        if epoch == 2 || epoch == 3 {
            let subject = if epoch == 2 { trunk } else { rail };
            let mut e = event(m, (subject, None), site_at[0], epoch, (3, 4), Some(last[0]), (1000, false));
            e.prev.push(last[1]);
            if let Some(p) = trunk_event {
                e.prev.push(p);
            }
            e.prev.sort_unstable();
            e.prev.dedup();
            if epoch == 2 { trunk_event = Some(e.id); } else { rail_event = Some(e.id); }
            events.push(e);
        }
        let old = economy;
        let mut mined = [0; 2];
        for i in 0..2 {
            if (2..=5).contains(&epoch) {
                mined[i] = ore[i].min(30 + epoch * 10);
                ore[i] -= mined[i];
            }
        }
        // One edge-owned shipment. Debit and credit applied to the same epoch.
        let shipment = if (2..=5).contains(&epoch) { mined[0].saturating_sub(mined[1] / 2).min(20) } else { 0 };
        let order = if reverse { [1, 0] } else { [0, 1] };
        for i in order {
            let current = &mut economy[i];
            current.mined = mined[i];
            current.deposit = ore[i];
            current.imported = if i == 1 { shipment } else { 0 };
            current.exported = if i == 0 { shipment } else { 0 };
            current.freight = current.imported + current.exported;
            current.maintenance = if epoch == 6 { 150 } else { 1000 };
            current.stock = old[i].stock + mined[i] + current.imported - current.exported;
            current.consumed = current.stock.min(if epoch == 6 { 0 } else { epoch * 12 });
            current.stock -= current.consumed;
            let demand = if epoch == 6 { old[i].population / 5 } else { 30 + current.consumed * 5 + epoch * 35 };
            let typology = match epoch { 1 => 2, 2 => 3, 3 | 4 => 1, 5 => 4, _ => 0 };
            let prev = if epoch > 1 { Some(last[i]) } else { None };
            let town_event = event(m, (town[i], None), site_at[i], epoch,
                (if epoch == 2 && mined[i] > 0 { 2 } else if epoch == 6 { 8 } else { 1 },
                 if epoch == 1 { 1 } else if epoch == 2 && mined[i] > 0 { 3 } else if epoch == 6 { 5 } else { 2 }),
                prev, (if epoch == 6 { 150 } else { 1000 }, epoch == 6));
            last[i] = town_event.id;
            events.push(town_event);
            if epoch == 5 && i == 0 && demand > old[i].housing {
                if let Some(p) = parcels.iter_mut().filter(|p| region(p.cell) == regions[i] && p.typology == 1).min_by_key(|p| p.id) {
                    let e = event(m, (p.id, Some(p.id)), p.at, epoch, (7, 7), Some(p.history), (1000, false));
                    p.history = e.id;
                    p.typology = 4;
                    p.built = epoch;
                    p.capacity = 240;
                    events.push(e);
                }
            }
            if typology != 0 && epoch != 5 && (epoch == 1 || (epoch == 2 && mined[i] > 0) || (epoch >= 3 && demand > old[i].housing)) {
                let occupied: BTreeSet<_> = parcels.iter().map(|p| p.cell).collect();
                let mut options = Vec::new();
                for (&p, s) in &l.cells {
                    if region(p) != regions[i] || !land(s) || occupied.contains(&p) || reserved.contains(&p) || p.0.rem_euclid(16) == 0 || p.1.rem_euclid(16) == 0 {
                        continue;
                    }
                    let access = if epoch == 1 { std::slice::from_ref(&l.sites[i]) } else { &l.road[..] };
                    for q in neighbors(p) {
                        if access.contains(&q) {
                            options.push((Reverse(s.suitability), p, q));
                        }
                    }
                }
                options.sort_unstable();
                let mut chosen = None;
                for (_, p, q) in options {
                    let at = anchor(&l.cells[&p]);
                    let road_at = anchor(&l.cells[&q]);
                    let ex = at.x + (q.0 - p.0) * 1200;
                    let ez = at.z + (q.1 - p.1) * 1200;
                    let natural_entry = query(ex, ez)?;
                    let grade = (natural_entry.natural_y - at.y).clamp(-100, 100) as i32;
                    let entry = Vec3 { x: ex, y: at.y + i64::from(grade), z: ez };
                    let parcel_id = id(m, Stage::Parcel, town[i], at, epoch, 0);
                    let local = id(m, Stage::LocalRoute, town[i], entry, epoch, 0);
                    let candidate = Parcel {
                        id: parcel_id, history: [0; 32], road: local, cell: p,
                        at, entry, road_at, epoch, built: epoch, typology, grade,
                        maintenance: 1000, abandoned: false,
                        capacity: match typology { 1 => 108, 2 => 40, 4 => 240, _ => 0 },
                    };
                    // A03 owns engineering evaluation. A panel must pass the
                    // actual provider's grade/approach gate before allocation.
                    if typology == 1 && !validate_panel(&candidate) {
                        continue;
                    }
                    chosen = Some(candidate);
                    break;
                }
                if let Some(mut candidate) = chosen {
                    let (parcel_id, local, at, entry) = (candidate.id, candidate.road, candidate.at, candidate.entry);
                    let mut street = event(m, (local, None), entry, epoch, (4, 4), Some(last[i]), (1000, false));
                    if let Some(trunk) = trunk_event {
                        street.prev.push(trunk);
                    }
                    street.prev.sort_unstable();
                    street.prev.dedup();
                    let allocation = event(m, (parcel_id, Some(parcel_id)), at, epoch, (5, 4), Some(street.id), (1000, false));
                    let mut e = event(m, (parcel_id, Some(parcel_id)), at, epoch, (6, if epoch == 2 { 3 } else { 2 }), Some(allocation.id), (1000, false));
                    events.push(allocation);
                    if let Some(rail) = rail_event {
                        e.prev.push(rail);
                    }
                    e.prev.sort_unstable();
                    e.prev.dedup();
                    events.push(street);
                    candidate.history = e.id;
                    parcels.push(candidate);
                    events.push(e);
                }
            }
            if epoch == 6 {
                for p in parcels.iter_mut().filter(|p| region(p.cell) == regions[i]) {
                    let e = event(m, (p.id, Some(p.id)), p.at, epoch, (9, 5), Some(p.history), (150, true));
                    p.history = e.id;
                    p.maintenance = 150;
                    p.abandoned = true;
                    events.push(e);
                }
            }
            current.housing = parcels.iter().filter(|p| region(p.cell) == regions[i]).map(|p| p.capacity).sum();
            current.population = demand.min(current.housing);
            current.jobs = (current.consumed * 4 + 12).min(current.population);
            current.migration = current.population as i32 - old[i].population as i32;
            let occupied: BTreeSet<_> = parcels.iter().map(|p| p.cell).collect();
            current.land_available = l.cells.iter().filter(|(p, s)| region(**p) == regions[i] && land(s) && !occupied.contains(*p) && !reserved.contains(*p)).count() as u32;
        }
        let mut frame = parcels.clone();
        frame.sort_by_key(|p| p.id);
        frames.push(frame);
        economics.push(economy);
    }
    events.sort_by_key(|e| (e.epoch, e.stage, e.id));
    Ok(History { world: m.world_id().bytes(), towns: town, edge, trunk, rail, events, parcels: frames, economics })
}
