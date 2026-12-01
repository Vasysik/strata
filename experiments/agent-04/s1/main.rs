//! S1 bridge: actual A03 samples and A01 C1 IDs. Experimental, no canonical codec.
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap};
use std::fmt::Write as _;
use strata_a01_core::{commitment, edge_id, hex, Genesis, Grid, Hash, Manifest, ObjectKey, Stage, Vec3};
use strata_a03_terrain::{MacroTerrain, Sample, Water, STEP_CM};

type Cell = (i64, i64);
type Region = (i64, i64);
const YEARS: [u32; 7] = [0, 20, 45, 70, 95, 120, 155];
const ERAS: [&str; 7] = ["Nature", "Settlement", "Industry", "Rail and panel housing", "Urban expansion", "Megastructure", "Decline"];
const SEED: u64 = 42;

fn manifest(seed: u64) -> Manifest {
    let mut bytes = [0; 32];
    bytes[..8].copy_from_slice(&seed.to_le_bytes());
    Manifest::new(Genesis {
        namespace: *b"strata-dev-a04\0\0",
        seed: bytes,
        generator: commitment(b"A04-s1-v2;A03:b52469cf8f9b8319a07727371f3ce95c3a3ce28e;A01:454139482bb88f7c4cc1cd3904351b191cbd9ea2"),
        parameters: commitment(b"years=0,20,45,70,95,120,155;macro-z=-1;pair=first-connected;fixture-units"),
        l: 1_000_000_000_000,
        v: 10_000_000,
        final_epoch: 6,
        revision: 1,
    }).expect("valid development manifest")
}
fn id(m: &Manifest, stage: Stage, parent: Hash, anchor: Vec3, epoch: u32, slot: u64) -> Hash {
    ObjectKey { stage, parent, anchor, birth_epoch: epoch, slot }.id(m).expect("bounded reference region").bytes()
}
fn anchor(s: &Sample) -> Vec3 {
    Vec3 { x: s.x * STEP_CM, y: i64::from(s.natural_cm), z: s.y * STEP_CM }
}
fn region(p: Cell) -> Region {
    (p.0.div_euclid(16), p.1.div_euclid(16))
}
fn land(s: &Sample) -> bool {
    s.water == Water::Land && s.flood_risk < 800 && s.slope_permille <= 160
}
fn neighbors(p: Cell) -> [Cell; 4] {
    [(p.0 - 1, p.1), (p.0, p.1 - 1), (p.0, p.1 + 1), (p.0 + 1, p.1)]
}
fn route(map: &BTreeMap<Cell, Sample>, start: Cell, end: Cell, rail: bool) -> Option<Vec<Cell>> {
    let mut heap = BinaryHeap::from([Reverse((0u64, start))]);
    let mut dist = BTreeMap::from([(start, 0u64)]);
    let mut prev = BTreeMap::new();
    while let Some(Reverse((cost, p))) = heap.pop() {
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
            let rise = i64::from(s.natural_cm).abs_diff(i64::from(map[&p].natural_cm));
            if rise > if rail { 1500 } else { 3500 } {
                continue;
            }
            let next = cost + 100 + rise / if rail { 5 } else { 15 } + u64::from(s.flood_risk) / 10;
            if dist.get(&q).is_none_or(|&d| next < d || (next == d && prev.get(&q).is_some_and(|&old| p < old))) {
                dist.insert(q, next);
                prev.insert(q, p);
                heap.push(Reverse((next, q)));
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
}
fn landscape(seed: u64) -> Result<Landscape, String> {
    let west = MacroTerrain::generate(seed, -1, -1).map_err(|e| format!("{e:?}"))?;
    let east = MacroTerrain::generate(seed, 0, -1).map_err(|e| format!("{e:?}"))?;
    for rz in -16..0 {
        let w = west.region(-1, rz).map_err(|e| format!("{e:?}"))?;
        let e = east.region(0, rz).map_err(|e| format!("{e:?}"))?;
        let mut cells = BTreeMap::new();
        for s in w.into_iter().chain(e) {
            let key = (s.x, s.y);
            if let Some(old) = cells.get(&key) {
                let old: &Sample = old;
                if old.natural_cm != s.natural_cm {
                    return Err("A03 natural seam mismatch".into());
                }
                // Refuse ambiguous macro-edge water: do not assume reconciliation.
                if !land(old) {
                    continue;
                }
            }
            cells.insert(key, s);
        }
        // Far edge samples are read-only halos, never owned route cells.
        cells.retain(|p, _| p.0 < 16 && p.1 < i64::from(rz + 1) * 16);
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
                if let Some(road) = route(&cells, a, b, false) {
                    let rail = route(&cells, a, b, true);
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
struct Event {
    id: Hash,
    subject: Hash,
    parcel: Option<Hash>,
    at: Vec3,
    epoch: u32,
    kind: u16,
    cause: u16,
    prev: Option<Hash>,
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
    edge: Hash,
    trunk: Hash,
    rail: Hash,
    events: Vec<Event>,
    parcels: Vec<Vec<Parcel>>,
    economics: Vec<[Economy; 2]>,
}
fn event(m: &Manifest, subject: Hash, parcel: Option<Hash>, at: Vec3, epoch: u32, kind: u16, cause: u16, prev: Option<Hash>, maintenance: u16, abandoned: bool) -> Event {
    Event { id: id(m, Stage::HistoryEvent, subject, at, epoch, u64::from(kind)), subject, parcel, at, epoch, kind, cause, prev, maintenance, abandoned }
}
fn simulate(m: &Manifest, l: &Landscape, reverse: bool) -> History {
    let regions = l.sites.map(region);
    let edge = edge_id(m, Grid::Region, regions[0], regions[1]).expect("adjacent pair");
    let site_at = l.sites.map(|p| anchor(&l.cells[&p]));
    let town = std::array::from_fn::<_, 2, _>(|i| id(m, Stage::Settlement, Grid::Region.id(m, regions[i].0, regions[i].1).unwrap(), site_at[i], 1, 0));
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
    for epoch in 1..=6u32 {
        if epoch == 2 || epoch == 3 {
            let subject = if epoch == 2 { trunk } else { rail };
            events.push(event(m, subject, None, site_at[0], epoch, 3, 4, Some(last[0]), 1000, false));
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
            let town_event = event(m, town[i], None, site_at[i], epoch, if epoch == 1 { 1 } else if epoch == 2 { 2 } else if epoch == 6 { 8 } else { 6 }, if epoch == 1 { 1 } else if epoch == 2 { 3 } else if epoch == 6 { 5 } else { 2 }, prev, if epoch == 6 { 150 } else { 1000 }, epoch == 6);
            last[i] = town_event.id;
            events.push(town_event);
            if epoch == 5 && i == 0 && demand > old[i].housing {
                if let Some(p) = parcels.iter_mut().filter(|p| region(p.cell) == regions[i] && p.typology == 1).min_by_key(|p| p.id) {
                    let e = event(m, p.id, Some(p.id), p.at, epoch, 7, 7, Some(p.history), 1000, false);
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
                    let grade = (road_at.y - at.y).clamp(-100, 100) as i32;
                    let entry = Vec3 { x: at.x + (q.0 - p.0) * 1200, y: at.y + i64::from(grade), z: at.z + (q.1 - p.1) * 1200 };
                    let parcel_id = id(m, Stage::Parcel, town[i], at, epoch, 0);
                    let local = id(m, Stage::LocalRoute, town[i], entry, epoch, 0);
                    let e = event(m, parcel_id, Some(parcel_id), at, epoch, 6, if epoch == 2 { 3 } else { 2 }, prev, 1000, false);
                    let capacity = match typology { 1 => 108, 2 => 40, 4 => 240, _ => 0 };
                    parcels.push(Parcel { id: parcel_id, history: e.id, road: local, cell: p, at, entry, road_at, epoch, built: epoch, typology, grade, maintenance: 1000, abandoned: false, capacity });
                    events.push(e);
                }
            }
            if epoch == 6 {
                for p in parcels.iter_mut().filter(|p| region(p.cell) == regions[i]) {
                    let e = event(m, p.id, Some(p.id), p.at, epoch, 9, 5, Some(p.history), 150, true);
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
    events.sort_by_key(|e| (e.epoch, e.id));
    History { world: m.world_id().bytes(), edge, trunk, rail, events, parcels: frames, economics }
}
fn vec3(v: Vec3) -> String {
    format!("[{},{},{}]", v.x, v.y, v.z)
}
fn quoted(id: Hash) -> String {
    format!("\"{}\"", hex(&id))
}
fn json(l: &Landscape, h: &History) -> String {
    let mut out = format!(r#"{{"schema":"a04-s1-v2","world":{},"edge":{},"macro_quality":"provisional","terrain":[ "#, quoted(h.world), quoted(h.edge));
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
        let predecessors = e.prev.map(quoted).unwrap_or_default();
        write!(out,r#"{{"id":{},"subject":{},"parcel":{},"region":{:?},"anchor":{},"epoch":{},"stage":7,"kind":{},"cause":{},"predecessors":[{}],"maintenance":{},"abandoned":{}}}"#,quoted(e.id),quoted(e.subject),e.parcel.map(quoted).unwrap_or("null".into()),[e.at.x.div_euclid(400_000),e.at.z.div_euclid(400_000)],vec3(e.at),e.epoch,e.kind,e.cause,predecessors,e.maintenance,e.abandoned).unwrap();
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
    let seed = std::env::args().nth(1).map(|s| s.parse::<u64>()).transpose().map_err(|e| e.to_string())?.unwrap_or(SEED);
    let land = landscape(seed)?;
    println!("{}", json(&land, &simulate(&manifest(seed), &land, false)));
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn actual_a03_pair_and_causality() {
        let l = landscape(SEED).unwrap();
        let m = manifest(SEED);
        let h = simulate(&m,&l,false);
        assert_eq!(json(&l,&h),json(&l,&simulate(&m,&l,true)));
        assert!(l.road.iter().any(|p| p.0 == 0));
        assert!(l.road.iter().all(|p| land(&l.cells[p])));
        assert!(h.parcels[3].iter().any(|p| p.typology == 1));
        assert!(h.parcels[6].iter().any(|p| p.typology == 1));
        assert!(h.parcels[6].iter().all(|p| p.abandoned));
        let by_id: BTreeMap<_,_> = h.events.iter().map(|e|(e.id,e)).collect();
        assert_eq!(by_id.len(),h.events.len());
        for e in &h.events {
            if let Some(prev)=e.prev { assert!(by_id[&prev].epoch < e.epoch); }
        }
        for frame in &h.parcels {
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
