//! Render-only lot profiles from real C1 history and A03 queries.
//! The existing v3 atlas sampler is reused; no semantic records are authored.
use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::Path;
use strata_a03_c1::{basin, produce_query};
use strata_core::{commitment, hex, Manifest};
use strata_decay::{
    atlas, atmosphere, tile_origin, Atlas, Exposure, Material, GUTTER, MATERIALS, STRIDE, TILE,
    VISUAL_VERSION, WIDTH,
};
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
    if s.len() != 64
        || !s
            .bytes()
            .all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
    {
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
    for line in std::str::from_utf8(params)
        .map_err(|e| e.to_string())?
        .lines()
    {
        if let Some((key, value)) = line.split_once('=') {
            if let Some(epoch) = key
                .strip_prefix("epoch.")
                .and_then(|v| v.strip_suffix(".year"))
            {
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
        || result
            .values()
            .zip(result.values().skip(1))
            .any(|(a, b)| a >= b)
    {
        return Err("missing or nonmonotone committed years".into());
    }
    Ok(result)
}

// Render profile 4 only: reduce fine-grain repetition while preserving
// low-frequency stains, sharp panel seams, alpha and periodic tile gutters.
// Operates on existing v3 sRGB art bytes, not on canonical geometry or state.
fn style_atlas(a: &mut Atlas) {
    let source = a.rgba.clone();
    for row in 0..3 {
        for material in MATERIALS {
            let (ox, oy) = tile_origin(material, row).expect("fixed atlas layout");
            for py in 0..STRIDE {
                for px in 0..STRIDE {
                    let x = (px + TILE - GUTTER) % TILE;
                    let y = (py + TILE - GUTTER) % TILE;
                    let i = ((oy - GUTTER + py) * WIDTH + ox - GUTTER + px) * 4;
                    let j = ((oy + y) * WIDTH + ox + x) * 4;
                    for ch in 0..3 {
                        let original = u32::from(source[j + ch]);
                        let mut weighted = 0u32;
                        for (dy, wy) in [1u32, 2, 1].into_iter().enumerate() {
                            for (dx, wx) in [1u32, 2, 1].into_iter().enumerate() {
                                let u = (x + TILE + dx - 1) % TILE;
                                let v = (y + TILE + dy - 1) % TILE;
                                weighted += u32::from(source[((oy + v) * WIDTH + ox + u) * 4 + ch])
                                    * wx
                                    * wy;
                            }
                        }
                        let low = (weighted + 8) / 16;
                        let value = match material {
                            Material::Concrete => ((3 * low + original + 2) / 4).saturating_sub(8),
                            Material::Asphalt => (3 * low + original + 2) / 4,
                            Material::Steel | Material::Paint => (low + original + 1) / 2,
                            Material::PanelJoint | Material::Glass => original,
                        };
                        a.rgba[i + ch] = value as u8;
                    }
                    a.rgba[i + 3] = 255;
                }
            }
        }
    }
}

fn bind(a: &[String]) -> Result<(), String> {
    if a.len() != 5 {
        return Err("usage: district-export bind MANIFEST GENERATOR PARAMS PLAN".into());
    }
    let m = Manifest::decode(&read(&a[1], 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(&a[2], 64 << 20)?)
        .map_err(|e| format!("{e:?}"))?;
    m.verify_parameters(&read(&a[3], 1 << 20)?)
        .map_err(|e| format!("{e:?}"))?;
    let p = BuildingPlan::decode(&read(&a[4], 64 << 20)?, &m).map_err(|e| format!("{e:?}"))?;
    let rooms = p
        .rooms
        .iter()
        .map(|r| {
            format!(
                r#"{{"id":"{}","bounds_cm":[{},{},{},{},{},{}]}}"#,
                hex(&r.id),
                r.bounds.min.x,
                r.bounds.min.y,
                r.bounds.min.z,
                r.bounds.max.x,
                r.bounds.max.y,
                r.bounds.max.z
            )
        })
        .collect::<Vec<_>>()
        .join(",");
    println!(
        r#"{{"world":"{}","building":"{}","parcel":"{}","history":"{}","source_hash":"{}","rooms":[{}]}}"#,
        hex(&m.world_id().bytes()),
        hex(&p.id),
        hex(&p.parcel),
        hex(&p.history),
        hex(&p.hash(&m).map_err(|e| format!("{e:?}"))?),
        rooms
    );
    Ok(())
}

// Separate noncanonical city-development adapter. Inputs are validated against
// the exact A04 export by city_pack.py; only source-world terrain is queried.
fn city(a: &[String]) -> Result<(), String> {
    if a.len() != 8 {
        return Err(
            "usage: district-export city MANIFEST GENERATOR PARAMS CITY_JSON LOT_TSV OUT EXPOSURE"
                .into(),
        );
    }
    let m = Manifest::decode(&read(&a[1], 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(&a[2], 64 << 20)?)
        .map_err(|e| format!("{e:?}"))?;
    let params = read(&a[3], 1 << 20)?;
    m.verify_parameters(&params).map_err(|e| format!("{e:?}"))?;
    let final_epoch = m.genesis().final_epoch;
    let calendar = years(&params, final_epoch)?;
    let source_world = hex(&m.world_id().bytes());
    let city_sha = hex(&commitment(&read(&a[4], 64 << 20)?));
    let input = read(&a[5], 1 << 20)?;
    let text = std::str::from_utf8(&input).map_err(|e| e.to_string())?;
    let lines: Vec<_> = text.lines().collect();
    if lines.is_empty() || lines.len() > MAX_LOTS {
        return Err("development window limit".into());
    }
    let exposure = a[7].parse::<u16>().map_err(|e| e.to_string())?;
    if exposure > 1000 {
        return Err("visual exposure".into());
    }
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    let out = Path::new(&a[6]);
    fs::create_dir_all(out).map_err(io_err)?;
    let mut seen = BTreeSet::new();
    for line in lines {
        let v: Vec<_> = line.split('\t').collect();
        if v.len() != 15 {
            return Err("bad development lot row".into());
        }
        let lot = parse_id(v[0])?;
        let building = parse_id(v[1])?;
        let _state = parse_id(v[2])?;
        let _construction = parse_id(v[3])?;
        if !seen.insert(lot) {
            return Err("duplicate development lot".into());
        }
        let x = v[4].parse::<i64>().map_err(|e| e.to_string())?;
        let z = v[5].parse::<i64>().map_err(|e| e.to_string())?;
        let ep = |i: usize| v[i].parse::<u32>().map_err(|e| e.to_string());
        let epochs = [ep(6)?, ep(7)?, ep(8)?];
        if epochs[0] > epochs[1] || epochs[1] > epochs[2] || epochs[2] != final_epoch {
            return Err("bad development lot epochs".into());
        }
        let q = produce_query(
            &m,
            &terrain,
            TerrainRequest {
                x,
                z,
                epoch: final_epoch,
                layer: 0,
            },
            None,
        )
        .map_err(|e| format!("{e:?}"))?;
        let mut rows = [Exposure {
            age_years: 0,
            moisture: q.sample.moisture,
            exposure,
            maintenance: 0,
            abandoned: false,
        }; 3];
        let age = |epoch: u32| -> Result<u32, String> {
            calendar
                .get(&epoch)
                .and_then(|year| year.checked_sub(calendar[&epochs[0]]))
                .ok_or("development calendar".into())
        };
        for i in 0..3 {
            rows[i].age_years = age(epochs[i])?.min(300) as u16;
            rows[i].maintenance = v[9 + i].parse::<u16>().map_err(|e| e.to_string())?;
            rows[i].abandoned = match v[12 + i] {
                "0" => false,
                "1" => true,
                _ => return Err("development abandonment flag".into()),
            };
        }
        // Never feed development IDs into canonical C1 visual_seed.
        let mut seed_input = b"STRATA/a06-city-art/dev-v1\0".to_vec();
        seed_input.extend_from_slice(&m.world_id().bytes());
        seed_input.extend_from_slice(&building);
        seed_input.extend_from_slice(&PROFILE_VERSION.to_le_bytes());
        let hash = commitment(&seed_input);
        let seed = u64::from_le_bytes(hash[..8].try_into().expect("fixed digest"));
        let mut art = atlas(seed, rows).map_err(|e| format!("{e:?}"))?;
        style_atlas(&mut art);
        let env = atmosphere(rows[2]).map_err(|e| format!("{e:?}"))?;
        let dir = out.join(v[0]);
        fs::create_dir(&dir).map_err(io_err)?;
        fs::write(dir.join("albedo.rgba"), &art.rgba).map_err(io_err)?;
        fs::write(dir.join("roughness.r8"), &art.roughness).map_err(io_err)?;
        let record = q.encode(&m).map_err(|e| format!("{e:?}"))?;
        fs::write(dir.join("source-terrain-query.c1"), record).map_err(io_err)?;
        let terrain_source = hex(&q.hash(&m).map_err(|e| format!("{e:?}"))?);
        let history_rows = rows
            .iter()
            .map(|r| {
                format!(
                    "[{},{},{},{},{}]",
                    r.age_years,
                    r.moisture,
                    r.exposure,
                    r.maintenance,
                    u8::from(r.abandoned)
                )
            })
            .collect::<Vec<_>>()
            .join(",");
        let data = format!(
            r#"{{"canonical_world":false,"source_world":"{}","source_city_sha256":"{}","parcel":"{}","building":"{}","history":"{}","build_event":"{}","terrain_source":"{}","center_cm":[{},{}],"birth_epoch":{},"age_years":{},"maintenance":{},"abandoned":{},"moisture":{},"soil":{},"biome":{},"terrain_quality":{},"profile_version":{},"atlas_version":{},"seed":"{}","history_rows":[{}],"environment":{{"vegetation":{},"cloud":{},"fog":{},"rain":{}}},"albedo_sha256":"{}","roughness_sha256":"{}"}}"#,
            source_world,
            city_sha,
            v[0],
            v[1],
            v[2],
            v[3],
            terrain_source,
            x,
            z,
            epochs[0],
            age(final_epoch)?,
            rows[2].maintenance,
            rows[2].abandoned,
            q.sample.moisture,
            q.sample.soil,
            q.sample.biome,
            q.sample.quality,
            PROFILE_VERSION,
            VISUAL_VERSION,
            seed,
            history_rows,
            env.vegetation,
            env.cloud,
            env.fog,
            env.rain,
            hex(&commitment(&art.rgba)),
            hex(&commitment(&art.roughness))
        );
        fs::write(dir.join("profile.json"), data + "\n").map_err(io_err)?;
    }
    Ok(())
}

fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().skip(1).collect();
    if a.first().is_some_and(|x| x == "city") {
        return city(&a);
    }
    if a.first().is_some_and(|x| x == "bind") {
        return bind(&a);
    }
    if !(7..=6 + MAX_LOTS).contains(&a.len()) {
        return Err(
            "usage: district-export MANIFEST GENERATOR PARAMS GRAPH EXPOSURE OUT LOT_ID...".into(),
        );
    }
    let m = Manifest::decode(&read(&a[0], 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(&a[1], 64 << 20)?)
        .map_err(|e| format!("{e:?}"))?;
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
    let ids = a[6..]
        .iter()
        .map(|s| parse_id(s))
        .collect::<Result<BTreeSet<_>, _>>()?;
    if ids.len() != a.len() - 6 {
        return Err("duplicate lot".into());
    }
    let out = Path::new(&a[5]);
    fs::create_dir_all(out).map_err(io_err)?;
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    for id in ids {
        let events: Vec<_> = graph
            .events
            .iter()
            .filter(|e| e.parcel == Some(id))
            .collect();
        let latest = events
            .iter()
            .max_by_key(|e| (e.epoch, e.stage, e.id))
            .ok_or("missing parcel events")?;
        let build = events
            .iter()
            .filter(|e| e.kind == 6)
            .max_by_key(|e| (e.epoch, e.stage, e.id))
            .ok_or("missing build event")?;
        if build.epoch > final_epoch || latest.epoch < build.epoch || latest.subject != id {
            return Err("unsupported lot lineage".into());
        }
        let request = TerrainRequest {
            x: build.anchor.x,
            z: build.anchor.z,
            epoch: final_epoch,
            layer: 0,
        };
        let query = produce_query(&m, &terrain, request, None).map_err(|e| format!("{e:?}"))?;
        let age = |epoch: u32| -> Result<u32, String> {
            calendar
                .get(&epoch)
                .and_then(|year| year.checked_sub(calendar[&build.epoch]))
                .ok_or("invalid age".into())
        };
        let epochs = [
            build.epoch,
            final_epoch.saturating_sub(1).max(build.epoch),
            final_epoch,
        ];
        let mut rows = [Exposure {
            age_years: 0,
            moisture: query.sample.moisture,
            exposure,
            maintenance: 0,
            abandoned: false,
        }; 3];
        for (i, epoch) in epochs.into_iter().enumerate() {
            let state = events
                .iter()
                .filter(|e| e.epoch <= epoch && (e.epoch, e.stage) >= (build.epoch, build.stage))
                .max_by_key(|e| (e.epoch, e.stage, e.id))
                .ok_or("missing lot state")?;
            rows[i].age_years = age(epoch)?.min(300) as u16;
            rows[i].maintenance = state.maintenance;
            rows[i].abandoned = state.abandoned;
        }
        let seed = visual_seed(&m, id, PROFILE_VERSION, 0);
        let mut a = atlas(seed, rows).map_err(|e| format!("{e:?}"))?;
        style_atlas(&mut a);
        let environment = atmosphere(rows[2]).map_err(|e| format!("{e:?}"))?;
        let lot = hex(&id);
        let dir = out.join(&lot);
        fs::create_dir(&dir).map_err(io_err)?;
        fs::write(dir.join("albedo.rgba"), &a.rgba).map_err(io_err)?;
        fs::write(dir.join("roughness.r8"), &a.roughness).map_err(io_err)?;
        let q = query.encode(&m).map_err(|e| format!("{e:?}"))?;
        fs::write(dir.join("terrain-query.c1"), q).map_err(io_err)?;
        let qhash = hex(&query.hash(&m).map_err(|e| format!("{e:?}"))?);
        let history_rows = rows
            .iter()
            .map(|r| {
                format!(
                    "[{},{},{},{},{}]",
                    r.age_years,
                    r.moisture,
                    r.exposure,
                    r.maintenance,
                    u8::from(r.abandoned)
                )
            })
            .collect::<Vec<_>>()
            .join(",");
        let material_ids = MATERIALS
            .iter()
            .map(|m| m.id().to_string())
            .collect::<Vec<_>>()
            .join(",");
        let data = format!(
            r#"{{"world":"{}","parcel":"{}","history":"{}","build_event":"{}","history_source":"{}","terrain_source":"{}","center_cm":[{},{}],"birth_epoch":{},"final_epoch":{},"age_years":{},"maintenance":{},"abandoned":{},"moisture":{},"soil":{},"biome":{},"terrain_quality":{},"profile_version":{},"atlas_version":{},"seed":"{}","history_rows":[{}],"material_ids":[{}],"environment":{{"vegetation":{},"cloud":{},"fog":{},"rain":{}}},"albedo_sha256":"{}","roughness_sha256":"{}"}}"#,
            hex(&m.world_id().bytes()),
            lot,
            hex(&latest.id),
            hex(&build.id),
            graph_hash,
            qhash,
            query.request.x,
            query.request.z,
            build.epoch,
            final_epoch,
            age(final_epoch)?,
            latest.maintenance,
            latest.abandoned,
            query.sample.moisture,
            query.sample.soil,
            query.sample.biome,
            query.sample.quality,
            PROFILE_VERSION,
            VISUAL_VERSION,
            seed,
            history_rows,
            material_ids,
            environment.vegetation,
            environment.cloud,
            environment.fog,
            environment.rain,
            hex(&commitment(&a.rgba)),
            hex(&commitment(&a.roughness))
        );
        fs::write(dir.join("profile.json"), data + "\n").map_err(io_err)?;
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use strata_decay::{HEIGHT, SCENARIOS};
    #[test]
    fn bounded_calendar_and_ids() {
        assert!(parse_id(&"a".repeat(64)).is_ok());
        assert!(parse_id(&"A".repeat(64)).is_err());
        assert!(parse_id("dead").is_err());
        assert_eq!(
            years(b"epoch.0.year=0\nepoch.1.year=20\n", 1).unwrap()[&1],
            20
        );
        for bad in [
            b"epoch.0.year=0\n".as_slice(),
            b"epoch.0.year=20\nepoch.1.year=20\n",
            b"epoch.0.year=0\nepoch.0.year=1\nepoch.1.year=20\n",
        ] {
            assert!(years(bad, 1).is_err());
        }
    }
    #[test]
    fn style_preserves_periodic_gutters_and_reduces_fine_noise() {
        let baseline = atlas(42, SCENARIOS).unwrap();
        let mut a = atlas(42, SCENARIOS).unwrap();
        style_atlas(&mut a);
        assert_eq!(a.rgba.len(), WIDTH * HEIGHT * 4);
        assert_eq!(a.roughness, baseline.roughness);
        let mut before = 0u64;
        let mut after = 0u64;
        for row in 0..3 {
            for m in MATERIALS {
                let (ox, oy) = tile_origin(m, row).unwrap();
                for py in 0..STRIDE {
                    for px in 0..STRIDE {
                        let i = ((oy - GUTTER + py) * WIDTH + ox - GUTTER + px) * 4;
                        let j = ((oy + (py + TILE - GUTTER) % TILE) * WIDTH
                            + ox
                            + (px + TILE - GUTTER) % TILE)
                            * 4;
                        assert_eq!(&a.rgba[i..i + 4], &a.rgba[j..j + 4]);
                        assert_eq!(a.rgba[i + 3], 255);
                        if matches!(m, Material::PanelJoint | Material::Glass) {
                            assert_eq!(&a.rgba[i..i + 4], &baseline.rgba[i..i + 4]);
                        }
                    }
                }
                if m == Material::Concrete {
                    for y in 0..TILE {
                        for x in 0..TILE {
                            let i = ((oy + y) * WIDTH + ox + x) * 4;
                            let j = ((oy + y) * WIDTH + ox + (x + 1) % TILE) * 4;
                            before += u64::from(baseline.rgba[i].abs_diff(baseline.rgba[j]));
                            after += u64::from(a.rgba[i].abs_diff(a.rgba[j]));
                        }
                    }
                }
            }
        }
        assert!(
            after * 100 < before * 85,
            "concrete fine variation not sufficiently reduced"
        );
    }
}
