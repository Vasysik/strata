//! S1 bridge: root A01 identity, A03 typed natural queries, external committed manifest.
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap};
use std::fmt::Write as _;
use strata_core::{hex, Hash, Manifest};
use strata_math::{Aabb, Grid, Vec3};
use strata_world::{edge_id, grid_id, ObjectKey, RegionKey, Stage};
use strata_world::records::{HistoryEvent, HistoryGraph, ParcelPlan, GradeOverlay as GradeBody, TerrainTile, TerrainRequest, TerrainSample};
use strata_a03_terrain::c1::{BasinTerrain, GradeOverlay};
use strata_a03_c1::{basin, grade_from_shared, produce_query, produce_tile};
use strata_a03_terrain::STEP_CM;

type Cell = (i64, i64);
type Region = (i64, i64);
const YEARS: [u32; 7] = [0, 20, 45, 70, 95, 120, 155];
const ERAS: [&str; 7] = ["Nature", "Settlement", "Industry", "Rail and panel housing", "Urban expansion", "Megastructure", "Decline"];
const NAMESPACE: [u8; 16] = *b"STRATA-S1-DEV001";

fn read_manifest(path: &str, generator: &str, params: &str) -> Result<Manifest, String> {
    let bytes = std::fs::read(path).map_err(|e| e.to_string())?;
    let m = Manifest::decode(&bytes).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&std::fs::read(generator).map_err(|e| e.to_string())?).map_err(|e| format!("{e:?}"))?;
    let parameter_bytes = std::fs::read(params).map_err(|e| e.to_string())?;
    m.verify_parameters(&parameter_bytes).map_err(|e| format!("{e:?}"))?;
    let params = std::str::from_utf8(&parameter_bytes).map_err(|e| e.to_string())?;
    for (epoch, year) in YEARS.iter().enumerate() {
        for expected in [format!("epoch.{epoch}.year={year}"), format!("epoch.{epoch}.label={}", ERAS[epoch])] {
            if !params.lines().any(|line| line == expected) {
                return Err(format!("A04 parameter mismatch: {expected}"));
            }
        }
    }
    if m.genesis().namespace != NAMESPACE || m.genesis().final_epoch != 6 || m.genesis().seed != std::array::from_fn(|i| i as u8) {
        return Err("unsupported S1 development manifest".into());
    }
    Ok(m)
}

