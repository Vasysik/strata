//! S1 native integration harness. Authoritative history lives in strata-history.
use std::cell::RefCell;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use strata_core::{hex, Hash, Manifest};
use strata_math::{Aabb, Vec3};
use strata_world::RegionKey;
#[cfg(test)]
use strata_world::Stage;
use strata_world::records::{HistoryEvent, HistoryGraph, ParcelPlan, GradeOverlay as GradeBody, TerrainTile, TerrainRequest, TerrainQuery};
use strata_terrain::c1::{BasinTerrain, GradeOverlay};
use strata_terrain::{basin, grade_from_shared, produce_query, produce_tile, read_s1_manifest};
#[cfg(test)]
use strata_history::id;
use strata_history::{landscape, simulate, region, land, Landscape, History, Parcel, ERAS, YEARS};

fn read_manifest(path: &str, generator: &str, params: &str) -> Result<Manifest, String> {
    let bytes = std::fs::read(path).map_err(|e| e.to_string())?;
    let generator_bytes = std::fs::read(generator).map_err(|e| e.to_string())?;
    let parameter_bytes = std::fs::read(params).map_err(|e| e.to_string())?;
    let m = read_s1_manifest(&bytes, &generator_bytes, &parameter_bytes).map_err(|e| format!("{e:?}"))?;
    let params = std::str::from_utf8(&parameter_bytes).map_err(|e| e.to_string())?;
    for (epoch, year) in YEARS.iter().enumerate() {
        for expected in [format!("epoch.{epoch}.year={year}"), format!("epoch.{epoch}.label={}", ERAS[epoch])] {
            if !params.lines().any(|line| line == expected) {
                return Err(format!("A04 parameter mismatch: {expected}"));
            }
        }
    }
    Ok(m)
}

fn overlay(m: &Manifest, terrain: &BasinTerrain, h: &History) -> Result<GradeOverlay, String> {
    let mut patches: Vec<_> = h.parcels[6].iter().map(|p| GradeBody {
        parcel: p.id, min_x: p.at.x - 1200, min_z: p.at.z - 1200,
        max_x: p.at.x + 1200, max_z: p.at.z + 1200, epoch: p.epoch, delta_cm: p.grade,
    }).collect();
    patches.sort_unstable_by_key(|p| (p.parcel, p.min_x, p.min_z, p.max_x, p.max_z, p.epoch, p.delta_cm));
    grade_from_shared(m, terrain, 6, &patches).map_err(|e| format!("{e:?}"))
}

fn tile_keys(p: &Parcel, path: &[Vec3]) -> BTreeSet<(i64, i64)> {
    let mut keys: BTreeSet<_> = path.iter().map(|v| (v.x.div_euclid(10_000), v.z.div_euclid(10_000))).collect();
    for cz in (p.at.z - 1200).div_euclid(10_000)..=(p.at.z + 1200).div_euclid(10_000) {
        for cx in (p.at.x - 1200).div_euclid(10_000)..=(p.at.x + 1200).div_euclid(10_000) {
            keys.insert((cx, cz));
        }
    }
    keys
}
fn approach(
    terrain: &BasinTerrain, world: Hash, epoch: u32, grade: &GradeOverlay, p: &Parcel,
) -> Result<Vec<Vec3>, String> {
    let mut points = Vec::new();
    let dx = p.entry.x - p.road_at.x;
    let dz = p.entry.z - p.road_at.z;
    let steps = (dx.unsigned_abs() + dz.unsigned_abs()).div_ceil(100).max(1) as i64;
    let mesh = |x, z| terrain.mesh_surface_y(world, x, z, epoch, Some(grade))
        .map_err(|e| format!("mesh-query:{e:?}"));
    for i in 0..=steps {
        let x = p.road_at.x + dx * i / steps;
        let z = p.road_at.z + dz * i / steps;
        let s = terrain.query_with_grade(world, x, z, epoch, 1, grade)
            .map_err(|e| format!("point-query:{e:?}"))?;
        if s.water_y.is_some() || s.biome != 1 {
            return Err(format!("water@{x},{z}"));
        }
        if s.flood_risk >= 800 {
            return Err(format!("flood:{}@{x},{z}", s.flood_risk));
        }
        if s.slope_permille > 120 {
            return Err(format!("natural-slope:{}@{x},{z}", s.slope_permille));
        }
        // A03's canonical triangle interpolation is the rendered/collision
        // surface. A point delta may differ at half-open patch edges.
        let v = Vec3 { x, y: mesh(x, z)?, z };
        if let Some(old) = points.last() {
            let old: &Vec3 = old;
            let run = (x - old.x).abs() + (z - old.z).abs();
            let rise = (v.y - old.y).abs();
            if rise * 1000 > run * 120 {
                return Err(format!("mesh-slope:rise={rise}:run={run}@{x},{z}"));
            }
        }
        points.push(v);
    }
    let end = points.last().ok_or("empty-approach")?;
    if end.y.abs_diff(p.entry.y) > 5 {
        return Err(format!("entrance-mismatch:mesh={}:planned={}", end.y, p.entry.y));
    }
    if points[0] != p.road_at {
        return Err("road-anchor-height-mismatch".into());
    }
    for dx in [-1100, 0, 1100] {
        for dz in [-1100, 0, 1100] {
            let x = p.at.x + dx;
            let z = p.at.z + dz;
            let s = terrain.query_with_grade(world, x, z, epoch, 1, grade)
                .map_err(|e| format!("pad-query:{e:?}"))?;
            if s.water_y.is_some() || s.biome != 1 || s.flood_risk >= 800 {
                return Err(format!("pad-water-or-flood@{x},{z}"));
            }
            let y = mesh(x, z)?;
            if y.abs_diff(p.entry.y) > 100 {
                return Err(format!("pad-height:mesh={y}:planned={}@{x},{z}", p.entry.y));
            }
        }
    }
    Ok(points)
}

