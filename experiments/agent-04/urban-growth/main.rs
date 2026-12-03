//! Native bridge for the successor city plan. Never writes a genesis manifest.
use std::{fmt::Write as _, fs, path::Path};
use strata_core::hex;
use strata_history::urban::{grow, Ground, Input, TownSeed};
use strata_terrain::{basin, read_s1_manifest};

fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 4 {
        return Err("usage: urban-growth INPUT_DIR OUTPUT_TSV forward|reverse".into());
    }
    let dir = Path::new(&args[1]);
    let read = |name| fs::read(dir.join(name)).map_err(|e| e.to_string());
    let m = read_s1_manifest(
        &read("manifest.bin")?,
        &read("generator.txt")?,
        &read("params.txt")?,
    )
    .map_err(|e| format!("{e:?}"))?;
    let world = m.world_id().bytes();
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    let raw = String::from_utf8(read("input.tsv")?).map_err(|e| e.to_string())?;
    let mut seeds = Vec::new();
    let mut trunk = Vec::new();
    let mut rail = Vec::new();
    for row in raw.lines() {
        let c: Vec<_> = row.split('\t').collect();
        let number = |i: usize| -> Result<i64, String> {
            c.get(i)
                .ok_or("short input row")?
                .parse()
                .map_err(|_| "invalid integer".into())
        };
        match c.as_slice() {
            ["T", _, _, _, _, _] => seeds.push(TownSeed {
                town: u8::try_from(number(1)?).map_err(|_| "invalid town")?,
                origin: (number(2)?, number(3)?),
                catchment: u32::try_from(number(4)?).map_err(|_| "invalid catchment")?,
                ore: u32::try_from(number(5)?).map_err(|_| "invalid reserve")?,
            }),
            ["R", _, _] => trunk.push((number(1)?, number(2)?)),
            ["L", _, _] => rail.push((number(1)?, number(2)?)),
            _ => return Err("invalid input row".into()),
        }
    }
    let input = Input {
        source_world: world,
        towns: seeds.try_into().map_err(|_| "expected two towns")?,
        trunk,
        rail,
    };
    let reverse = match args[3].as_str() {
        "forward" => false,
        "reverse" => true,
        _ => return Err("invalid order".into()),
    };
    let city = grow(&input, reverse, |(x, z)| {
        let s = terrain
            .query(world, x, z, 0, 0)
            .map_err(|e| format!("query {x},{z}: {e:?}"))?;
        let y = terrain
            .mesh_surface_y(world, x, z, 0, None)
            .map_err(|e| format!("mesh {x},{z}: {e:?}"))?;
        Ok(Ground {
            y,
            water: s.water_y.is_some() || s.biome != 1,
            slope: s.slope_permille,
            flood: s.flood_risk,
            suitability: s.suitability,
        })
    })?;
    let mut output = String::new();
    writeln!(output, "W\t{}", hex(&city.source_world)).unwrap();
    let positions = |values: &[[i64; 3]]| {
        values
            .iter()
            .map(|p| format!("{},{},{}", p[0], p[1], p[2]))
            .collect::<Vec<_>>()
            .join(";")
    };
    for f in &city.frames {
        for t in &f.towns {
            let v = &t.metrics;
            writeln!(
                output,
                "T\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                f.epoch,
                t.town,
                t.origin.0,
                t.origin.1,
                v.target_population,
                v.population,
                v.housing,
                v.jobs,
                v.workshop_jobs,
                v.mined,
                v.ore_remaining,
                v.migration,
                v.unmet_housing,
                v.unmet_workshop_jobs,
                v.rejected_blocks,
                v.rejected_lots,
                v.infill,
                v.expansion,
                v.replacements,
                t.lots.len()
            )
            .unwrap();
            for s in &t.streets {
                writeln!(
                    output,
                    "R\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                    f.epoch,
                    t.town,
                    hex(&s.id),
                    hex(&s.event),
                    s.born,
                    s.a.0,
                    s.a.1,
                    s.b.0,
                    s.b.1,
                    u8::from(s.rail_intersection),
                    positions(&s.samples)
                )
                .unwrap();
            }
            for b in &t.blocks {
                writeln!(
                    output,
                    "B\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
                    f.epoch,
                    t.town,
                    hex(&b.id),
                    hex(&b.event),
                    b.born,
                    b.corner.0,
                    b.corner.1,
                    b.streets
                        .iter()
                        .map(|id| hex(id))
                        .collect::<Vec<_>>()
                        .join(",")
                )
                .unwrap();
            }
            for l in &t.lots {
                writeln!(output,"L\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{},{},{},{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",f.epoch,t.town,hex(&l.id),hex(&l.building),hex(&l.event),hex(&l.block),hex(&l.street),l.use_kind.name(),l.born,l.renovated,l.bounds[0],l.bounds[1],l.bounds[2],l.bounds[3],positions(&[l.entrance]),positions(&l.approach),l.pad_relief_cm,l.occupancy,l.use_kind.housing(),l.use_kind.jobs(),l.maintenance,u8::from(l.abandoned)).unwrap();
            }
        }
    }
    for e in &city.events {
        writeln!(
            output,
            "E\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            hex(&e.id),
            e.town,
            e.epoch,
            e.stage,
            e.kind,
            hex(&e.subject),
            e.predecessors
                .iter()
                .map(|id| hex(id))
                .collect::<Vec<_>>()
                .join(",")
        )
        .unwrap();
    }
    fs::write(&args[2], output).map_err(|e| e.to_string())
}
