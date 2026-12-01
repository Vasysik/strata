//! S1 native integration harness. Authoritative history lives in strata-history.
use std::collections::{BTreeMap, BTreeSet};
use std::fmt::Write as _;
use strata_core::{hex, Hash, Manifest};
use strata_math::{Aabb, Vec3};
use strata_world::RegionKey;
#[cfg(test)]
use strata_world::Stage;
use strata_world::records::{HistoryEvent, HistoryGraph, ParcelPlan, GradeOverlay as GradeBody, TerrainTile, TerrainRequest};
use strata_a03_terrain::c1::{BasinTerrain, GradeOverlay};
use strata_a03_c1::{basin, grade_from_shared, produce_query, produce_tile};
#[cfg(test)]
use strata_history::id;
use strata_history::{landscape, simulate, region, land, Landscape, History, Parcel, ERAS, YEARS};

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

fn overlay(m: &Manifest, terrain: &BasinTerrain, h: &History) -> Result<GradeOverlay, String> {
    let mut patches: Vec<_> = h.parcels[6].iter().map(|p| GradeBody {
        parcel: p.id, min_x: p.at.x - 1200, min_z: p.at.z - 1200,
        max_x: p.at.x + 1200, max_z: p.at.z + 1200, epoch: p.epoch, delta_cm: p.grade,
    }).collect();
    patches.sort_unstable_by_key(|p| (p.parcel, p.min_x, p.min_z, p.max_x, p.max_z, p.epoch, p.delta_cm));
    grade_from_shared(m, terrain, 6, &patches).map_err(|e| format!("{e:?}"))
}

// Read the actual shared 10m triangles, not a second height generator.
fn triangle_y(terrain: &BasinTerrain, world: Hash, epoch: u32, grade: &GradeOverlay,
    cache: &mut BTreeMap<(i64, i64), Vec<i64>>, x: i64, z: i64) -> Option<i64> {
    let (cx, cz) = (x.div_euclid(10_000), z.div_euclid(10_000));
    let heights = match cache.entry((cx, cz)) {
        std::collections::btree_map::Entry::Occupied(e) => e.into_mut(),
        std::collections::btree_map::Entry::Vacant(e) => e.insert(terrain.tile_with_grade(world, (cx, cz), epoch, grade).ok()?.heights),
    };
    if heights.len() != 121 { return None; }
    let (lx, lz) = (x.rem_euclid(10_000), z.rem_euclid(10_000));
    let (tx, tz) = (i128::from(lx.rem_euclid(1000)), i128::from(lz.rem_euclid(1000)));
    let a = ((lz / 1000) * 11 + lx / 1000) as usize;
    let (a, b, c, d) = (i128::from(heights[a]), i128::from(heights[a+1]), i128::from(heights[a+11]), i128::from(heights[a+12]));
    let sum = if tx + tz <= 1000 { a*(1000-tx-tz)+b*tx+c*tz } else { b*(1000-tz)+c*(1000-tx)+d*(tx+tz-1000) };
    i64::try_from(sum.div_euclid(1000)).ok()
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
fn approach(terrain: &BasinTerrain, world: Hash, epoch: u32, grade: &GradeOverlay, p: &Parcel) -> Option<Vec<Vec3>> {
    let mut points = Vec::new();
    let mut tiles = BTreeMap::new();
    let dx = p.entry.x - p.road_at.x;
    let dz = p.entry.z - p.road_at.z;
    let steps = (dx.unsigned_abs() + dz.unsigned_abs()).div_ceil(100).max(1) as i64;
    for i in 0..=steps {
        let x = p.road_at.x + dx * i / steps;
        let z = p.road_at.z + dz * i / steps;
        let s = terrain.query_with_grade(world, x, z, epoch, 1, grade).ok()?;
        if s.water_y.is_some() || s.flood_risk >= 800 || s.slope_permille > 120 {
            return None;
        }
        let mesh_y = triangle_y(terrain, world, epoch, grade, &mut tiles, x, z)?;
        if mesh_y.abs_diff(s.surface_y) > 5 {
            return None;
        }
        let v = Vec3 { x, y: mesh_y, z };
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
    // Exact query at entrance; renderer triangle differs by at most 5cm.
    let entry = terrain.query_with_grade(world, p.entry.x, p.entry.z, epoch, 1, grade).ok()?;
    if entry.surface_y != p.entry.y || end.y.abs_diff(p.entry.y) > 5 {
        return None;
    }
    for dx in [-1100, 0, 1100] {
        for dz in [-1100, 0, 1100] {
            let s = terrain.query_with_grade(world, p.at.x + dx, p.at.z + dz, epoch, 1, grade).ok()?;
            if s.water_y.is_some() || (s.surface_y - p.entry.y).abs() > 100 {
                return None;
            }
        }
    }
    Some(points)
}

fn selected<'a>(terrain: &BasinTerrain, h: &'a History, grade: &GradeOverlay) -> Result<(&'a Parcel, Vec<Vec3>), String> {
    h.parcels[6].iter().filter(|p| p.typology == 1)
        .find_map(|p| approach(terrain, h.world, 6, grade, p).map(|path| (p, path)))
        .ok_or_else(|| "S1 fixed pair has no panel-nine with sampled dry approach; revise shared manifest parameters, no fallback".into())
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
fn panel_ok(m: &Manifest, terrain: &BasinTerrain, p: &Parcel) -> bool {
    let patch = GradeBody {
        parcel: p.id, min_x: p.at.x - 1200, min_z: p.at.z - 1200,
        max_x: p.at.x + 1200, max_z: p.at.z + 1200, epoch: p.epoch, delta_cm: p.grade,
    };
    grade_from_shared(m, terrain, p.epoch, &[patch]).ok()
        .and_then(|g| approach(terrain, m.world_id().bytes(), p.epoch, &g, p)).is_some()
}
fn natural(m: &Manifest, terrain: &BasinTerrain, x: i64, z: i64) -> Result<strata_world::records::TerrainSample, String> {
    produce_query(m, terrain, TerrainRequest { x, z, epoch: 0, layer: 0 }, None)
        .map(|q| q.sample).map_err(|e| format!("{e:?}"))
}
fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 4 {
        return Err("usage: history MANIFEST.bin GENERATOR.txt PARAMS.txt OUTPUT_DIR".into());
    }
    let m = read_manifest(&args[0], &args[1], &args[2])?;
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    let query = |x, z| natural(&m, &terrain, x, z);
    let valid_panel = |p: &Parcel| panel_ok(&m, &terrain, p);
    let l = landscape(&m, &query)?;
    let h = simulate(&m, &l, false, &query, &valid_panel)?;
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
        let query = |x,z| natural(&m, &terrain, x, z);
        let valid_panel = |p: &Parcel| panel_ok(&m, &terrain, p);
        let l = landscape(&m, &query).unwrap();
        let h = simulate(&m, &l, false, &query, &valid_panel).unwrap();
        let reverse = simulate(&m, &l, true, &query, &valid_panel).unwrap();
        assert_eq!(json(&m, &l, &h, &terrain), json(&m, &l, &reverse, &terrain));
        assert!(l.road.iter().any(|p| p.0 == 0));
        assert!(l.road.iter().all(|p| land(&l.cells[p])));
        assert!(h.parcels[3].iter().any(|p| p.typology == 1));
        assert!(h.parcels[6].iter().any(|p| p.typology == 1));
        let grade = overlay(&m, &terrain, &h).unwrap();
        assert!(selected(&terrain, &h, &grade).is_ok());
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