fn selected<'a>(terrain: &BasinTerrain, h: &'a History, grade: &GradeOverlay) -> Result<(&'a Parcel, Vec<Vec3>), String> {
    for p in h.parcels[6].iter().filter(|p| p.typology == 1) {
        match approach(terrain, h.world, 6, grade, p) {
            Ok(path) => return Ok((p, path)),
            Err(reason) => eprintln!("A04_FINAL_PARCEL id={} status=rejected reason={reason}", hex(&p.id)),
        }
    }
    Err("S1 fixed pair has no panel-nine with sampled dry approach; no fallback".into())
}

fn handoff(m: &Manifest, terrain: &BasinTerrain, h: &History) -> Result<String, String> {
    let grade = overlay(m, terrain, h)?;
    let (p, path) = selected(terrain, h, &grade)?;
    let mut out = format!(r#"{{"world":"{}","manifest":"{}","parcel":"{}","history":"{}","road":"{}","grade_patches":["#, hex(&h.world), hex(&m.encode()), hex(&p.id), hex(&p.history), hex(&p.road));
    for (i, g) in grade.patches().iter().enumerate() {
        if i != 0 { out.push(','); }
        write!(out, r#"{{"parcel":"{}","min_x":{},"min_z":{},"max_x":{},"max_z":{},"epoch":{},"delta_cm":{}}}"#, hex(&g.parcel), g.min_x, g.min_z, g.max_x, g.max_z, g.epoch, g.delta_cm).unwrap();
    }
    out.push_str(r#"],"entrance":"#);
    out.push_str(&vec3(p.entry));
    out.push_str(r#","approach":["#);
    for (i, &v) in path.iter().enumerate() {
        if i != 0 { out.push(','); }
        out.push_str(&vec3(v));
    }
    out.push_str(r#"],"engineered_tiles":["#);
    let mut first = true;
    for (cx, cz) in tile_keys(p, &path) {
            let natural = terrain.tile(h.world, (cx, cz), 6, 0).map_err(|e| format!("{e:?}"))?;
            let engineered = terrain.tile_with_grade(h.world, (cx, cz), 6, &grade).map_err(|e| format!("{e:?}"))?;
            if !first { out.push(','); }
            first = false;
            write!(out, r#"{{"chunk":[{cx},{cz}],"step_cm":1000,"natural":{:?},"surface":{:?}}}"#, natural.heights, engineered.heights).unwrap();
    }
    out.push_str("]}");
    Ok(out)
}

fn export_records(m: &Manifest, terrain: &BasinTerrain, h: &History, dir: &std::path::Path) -> Result<(), String> {
    let grade = overlay(m, terrain, h)?;
    let (chosen, path) = selected(terrain, h, &grade)?;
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
    let query = produce_query(m, terrain, TerrainRequest { x: chosen.at.x, z: chosen.at.z, epoch: 6, layer: 0 }, None)
        .map_err(|e| format!("{e:?}"))?;
    let query_bytes = query.encode(m).map_err(|e| format!("{e:?}"))?;
    if TerrainQuery::decode(&query_bytes, m).map_err(|e| format!("{e:?}"))? != query {
        return Err("selected terrain query roundtrip mismatch".into());
    }
    if query.sample.natural_y != chosen.at.y {
        return Err("selected terrain natural center mismatch".into());
    }
    write("selected-terrain-query.bin", &query_bytes)?;
    write!(index, r#"],"world":"{}","selected_parcel":"{}","selected_history":"{}","parcel_hash":"{}","terrain_query_hash":"{}","grade_bodies":["#, hex(&h.world), hex(&parcel.id), hex(&parcel.history), hex(&parcel.hash(m).map_err(|e| format!("{e:?}"))?), hex(&query.hash(m).map_err(|e| format!("{e:?}"))?)).unwrap();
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
        let owner = h.parcels[6].iter().find(|p| p.id == g.parcel).ok_or("grade has unknown parcel")?;
        write!(index, r#"{{"file":"{name}","parcel":"{}","history":"{}","epoch":{},"sha256":"{}"}}"#, hex(&owner.id), hex(&owner.history), g.epoch, hex(&strata_core::commitment(&bytes))).unwrap();
    }
    index.push_str(r#"],"tiles":["#);
    let mut first = true;
    for (cx, cz) in tile_keys(chosen, &path) {
            for layer in [0, 1] {
                let produced = produce_tile(m, terrain, (cx, cz), 6, if layer == 0 { None } else { Some(&grade) }).map_err(|e| format!("{e:?}"))?;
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
fn json(m: &Manifest, l: &Landscape, h: &History, terrain: &BasinTerrain) -> String {
    let selection = overlay(m, terrain, h).and_then(|g| selected(terrain, h, &g).map(|(p, _)| (p.id, p.history))).ok();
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
// Stable minimum earthwork: test all allowed integer deltas in order of
// absolute magnitude, negative before positive. Keep the existing +/-100cm
// cap and route/pad limits. No grading outside the parcel.
fn solve_panel_grade(m: &Manifest, terrain: &BasinTerrain, p: &Parcel) -> Result<i32, String> {
    let mut rejections = BTreeMap::<String, usize>::new();
    let mut last_reason = String::new();
    for delta in std::iter::once(0).chain((1..=100).flat_map(|d| [-d, d])) {
        let mut candidate = p.clone();
        candidate.grade = delta;
        candidate.entry.y = candidate.at.y + i64::from(delta);
        let patch = GradeBody {
            parcel: candidate.id, min_x: candidate.at.x - 1200, min_z: candidate.at.z - 1200,
            max_x: candidate.at.x + 1200, max_z: candidate.at.z + 1200,
            epoch: candidate.epoch, delta_cm: delta,
        };
        let grade = grade_from_shared(m, terrain, candidate.epoch, &[patch])
            .map_err(|e| format!("grade:{e:?}"))?;
        let y = terrain.mesh_surface_y(m.world_id().bytes(), candidate.entry.x, candidate.entry.z, candidate.epoch, Some(&grade))
            .map_err(|e| format!("entrance-query:{e:?}"))?;
        if y.abs_diff(candidate.entry.y) > 5 {
            *rejections.entry("entrance-mismatch".into()).or_default() += 1;
            last_reason = format!("entrance-mismatch:mesh={y}:planned={}", candidate.entry.y);
            continue;
        }
        match approach(terrain, m.world_id().bytes(), candidate.epoch, &grade, &candidate) {
            Ok(_) => return Ok(delta),
            Err(reason) => {
                let key = reason.split([':', '@']).next().unwrap_or("unknown").to_string();
                *rejections.entry(key).or_default() += 1;
                last_reason = reason;
            }
        }
    }
    Err(format!("all-201-deltas-rejected counts={rejections:?} last={last_reason}"))
}

type GradeCache = RefCell<BTreeMap<(i64, i64, i64, i64, u32), Result<i32, String>>>;

fn panel_ok(m: &Manifest, terrain: &BasinTerrain, cache: &GradeCache, p: &mut Parcel) -> Result<(), String> {
    let key = (p.cell.0, p.cell.1, p.road_at.x, p.road_at.z, p.epoch);
    // Geometry is independent of settlement ID. A successful candidate is
    // still checked against the complete final overlay set.
    let result = cache.borrow_mut().entry(key)
        .or_insert_with(|| solve_panel_grade(m, terrain, p)).clone();
    p.grade = result?;
    p.entry.y = p.at.y + i64::from(p.grade);
    Ok(())
}

fn natural(m: &Manifest, terrain: &BasinTerrain, x: i64, z: i64) -> Result<strata_world::records::TerrainSample, String> {
    produce_query(m, terrain, TerrainRequest { x, z, epoch: 0, layer: 0 }, None)
        .map(|q| q.sample).map_err(|e| format!("{e:?}"))
}
fn generate(m: &Manifest, terrain: &BasinTerrain) -> Result<(Landscape, History), String> {
    let query = |x, z| natural(m, terrain, x, z);
    let cache = GradeCache::default();
    let valid_panel = |p: &mut Parcel| panel_ok(m, terrain, &cache, p);
    let mut history = None;
    let landscape = landscape(m, &query, &mut |l| {
        let h = simulate(m, l, false, &query, &valid_panel)?;
        if h.parcels[1].len() != 2 || !h.parcels[3].iter().any(|p| p.typology == 1) {
            eprintln!("A04_HISTORY status=rejected reason=missing-settlement-or-epoch3-panel");
            return Ok(false);
        }
        let grade = overlay(m, terrain, &h)?;
        match selected(terrain, &h, &grade) {
            Ok((p, _)) => eprintln!("A04_HISTORY status=selected parcel={} history={}", hex(&p.id), hex(&p.history)),
            Err(reason) => {
                eprintln!("A04_HISTORY status=rejected reason={reason}");
                return Ok(false);
            }
        }
        history = Some(h);
        Ok(true)
    })?;
    Ok((landscape, history.ok_or("selected history missing")?))
}

fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 4 {
        return Err("usage: history MANIFEST.bin GENERATOR.txt PARAMS.txt OUTPUT_DIR".into());
    }
    let m = read_manifest(&args[0], &args[1], &args[2])?;
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    eprintln!("A04_WORLD world={}", hex(&m.world_id().bytes()));
    let (l, h) = generate(&m, &terrain)?;
    let handoff = handoff(&m, &terrain, &h)?;
    let dir = std::path::Path::new(&args[3]);
    std::fs::create_dir_all(dir).map_err(|e| e.to_string())?;
    export_records(&m, &terrain, &h, dir)?;
    std::fs::write(dir.join("handoff.json"), handoff).map_err(|e| e.to_string())?;
    println!("{}", json(&m, &l, &h, &terrain));
    Ok(())
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn actual_a03_pair_and_causality() {
        let m = read_manifest(&std::env::var("S1_MANIFEST").unwrap(), &std::env::var("S1_GENERATOR").unwrap(), &std::env::var("S1_PARAMS").unwrap()).unwrap();
        let terrain = basin(&m).unwrap();
        let (l, h) = generate(&m, &terrain).unwrap();
        let query = |x,z| natural(&m, &terrain, x, z);
        let cache = GradeCache::default();
        let valid_panel = |p: &mut Parcel| panel_ok(&m, &terrain, &cache, p);
        let reverse = simulate(&m, &l, true, &query, &valid_panel).unwrap();
        assert_eq!(json(&m, &l, &h, &terrain), json(&m, &l, &reverse, &terrain));
        assert_eq!(h.parcels.len(), 7);
        assert_eq!(h.economics.len(), 7);
        assert!(h.parcels[0].is_empty());
        for epoch in 1..=6 {
            assert!(h.events.iter().any(|e| e.epoch == epoch));
        }
        for (path, limit) in [(&l.road, 3500), (l.rail.as_ref().unwrap(), 1500)] {
            assert_eq!(path.first(), Some(&l.sites[0]));
            assert_eq!(path.last(), Some(&l.sites[1]));
            assert!(path.iter().any(|p| p.0 == 0));
            assert!(path.iter().all(|p| land(&l.cells[p])));
            for edge in path.windows(2) {
                let (a,b) = (edge[0],edge[1]);
                assert_eq!(a.0.abs_diff(b.0) + a.1.abs_diff(b.1), 1);
                assert!(l.cells[&a].natural_cm.abs_diff(l.cells[&b].natural_cm) <= limit);
            }
        }
        assert!(h.parcels[3].iter().any(|p| p.typology == 1));
        assert!(h.parcels[6].iter().any(|p| p.typology == 1));
        let grade = overlay(&m, &terrain, &h).unwrap();
        let (chosen, approach) = selected(&terrain, &h, &grade).unwrap();
        assert_eq!(approach.first(), Some(&chosen.road_at));
        assert!(approach.last().unwrap().y.abs_diff(chosen.entry.y) <= 5);
        assert_eq!(chosen.entry.y, chosen.at.y + i64::from(chosen.grade));
        assert!(h.parcels[6].iter().all(|p| p.abandoned));
        let by_id: BTreeMap<_,_> = h.events.iter().map(|e|(e.id,e)).collect();
        assert_eq!(by_id.len(),h.events.len());
        for e in &h.events {
            assert_eq!(e.id, id(&m, Stage::HistoryEvent, e.subject, e.at, e.epoch, u64::from(e.kind) << 32));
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
