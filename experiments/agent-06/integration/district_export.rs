//! Render-only lot profiles from real C1 history and A03 queries.
//! The existing v3 atlas sampler is reused; no semantic records are authored.
use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::Path;
use strata_a03_c1::{basin, produce_query};
use strata_core::{commitment, hex, Manifest};
use strata_decay::{atlas, atmosphere, Exposure, MATERIALS, VISUAL_VERSION};
use strata_world::records::{visual_seed, BuildingPlan, HistoryGraph, TerrainRequest};

const PROFILE_VERSION: u32 = 4;
const MAX_LOTS: usize = 64;

fn read(path: &str, max: u64) -> Result<Vec<u8>, String> {
    if fs::metadata(path).map_err(|e| e.to_string())?.len() > max {
        return Err("input limit".into());
    }
    fs::read(path).map_err(|e| e.to_string())
}

fn io_err(e: std::io::Error) -> String {
    e.to_string()
}

fn parse_id(s: &str) -> Result<[u8; 32], String> {
    if s.len() != 64 || !s.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)) {
        return Err("invalid C1 id".into());
    }
    let mut out = [0; 32];
    for (i, v) in out.iter_mut().enumerate() {
        *v = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(|e| e.to_string())?;
    }
    Ok(out)
}

fn years(params: &[u8], final_epoch: u32) -> Result<BTreeMap<u32, u32>, String> {
    let mut result = BTreeMap::new();
    for line in std::str::from_utf8(params).map_err(|e| e.to_string())?.lines() {
        if let Some((key, value)) = line.split_once('=') {
            if let Some(epoch) = key.strip_prefix("epoch.").and_then(|v| v.strip_suffix(".year")) {
                let epoch: u32 = epoch.parse::<u32>().map_err(|e| e.to_string())?;
                let year: u32 = value.parse::<u32>().map_err(|e| e.to_string())?;
                if result.insert(epoch, year).is_some() {
                    return Err("duplicate year".into());
                }
            }
        }
    }
    if final_epoch > 4096
        || result.len() != final_epoch as usize + 1
        || (0..=final_epoch).any(|e| !result.contains_key(&e))
        || result.values().zip(result.values().skip(1)).any(|(a, b)| a >= b)
    {
        return Err("missing or nonmonotone committed years".into());
    }
    Ok(result)
}