#[derive(Clone, Copy)]
struct Sample {
    x: i64,
    y: i64,
    natural_cm: i64,
    slope_permille: u32,
    flood_risk: u16,
    suitability: u16,
    minerals: u16,
    water: bool,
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

fn id(m: &Manifest, stage: Stage, parent: Hash, anchor: Vec3, epoch: u32, slot: u64) -> Hash {
    ObjectKey { stage, parent, anchor, birth_epoch: epoch, slot }.id(m).expect("bounded reference region").bytes()
}
fn anchor(s: &Sample) -> Vec3 {
    Vec3 { x: s.x * STEP_CM, y: s.natural_cm, z: s.y * STEP_CM }
}
fn region(p: Cell) -> Region {
    (p.0.div_euclid(16), p.1.div_euclid(16))
}
fn land(s: &Sample) -> bool {
    !s.water && s.flood_risk < 800 && s.slope_permille <= 160
}
fn neighbors(p: Cell) -> [Cell; 4] {
    [(p.0 - 1, p.1), (p.0, p.1 - 1), (p.0, p.1 + 1), (p.0 + 1, p.1)]
}
fn route(m: &Manifest, map: &BTreeMap<Cell, Sample>, start: Cell, end: Cell, rail: bool) -> Option<Vec<Cell>> {
    let node_id = |p: Cell| {
        let r = region(p);
        id(m, Stage::TrunkRoute, grid_id(Grid::Region, m, r.0, r.1).unwrap(), anchor(&map[&p]), 0, 0x100)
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
            let rise = i64::from(s.natural_cm).abs_diff(map[&p].natural_cm);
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
struct Landscape {
    cells: BTreeMap<Cell, Sample>,
    sites: [Cell; 2],
    road: Vec<Cell>,
    rail: Option<Vec<Cell>>,
    terrain: BasinTerrain,
}
fn landscape(m: &Manifest) -> Result<Landscape, String> {
    let terrain = basin(m).map_err(|e| format!("{e:?}"))?;
    // Exactly the reference pair (-1,0),(0,0), no search into another region.
    {
        let mut cells = BTreeMap::new();
        for z in 0..16 {
            for x in -16..16 {
                let q = produce_query(m, &terrain, TerrainRequest { x: x * STEP_CM, z: z * STEP_CM, epoch: 0, layer: 0 }, None).map_err(|e| format!("{e:?}"))?.sample;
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
                        return Ok(Landscape { cells, sites: [a, b], road, rail, terrain });
                    }
                }
            }
        }
    }
    Err("no suitable connected A03 pair for this seed; no fabricated terrain".into())
}
#[derive(Clone, Debug)]
struct Event {
    id: Hash,
    subject: Hash,
    parcel: Option<Hash>,
    at: Vec3,
    epoch: u32,
    kind: u16,
    cause: u16,
    prev: Vec<Hash>,
    stage: u32,
    maintenance: u16,
    abandoned: bool,
}
#[derive(Clone, Debug)]
struct Parcel {
    id: Hash,
    history: Hash,
    road: Hash,
    cell: Cell,
    at: Vec3,
    entry: Vec3,
    road_at: Vec3,
    epoch: u32,
    built: u32,
    typology: u16, // 1 panel-nine; 2/3/4 experimental cottage/factory/mega.
    grade: i32,
    maintenance: u16,
    abandoned: bool,
    capacity: u32,
}
#[derive(Clone, Copy, Debug, Default)]
struct Economy {
    stock: u32,
    deposit: u32,
    population: u32,
    housing: u32,
    jobs: u32,
    mined: u32,
    imported: u32,
    exported: u32,
    consumed: u32,
    migration: i32,
    freight: u32,
    maintenance: u16,
    land_available: u32,
}
struct History {
    world: Hash,
    towns: [Hash; 2],
    edge: Hash,
    trunk: Hash,
    rail: Hash,
    events: Vec<Event>,
    parcels: Vec<Vec<Parcel>>,
    economics: Vec<[Economy; 2]>,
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
    Event { id: id(m, Stage::HistoryEvent, subject, at, epoch, u64::from(kind)), subject, parcel, at, epoch, kind, cause, prev: prev.into_iter().collect(), stage, maintenance, abandoned }
}
fn simulate(m: &Manifest, l: &Landscape, reverse: bool) -> History {
    let regions = l.sites.map(region);
    let edge = edge_id(m, Grid::Region, regions[0], regions[1]).expect("adjacent pair");
    let site_at = l.sites.map(|p| anchor(&l.cells[&p]));
    let town = std::array::from_fn::<_, 2, _>(|i| id(m, Stage::Settlement, grid_id(Grid::Region, m, regions[i].0, regions[i].1).unwrap(), site_at[i], 1, 0));
    let trunk = id(m, Stage::TrunkRoute, grid_id(Grid::Region, m, regions[0].0, regions[0].1).unwrap(), site_at[0], 2, 0);
    let rail = id(m, Stage::TrunkRoute, grid_id(Grid::Region, m, regions[0].0, regions[0].1).unwrap(), site_at[0], 3, 1);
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
                if let Some(&(_, p, q)) = options.first() {
                    let at = anchor(&l.cells[&p]);
                    let road_at = anchor(&l.cells[&q]);
                    let ex = at.x + (q.0 - p.0) * 1200;
                    let ez = at.z + (q.1 - p.1) * 1200;
                    let natural_entry = l.terrain.query(m.world_id().bytes(), ex, ez, 0, 0).expect("parcel within A03 basin");
                    let grade = (natural_entry.natural_y - at.y).clamp(-100, 100) as i32;
                    let entry = Vec3 { x: ex, y: at.y + i64::from(grade), z: ez };
                    let parcel_id = id(m, Stage::Parcel, town[i], at, epoch, 0);
                    let local = id(m, Stage::LocalRoute, town[i], entry, epoch, 0);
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
                    let capacity = match typology { 1 => 108, 2 => 40, 4 => 240, _ => 0 };
                    parcels.push(Parcel { id: parcel_id, history: e.id, road: local, cell: p, at, entry, road_at, epoch, built: epoch, typology, grade, maintenance: 1000, abandoned: false, capacity });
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
    History { world: m.world_id().bytes(), towns: town, edge, trunk, rail, events, parcels: frames, economics }
}
fn overlay(m: &Manifest, l: &Landscape, h: &History) -> Result<GradeOverlay, String> {
    let mut patches: Vec<_> = h.parcels[6].iter().map(|p| GradeBody {
        parcel: p.id, min_x: p.at.x - 1200, min_z: p.at.z - 1200,
        max_x: p.at.x + 1200, max_z: p.at.z + 1200, epoch: p.epoch, delta_cm: p.grade,
    }).collect();
    patches.sort_unstable_by_key(|p| (p.parcel, p.min_x, p.min_z, p.max_x, p.max_z, p.epoch, p.delta_cm));
    grade_from_shared(m, &l.terrain, 6, &patches).map_err(|e| format!("{e:?}"))
}

fn approach(l: &Landscape, h: &History, grade: &GradeOverlay, p: &Parcel) -> Option<Vec<Vec3>> {
    let mut points = Vec::new();
    let dx = p.entry.x - p.road_at.x;
    let dz = p.entry.z - p.road_at.z;
    let steps = (dx.unsigned_abs() + dz.unsigned_abs()).div_ceil(100).max(1) as i64;
    for i in 0..=steps {
        let x = p.road_at.x + dx * i / steps;
        let z = p.road_at.z + dz * i / steps;
        let s = l.terrain.query_with_grade(h.world, x, z, 6, 1, grade).ok()?;
        if s.water_y.is_some() || s.flood_risk >= 800 || s.slope_permille > 120 {
            return None;
        }
        let v = Vec3 { x, y: s.surface_y, z };
        if let Some(old) = points.last() {
            let old: &Vec3 = old;
            let run = (x - old.x).abs() + (z - old.z).abs();
            if (v.y - old.y).abs() * 1000 > run * 120 {
                return None;
            }
        }
        points.push(v);
    }
    let end = points.last()?;
    // A05 must agree actual entrance height; at most 5cm threshold step.
    if (end.y - p.entry.y).abs() > 5 {
        return None;
    }
    for dx in [-1100, 0, 1100] {
        for dz in [-1100, 0, 1100] {
            let s = l.terrain.query_with_grade(h.world, p.at.x + dx, p.at.z + dz, 6, 1, grade).ok()?;
            if s.water_y.is_some() || (s.surface_y - p.entry.y).abs() > 100 {
                return None;
            }
        }
    }
    Some(points)
}

fn selected<'a>(l: &Landscape, h: &'a History, grade: &GradeOverlay) -> Result<(&'a Parcel, Vec<Vec3>), String> {
    h.parcels[6].iter().filter(|p| p.typology == 1)
        .find_map(|p| approach(l, h, grade, p).map(|path| (p, path)))
        .ok_or_else(|| "S1 fixed pair has no panel-nine with sampled dry approach; revise shared manifest parameters, no fallback".into())
}

fn handoff(m: &Manifest, l: &Landscape, h: &History) -> Result<String, String> {
    let grade = overlay(m, l, h)?;
    let (p, path) = selected(l, h, &grade)?;
    let mut out = format!(r#"{{"world":"{}","manifest":"{}","parcel":"{}","history":"{}","road":"{}","grade_patches":["#, hex(&h.world), hex(&m.encode()), hex(&p.id), hex(&p.history), hex(&p.road));
    for (i, g) in grade.patches().iter().enumerate() {
        if i != 0 { out.push(','); }
        write!(out, r#"{{"parcel":"{}","min_x":{},"min_z":{},"max_x":{},"max_z":{},"epoch":{},"delta_cm":{}}}"#, hex(&g.parcel), g.min_x, g.min_z, g.max_x, g.max_z, g.epoch, g.delta_cm).unwrap();
    }
    out.push_str(r#"],"entrance":"#);
    out.push_str(&vec3(p.entry));
    out.push_str(r#","approach":["#);
    for (i, v) in path.into_iter().enumerate() {
        if i != 0 { out.push(','); }
        out.push_str(&vec3(v));
    }
    out.push_str(r#"],"engineered_tiles":["#);
    let mut first = true;
    for cz in (p.at.z - 1200).div_euclid(10_000)..=(p.at.z + 1200).div_euclid(10_000) {
        for cx in (p.at.x - 1200).div_euclid(10_000)..=(p.at.x + 1200).div_euclid(10_000) {
            let natural = l.terrain.tile(h.world, (cx, cz), 6, 0).map_err(|e| format!("{e:?}"))?;
            let engineered = l.terrain.tile_with_grade(h.world, (cx, cz), 6, &grade).map_err(|e| format!("{e:?}"))?;
            if !first { out.push(','); }
            first = false;
            write!(out, r#"{{"chunk":[{cx},{cz}],"step_cm":1000,"natural":{:?},"surface":{:?}}}"#, natural.heights, engineered.heights).unwrap();
        }
    }
    out.push_str("]}");
    Ok(out)
}

fn export_records(m: &Manifest, l: &Landscape, h: &History, dir: &std::path::Path) -> Result<(), String> {
    let grade = overlay(m, l, h)?;
    let (chosen, _) = selected(l, h, &grade)?;
    let write = |name: &str, bytes: &[u8]| std::fs::write(dir.join(name), bytes).map_err(|e| e.to_string());
    let by_id: BTreeMap<_, _> = h.events.iter().map(|e| (e.id, e)).collect();
    if by_id.len() != h.events.len() {
        return Err("duplicate semantic event ID".into());
    }
    let mut index = String::from("{\"graphs\":[");
    for (i, (rx, rz)) in [(-1, 0), (0, 0)].into_iter().enumerate() {
        // C1 current decoder requires predecessor closure. Include external
        // ancestor records verbatim, explicitly identify them in the index.
        let mut closure: BTreeSet<Hash> = h.events.iter()
            .filter(|e| e.at.x.div_euclid(400_000) == rx && e.at.z.div_euclid(400_000) == rz)
            .map(|e| e.id).collect();
        let mut stack: Vec<_> = closure.iter().copied().collect();
        while let Some(k) = stack.pop() {
            for p in &by_id[&k].prev {
                if closure.insert(*p) { stack.push(*p); }
            }
        }
        let graph = HistoryGraph {
            region: RegionKey { rx, rz },
            final_epoch: 6,
            events: h.events.iter().filter(|e| closure.contains(&e.id)).map(|e| HistoryEvent {
                id: e.id, epoch: e.epoch, stage: e.stage, kind: e.kind, subject: e.subject,
                anchor: e.at, predecessors: e.prev.clone(), cause: e.cause, parcel: e.parcel,
                maintenance: e.maintenance, abandoned: e.abandoned,
            }).collect(),
        };
        let bytes = graph.encode(m).map_err(|e| format!("{e:?}"))?;
        if HistoryGraph::decode(&bytes, m).map_err(|e| format!("{e:?}"))? != graph {
            return Err("history codec roundtrip mismatch".into());
        }
        let file = format!("history-{rx}-{rz}.bin");
        write(&file, &bytes)?;
        if i != 0 { index.push(','); }
        write!(index, r#"{{"file":"{}","region":[{rx},{rz}],"hash":"{}","external_event_ids":["#, file, hex(&graph.hash(m).map_err(|e| format!("{e:?}"))?)).unwrap();
        let external: Vec<_> = graph.events.iter().filter(|e| e.anchor.x.div_euclid(400_000) != rx || e.anchor.z.div_euclid(400_000) != rz).map(|e| quoted(e.id)).collect();
        index.push_str(&external.join(","));
        index.push_str("]}");
    }
    let (rx, rz) = region(chosen.cell);
    let parcel = ParcelPlan {
        id: chosen.id, region: RegionKey { rx, rz }, birth_epoch: chosen.epoch,
        history: chosen.history, footprint: Aabb {
            min: Vec3 { x: chosen.at.x - 1200, y: chosen.entry.y, z: chosen.at.z - 1200 },
            max: Vec3 { x: chosen.at.x + 1200, y: chosen.entry.y + 1, z: chosen.at.z + 1200 },
        }, entrance: chosen.entry, road: chosen.road, typology: 1,
        grade_delta_cm: chosen.grade, maintenance: chosen.maintenance, abandoned: chosen.abandoned,
    };
    let bytes = parcel.encode(m).map_err(|e| format!("{e:?}"))?;
    if ParcelPlan::decode(&bytes, m).map_err(|e| format!("{e:?}"))? != parcel {
        return Err("parcel codec roundtrip mismatch".into());
    }
    write("selected-parcel.bin", &bytes)?;
    write!(index, r#"],"world":"{}","selected_parcel":"{}","selected_history":"{}","parcel_hash":"{}","grade_bodies":["#, hex(&h.world), hex(&parcel.id), hex(&parcel.history), hex(&parcel.hash(m).map_err(|e| format!("{e:?}"))?)).unwrap();
    // A01 GradeOverlay has a local body codec, NOT a standalone C1 tag.
    for (i, g) in grade.patches().iter().enumerate() {
        let body = GradeBody { parcel: g.parcel, min_x: g.min_x, min_z: g.min_z, max_x: g.max_x, max_z: g.max_z, epoch: g.epoch, delta_cm: g.delta_cm };
        let bytes = body.encode_body(m).map_err(|e| format!("{e:?}"))?;
        if GradeBody::decode_body(&bytes, m).map_err(|e| format!("{e:?}"))? != body {
            return Err("grade body codec mismatch".into());
        }
        let name = format!("grade-{}.bin", hex(&g.parcel));
        write(&name, &bytes)?;
        if i != 0 { index.push(','); }
        write!(index, r#"{{"file":"{name}","sha256":"{}"}}"#, hex(&strata_core::commitment(&bytes))).unwrap();
    }
    index.push_str(r#"],"tiles":["#);
    let mut first = true;
    for cz in (chosen.at.z - 1200).div_euclid(10_000)..=(chosen.at.z + 1200).div_euclid(10_000) {
        for cx in (chosen.at.x - 1200).div_euclid(10_000)..=(chosen.at.x + 1200).div_euclid(10_000) {
            for layer in [0, 1] {
                let produced = produce_tile(m, &l.terrain, (cx, cz), 6, if layer == 0 { None } else { Some(&grade) }).map_err(|e| format!("{e:?}"))?;
                let tile = produced.tile;
                let bytes = produced.record;
                if TerrainTile::decode(&bytes, m).map_err(|e| format!("{e:?}"))? != tile {
                    return Err("terrain tile codec roundtrip mismatch".into());
                }
                let name = format!("tile-{cx}-{cz}-{layer}.bin");
                write(&name, &bytes)?;
                if !first { index.push(','); }
                first = false;
                write!(index, r#"{{"file":"{name}","hash":"{}"}}"#, hex(&produced.source_hash)).unwrap();
            }
        }
    }
    index.push_str("]}");
    write("records.json", index.as_bytes())?;
    write("manifest.bin", &m.encode())
}

fn vec3(v: Vec3) -> String {
    format!("[{},{},{}]", v.x, v.y, v.z)
}
fn quoted(id: Hash) -> String {
    format!("\"{}\"", hex(&id))
}
fn json(m: &Manifest, l: &Landscape, h: &History) -> String {
    let selection = overlay(m, l, h).and_then(|g| selected(l, h, &g).map(|(p, _)| (p.id, p.history))).ok();
    let mut out = format!(r#"{{"schema":"a04-s1-v2","manifest":"{}","world":{},"edge":{},"settlements":[{},{}],"selected_parcel":{},"selected_history":{},"macro_quality":"provisional","terrain":[ "#,
        hex(&m.encode()), quoted(h.world), quoted(h.edge), quoted(h.towns[0]), quoted(h.towns[1]),
        selection.map(|p| quoted(p.0)).unwrap_or_else(|| "null".into()), selection.map(|p| quoted(p.1)).unwrap_or_else(|| "null".into()));
    for (i, (&(x, z), s)) in l.cells.iter().enumerate() {
        if i > 0 { out.push(','); }
        write!(out, "[{x},{z},{},{},{},{}]", s.natural_cm, u8::from(land(s)), s.suitability, s.minerals).unwrap();
    }
    write!(out, r#"],"sites":{:?},"trunk":{{"id":{},"cells":["#, l.sites.map(|p| [p.0,p.1]), quoted(h.trunk)).unwrap();
    for (i, &(x,z)) in l.road.iter().enumerate() {
        if i > 0 { out.push(','); }
        write!(out,"[{x},{z}]").unwrap();
    }
    write!(out,r#"]}},"rail":{{"id":{},"cells":["#,quoted(h.rail)).unwrap();
    for (i, &(x,z)) in l.rail.iter().flatten().enumerate() {
        if i > 0 { out.push(','); }
        write!(out,"[{x},{z}]").unwrap();
    }
    out.push_str(r#"]},"events":["#);
    for (i,e) in h.events.iter().enumerate() {
        if i > 0 { out.push(','); }
        let predecessors = e.prev.iter().copied().map(quoted).collect::<Vec<_>>().join(",");
        write!(out,r#"{{"id":{},"subject":{},"parcel":{},"region":{:?},"anchor":{},"epoch":{},"stage":{},"kind":{},"cause":{},"predecessors":[{}],"maintenance":{},"abandoned":{}}}"#,quoted(e.id),quoted(e.subject),e.parcel.map(quoted).unwrap_or("null".into()),[e.at.x.div_euclid(400_000),e.at.z.div_euclid(400_000)],vec3(e.at),e.epoch,e.stage,e.kind,e.cause,predecessors,e.maintenance,e.abandoned).unwrap();
    }
    out.push_str(r#"],"epochs":["#);
    for (epoch, parcels) in h.parcels.iter().enumerate() {
        if epoch > 0 { out.push(','); }
        write!(out,r#"{{"epoch":{epoch},"name":"{}","year":{},"parcels":["#,ERAS[epoch],YEARS[epoch]).unwrap();
        for (i,p) in parcels.iter().enumerate() {
            if i > 0 { out.push(','); }
            let min = Vec3 { x:p.at.x-1200,y:p.entry.y,z:p.at.z-1200 };
            let max = Vec3 { x:p.at.x+1200,y:p.entry.y+1,z:p.at.z+1200 };
            write!(out,r#"{{"id":{},"history":{},"region":{:?},"birth_epoch":{},"footprint":[{},{}],"entrance":{},"road":{},"road_anchor":{},"typology":{},"c1_typology":{},"grade_delta_cm":{},"maintenance":{},"abandoned":{},"age_years":{},"abandonment_permille":{}}}"#,quoted(p.id),quoted(p.history),[region(p.cell).0,region(p.cell).1],p.epoch,vec3(min),vec3(max),vec3(p.entry),quoted(p.road),vec3(p.road_at),p.typology,if p.typology==1 {"1"}else{"null"},p.grade,p.maintenance,p.abandoned,YEARS[epoch]-YEARS[p.built as usize],if p.abandoned{1000}else{0}).unwrap();
        }
        out.push_str(r#"],"economy":["#);
        for (i,e) in h.economics[epoch].iter().enumerate() {
            if i > 0 { out.push(','); }
            write!(out,r#"{{"population":{},"jobs":{},"housing":{},"ore_stock":{},"deposit":{},"mined":{},"imported":{},"exported":{},"consumed":{},"migration":{},"freight":{},"maintenance":{},"land_available":{}}}"#,e.population,e.jobs,e.housing,e.stock,e.deposit,e.mined,e.imported,e.exported,e.consumed,e.migration,e.freight,e.maintenance,e.land_available).unwrap();
        }
        out.push_str("]}");
    }
    out.push_str("]}");
    out
}
fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 4 {
        return Err("usage: history MANIFEST.bin GENERATOR.txt PARAMS.txt OUTPUT_DIR".into());
    }
    let m = read_manifest(&args[0], &args[1], &args[2])?;
    let l = landscape(&m)?;
    let h = simulate(&m, &l, false);
    let handoff = handoff(&m, &l, &h)?;
    let dir = std::path::Path::new(&args[3]);
    std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    export_records(&m, &l, &h, dir)?;
    std::fs::write(dir.join("handoff.json"), handoff).map_err(|e| e.to_string())?;
    println!("{}", json(&m, &l, &h));
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn actual_a03_pair_and_causality() {
        let m = read_manifest(&std::env::var("S1_MANIFEST").unwrap(), &std::env::var("S1_GENERATOR").unwrap(), &std::env::var("S1_PARAMS").unwrap()).unwrap();
        let l = landscape(&m).unwrap();
        let h = simulate(&m,&l,false);
        assert_eq!(json(&m,&l,&h),json(&m,&l,&simulate(&m,&l,true)));
        assert!(l.road.iter().any(|p| p.0 == 0));
        assert!(l.road.iter().all(|p| land(&l.cells[p])));
        assert!(h.parcels[3].iter().any(|p| p.typology == 1));
        assert!(h.parcels[6].iter().any(|p| p.typology == 1));
        let grade = overlay(&m, &l, &h).unwrap();
        assert!(selected(&l, &h, &grade).is_ok());
        assert!(h.parcels[6].iter().all(|p| p.abandoned));
        let by_id: BTreeMap<_,_> = h.events.iter().map(|e|(e.id,e)).collect();
        assert_eq!(by_id.len(),h.events.len());
        for e in &h.events {
            assert_eq!(e.id, id(&m, Stage::HistoryEvent, e.subject, e.at, e.epoch, u64::from(e.kind)));
            assert!(e.prev.windows(2).all(|w| w[0] < w[1]));
            for prev in &e.prev { assert!((by_id[prev].epoch, by_id[prev].stage) < (e.epoch, e.stage)); }
        }
        for frame in &h.parcels {
            for p in frame {
                let owner = usize::from(region(p.cell).0 == 0);
                assert_eq!(p.id, id(&m, Stage::Parcel, h.towns[owner], p.at, p.epoch, 0));
                assert_eq!(p.road, id(&m, Stage::LocalRoute, h.towns[owner], p.entry, p.epoch, 0));
                assert_eq!(by_id[&p.history].parcel, Some(p.id));
            }
            let occupied: BTreeSet<_> = frame.iter().map(|p|p.cell).collect();
            assert_eq!(occupied.len(),frame.len());
            assert!(frame.iter().all(|p|land(&l.cells[&p.cell]) && p.grade.abs()<=100));
        }
        for window in h.economics.windows(2) {
            let a=window[0];let b=window[1];
            assert_eq!(b[0].exported,b[1].imported);
            for i in 0..2 {
                assert_eq!(a[i].deposit,b[i].deposit+b[i].mined);
                assert_eq!(a[i].stock+b[i].mined+b[i].imported,b[i].stock+b[i].exported+b[i].consumed);
                assert!(b[i].population<=b[i].housing && b[i].jobs<=b[i].population);
            }
        }
    }
}
