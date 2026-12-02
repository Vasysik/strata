//! Execute the organic planner against actual 004 natural data, as a regression input only.
use std::collections::BTreeSet;
use std::{fmt::Write as _, fs, path::Path};
use strata_core::{commitment, hex};
use strata_history::organic::{Ground, Mode, Planner, Point, Town, Window};
use strata_terrain::{basin, read_s1_manifest};

fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().collect();
    if a.len() != 4 {
        return Err("usage: organic INPUT_DIR OUTPUT.tsv forward|reverse".into());
    }
    let p = Path::new(&a[1]);
    let read = |name| fs::read(p.join(name)).map_err(|e| e.to_string());
    let m = read_s1_manifest(
        &read("manifest.bin")?,
        &read("generator.txt")?,
        &read("params.txt")?,
    )
    .map_err(|e| format!("{e:?}"))?;
    let world = m.world_id().bytes();
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    let input = read("input.tsv")?;
    let mut towns = Vec::new();
    for row in String::from_utf8(input.clone())
        .map_err(|e| e.to_string())?
        .lines()
    {
        let c: Vec<_> = row.split('\t').collect();
        if c.len() != 10 {
            return Err("town input fields".into());
        }
        let n = |i: usize| c[i].parse::<i64>().map_err(|e| e.to_string());
        let mut target = [0; 7];
        for (i, value) in target.iter_mut().enumerate() {
            *value = u32::try_from(n(i + 3)?).map_err(|_| "population")?
        }
        towns.push(Town {
            id: u8::try_from(n(0)?).map_err(|_| "town id")?,
            anchor: (n(1)?, n(2)?),
            population_targets: target,
        });
    }
    if towns.len() != 2 {
        return Err("expected two towns".into());
    }
    towns.sort_by_key(|t| t.id);
    let mut bytes = world.to_vec();
    bytes.extend_from_slice(&input);
    bytes.extend_from_slice(b"organic-v1");
    bytes.extend_from_slice(&read("source.json")?);
    bytes.extend_from_slice(include_bytes!(
        "../../../crates/strata-history/src/organic.rs"
    ));
    bytes.extend_from_slice(include_bytes!("main.rs"));
    let context = commitment(&bytes);
    let mut planner = Planner::new(|(x, z)| {
        let s = terrain
            .query(world, x, z, 0, 0)
            .map_err(|e| format!("query {x},{z}: {e:?}"))?;
        let y = terrain
            .mesh_surface_y(world, x, z, 0, None)
            .map_err(|e| format!("surface {x},{z}: {e:?}"))?;
        Ok(Ground {
            y_cm: y,
            water: s.water_y.is_some() || s.biome != 1,
            flood: s.flood_risk,
            suitability: s.suitability,
            slope: s.slope_permille,
        })
    });
    let macro_window = Window {
        min: (-400000, 0),
        max: (375000, 375000),
        step: 25000,
    };
    let road = planner
        .route(
            macro_window,
            towns[0].anchor,
            towns[1].anchor,
            Mode::Road,
            &BTreeSet::new(),
        )?
        .ok_or("no actual interregional road")?;
    let rail = planner.rail_proposal(macro_window, &road)?;
    let points = |p: &[Point]| {
        p.iter()
            .map(|(x, z)| format!("{x},{z}"))
            .collect::<Vec<_>>()
            .join(";")
    };
    let mut out = String::new();
    writeln!(out, "W\t{}\t{}", hex(&world), hex(&context)).unwrap();
    writeln!(
        out,
        "R\troad\t{}\t{}\t{}\t{}",
        road.cost,
        road.length_cm,
        road.max_grade_permille,
        points(&road.points)
    )
    .unwrap();
    if let Some(r) = rail {
        for (name, v) in [
            ("rail-candidate", r.mainline),
            ("west-transfer", r.west_transfer),
            ("east-transfer", r.east_transfer),
        ] {
            writeln!(
                out,
                "R\t{name}\t{}\t{}\t{}\t{}",
                v.cost,
                v.length_cm,
                v.max_grade_permille,
                points(&v.points)
            )
            .unwrap()
        }
    } else {
        writeln!(
            out,
            "X\trail\tno_separate_grade_turn_and_transfer_feasible_route"
        )
        .unwrap()
    }
    let mut districts = Vec::new();
    let reverse = match a[3].as_str() {
        "forward" => false,
        "reverse" => true,
        _ => return Err("order".into()),
    };
    for i in if reverse { [1, 0] } else { [0, 1] } {
        let t = towns[i];
        let (x, z) = t.anchor;
        let rx = x.div_euclid(400000) * 400000;
        let w = Window {
            min: ((x - 50000).max(rx), (z - 50000).max(0)),
            max: ((x + 50000).min(rx + 397500), (z + 50000).min(397500)),
            step: 2500,
        };
        let b = if i == 0 {
            road.points[1]
        } else {
            road.points[road.points.len() - 2]
        };
        let bearing = ((b.0 - x).signum(), (b.1 - z).signum());
        districts.push(planner.district(context, t, w, bearing)?);
    }
    districts.sort_by_key(|d| d.town.id);
    for d in districts {
        let t = d.town.id;
        for f in &d.frames {
            writeln!(
                out,
                "F\t{t}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                f.epoch,
                f.population_target,
                f.housed,
                f.housing,
                f.workshop_jobs,
                f.public_capacity,
                f.streets,
                f.lots
            )
            .unwrap()
        }
        for s in &d.streets {
            writeln!(
                out,
                "S\t{t}\t{}\t{}\t{}\t{}\t{}",
                hex(&s.id),
                s.parent.map(|p| hex(&p)).unwrap_or_else(|| "-".into()),
                s.born,
                s.width_cm,
                points(&[s.a, s.b])
            )
            .unwrap()
        }
        for l in &d.lots {
            writeln!(
                out,
                "L\t{t}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                hex(&l.id),
                hex(&l.street),
                l.born,
                l.purpose.name(),
                l.capacity,
                l.width_cm,
                l.depth_cm,
                l.grade_min_cm,
                l.grade_max_cm,
                points(&l.corners),
                points(&[l.road_attachment, l.entrance])
            )
            .unwrap()
        }
        let mut summaries = Vec::new();
        for r in if reverse {
            [(0, 0), (-1, 0)]
        } else {
            [(-1, 0), (0, 0)]
        } {
            summaries.push(d.region_summary(r));
        }
        summaries.sort_by_key(|s| s.region);
        for s in summaries {
            writeln!(
                out,
                "M\t{t}\t{},{}\t{}\t{}",
                s.region.0,
                s.region.1,
                s.street_ids
                    .iter()
                    .map(|id| hex(id))
                    .collect::<Vec<_>>()
                    .join(","),
                s.lot_ids
                    .iter()
                    .map(|id| hex(id))
                    .collect::<Vec<_>>()
                    .join(",")
            )
            .unwrap()
        }
    }
    fs::write(&a[2], out).map_err(|e| e.to_string())
}