fn bind(a: &[String]) -> Result<(), String> {
    if a.len() != 5 { return Err("usage: district-export bind MANIFEST GENERATOR PARAMS PLAN".into()); }
    let m = Manifest::decode(&read(&a[1], 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(&a[2], 64 << 20)?).map_err(|e| format!("{e:?}"))?;
    m.verify_parameters(&read(&a[3], 1 << 20)?).map_err(|e| format!("{e:?}"))?;
    let p = BuildingPlan::decode(&read(&a[4], 64 << 20)?, &m).map_err(|e| format!("{e:?}"))?;
    let rooms = p.rooms.iter().map(|r| format!(r#"{{"id":"{}","bounds_cm":[{},{},{},{},{},{}]}}"#, hex(&r.id), r.bounds.min.x, r.bounds.min.y, r.bounds.min.z, r.bounds.max.x, r.bounds.max.y, r.bounds.max.z)).collect::<Vec<_>>().join(",");
    println!(r#"{{"world":"{}","building":"{}","parcel":"{}","history":"{}","source_hash":"{}","rooms":[{}]}}"#, hex(&m.world_id().bytes()), hex(&p.id), hex(&p.parcel), hex(&p.history), hex(&p.hash(&m).map_err(|e| format!("{e:?}"))?), rooms);
    Ok(())
}

fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().skip(1).collect();
    if a.first().is_some_and(|x| x == "bind") { return bind(&a); }
    if !(7..=6 + MAX_LOTS).contains(&a.len()) {
        return Err("usage: district-export MANIFEST GENERATOR PARAMS GRAPH EXPOSURE OUT LOT_ID...".into());
    }
    let m = Manifest::decode(&read(&a[0], 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(&a[1], 64 << 20)?).map_err(|e| format!("{e:?}"))?;
    let params = read(&a[2], 1 << 20)?;
    m.verify_parameters(&params).map_err(|e| format!("{e:?}"))?;
    let final_epoch = m.genesis().final_epoch;
    let calendar = years(&params, final_epoch)?;
    let graph = HistoryGraph::decode(&read(&a[3], 64 << 20)?, &m).map_err(|e| format!("{e:?}"))?;
    if graph.final_epoch != final_epoch {
        return Err("history epoch mismatch".into());
    }
    let graph_hash = hex(&graph.hash(&m).map_err(|e| format!("{e:?}"))?);
    let exposure = a[4].parse::<u16>().map_err(|e| e.to_string())?;
    if exposure > 1000 {
        return Err("invalid visual exposure".into());
    }
    let ids = a[6..].iter().map(|s| parse_id(s)).collect::<Result<BTreeSet<_>, _>>()?;
    if ids.len() != a.len() - 6 {
        return Err("duplicate lot".into());
    }
    let out = Path::new(&a[5]);
    fs::create_dir_all(out).map_err(io_err)?;
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    for id in ids {
        let events: Vec<_> = graph.events.iter().filter(|e| e.parcel == Some(id)).collect();
        let latest = events.iter().max_by_key(|e| (e.epoch, e.stage, e.id)).ok_or("missing parcel events")?;
        let build = events.iter().filter(|e| e.kind == 6).max_by_key(|e| (e.epoch, e.stage, e.id)).ok_or("missing build event")?;
        if build.epoch > final_epoch || latest.epoch < build.epoch || latest.subject != id {
            return Err("unsupported lot lineage".into());
        }
        let request = TerrainRequest { x: build.anchor.x, z: build.anchor.z, epoch: final_epoch, layer: 0 };
        let query = produce_query(&m, &terrain, request, None).map_err(|e| format!("{e:?}"))?;
        let age = |epoch: u32| -> Result<u32, String> {
            calendar.get(&epoch).and_then(|year| year.checked_sub(calendar[&build.epoch])).ok_or("invalid age".into())
        };
        let epochs = [build.epoch, final_epoch.saturating_sub(1).max(build.epoch), final_epoch];
        let mut rows = [Exposure { age_years: 0, moisture: query.sample.moisture, exposure, maintenance: 0, abandoned: false }; 3];
        for (i, epoch) in epochs.into_iter().enumerate() {
            let state = events.iter().filter(|e| e.epoch <= epoch && (e.epoch, e.stage) >= (build.epoch, build.stage))
                .max_by_key(|e| (e.epoch, e.stage, e.id)).ok_or("missing lot state")?;
            rows[i].age_years = age(epoch)?.min(300) as u16;
            rows[i].maintenance = state.maintenance;
            rows[i].abandoned = state.abandoned;
        }
        let seed = visual_seed(&m, id, PROFILE_VERSION, 0);
        let a = atlas(seed, rows).map_err(|e| format!("{e:?}"))?;
        let environment = atmosphere(rows[2]).map_err(|e| format!("{e:?}"))?;
        let lot = hex(&id);
        let dir = out.join(&lot);
        fs::create_dir(&dir).map_err(io_err)?;
        fs::write(dir.join("albedo.rgba"), &a.rgba).map_err(io_err)?;
        fs::write(dir.join("roughness.r8"), &a.roughness).map_err(io_err)?;
        let q = query.encode(&m).map_err(|e| format!("{e:?}"))?;
        fs::write(dir.join("terrain-query.c1"), q).map_err(io_err)?;
        let qhash = hex(&query.hash(&m).map_err(|e| format!("{e:?}"))?);
        let history_rows = rows.iter().map(|r| format!("[{},{},{},{},{}]",r.age_years,r.moisture,r.exposure,r.maintenance,u8::from(r.abandoned))).collect::<Vec<_>>().join(",");
        let material_ids = MATERIALS.iter().map(|m| m.id().to_string()).collect::<Vec<_>>().join(",");
        let data = format!(
            r#"{{"world":"{}","parcel":"{}","history":"{}","build_event":"{}","history_source":"{}","terrain_source":"{}","center_cm":[{},{}],"birth_epoch":{},"final_epoch":{},"age_years":{},"maintenance":{},"abandoned":{},"moisture":{},"soil":{},"biome":{},"terrain_quality":{},"profile_version":{},"atlas_version":{},"seed":"{}","history_rows":[{}],"material_ids":[{}],"environment":{{"vegetation":{},"cloud":{},"fog":{},"rain":{}}},"albedo_sha256":"{}","roughness_sha256":"{}"}}"#,
            hex(&m.world_id().bytes()), lot, hex(&latest.id), hex(&build.id), graph_hash, qhash,
            request.x, request.z, build.epoch, final_epoch, age(final_epoch)?, latest.maintenance, latest.abandoned,
            query.sample.moisture, query.sample.soil, query.sample.biome, query.sample.quality,
            PROFILE_VERSION, VISUAL_VERSION, seed, history_rows, material_ids,
            environment.vegetation, environment.cloud, environment.fog, environment.rain,
            hex(&commitment(&a.rgba)), hex(&commitment(&a.roughness))
        );
        fs::write(dir.join("profile.json"), data + "\n").map_err(io_err)?;
    }
    Ok(())
}
