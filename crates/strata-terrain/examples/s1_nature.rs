//! Diagnostic/export only. Does not select a settlement or alter semantic fields.
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::path::Path;
use strata_core::{hex, Manifest};
use strata_terrain::{basin, produce_query, produce_tile, read_s1_manifest, region_evidence};
use strata_world::records::{TerrainRequest, TerrainTile};

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 4 {
        return Err("usage: s1_nature MANIFEST GENERATOR PARAMS OUTPUT".into());
    }
    let manifest = read_s1_manifest(
        &fs::read(&args[0])?,
        &fs::read(&args[1])?,
        &fs::read(&args[2])?,
    )
    .map_err(|e| format!("{e:?}"))?;
    let out = Path::new(&args[3]);
    // Output must be new: incomplete exports cannot masquerade as an old pass.
    fs::create_dir(out)?;
    run(&manifest, out)
}

fn run(m: &Manifest, out: &Path) -> Result<(), Box<dyn std::error::Error>> {
    let terrain = basin(m).map_err(|e| format!("{e:?}"))?;
    let id = hex(&m.world_id().bytes());
    let mut cells = BufWriter::new(File::create(out.join("cells.csv"))?);
    let mut records = BufWriter::new(File::create(out.join("queries.bin"))?);
    let mut index = BufWriter::new(File::create(out.join("queries.csv"))?);
    writeln!(
        cells,
        "x,z,x_cm,z_cm,natural_y,slope_permille,biome,water_y,flood_risk,suitability,resource,soil,moisture,discharge,quality"
    )?;
    writeln!(index, "x,z,offset,length,hash")?;
    let mut offset = 0usize;
    for z in 0..16 {
        for x in -16..16 {
            let req = TerrainRequest {
                x: x * 25_000,
                z: z * 25_000,
                epoch: 0,
                layer: 0,
            };
            let q = produce_query(m, &terrain, req, None).map_err(|e| format!("{e:?}"))?;
            let s = &q.sample;
            let water = s.water_y.map(|v| v.to_string()).unwrap_or_default();
            writeln!(
                cells,
                "{x},{z},{},{},{},{},{},{water},{},{},{},{},{},{},{}",
                x * 25_000,
                z * 25_000,
                s.natural_y,
                s.slope_permille,
                s.biome,
                s.flood_risk,
                s.suitability,
                s.resource,
                s.soil,
                s.moisture,
                s.discharge,
                s.quality
            )?;
            let bytes = q.encode(m).map_err(|e| format!("{e:?}"))?;
            let hash = q.hash(m).map_err(|e| format!("{e:?}"))?;
            writeln!(index, "{x},{z},{offset},{},{}", bytes.len(), hex(&hash))?;
            records.write_all(&bytes)?;
            offset += bytes.len();
        }
    }
    cells.flush()?;
    index.flush()?;
    records.flush()?;

    let epoch = m.genesis().final_epoch;
    let mut evidence = String::new();
    for (name, rx) in [("west", -1), ("east", 0)] {
        let forward = region_evidence(m, &terrain, rx, epoch, None, false)
            .map_err(|e| format!("{e:?}"))?;
        let reverse = region_evidence(m, &terrain, rx, epoch, None, true)
            .map_err(|e| format!("{e:?}"))?;
        if forward != reverse {
            return Err("natural region traversal mismatch".into());
        }
        let mut f = BufWriter::new(File::create(out.join(format!("{name}-0.bin")))?);
        let mut csv = BufWriter::new(File::create(out.join(format!("{name}-0.csv")))?);
        writeln!(csv, "cx,cz,hash")?;
        for z in 0..40 {
            for x in 0..40 {
                let t = produce_tile(m, &terrain, (rx * 40 + x, z), epoch, None)
                    .map_err(|e| format!("{e:?}"))?;
                if t.record.len() != 1057 {
                    return Err("unexpected type10 record length".into());
                }
                let decoded = TerrainTile::decode(&t.record, m).map_err(|e| format!("{e:?}"))?;
                if decoded != t.tile {
                    return Err("type10 roundtrip mismatch".into());
                }
                f.write_all(&t.record)?;
                writeln!(csv, "{},{},{}", rx * 40 + x, z, hex(&t.source_hash))?;
            }
        }
        f.flush()?;
        csv.flush()?;
        evidence.push_str(&format!("{name}-0={}\n", hex(&forward)));
    }

    let mut seam = BufWriter::new(File::create(out.join("seam.csv"))?);
    writeln!(seam, "z_cm,west_y_cm,east_y_cm")?;
    for z in 0..40 {
        let a = produce_tile(m, &terrain, (-1, z), epoch, None)
            .map_err(|e| format!("{e:?}"))?;
        let b = produce_tile(m, &terrain, (0, z), epoch, None)
            .map_err(|e| format!("{e:?}"))?;
        for row in 0..11 {
            let west = a.tile.heights[row * 11 + 10];
            let east = b.tile.heights[row * 11];
            if west != east {
                return Err("x=0 natural seam mismatch".into());
            }
            if row < 10 || z == 39 {
                writeln!(seam, "{},{west},{east}", z * 10_000 + row as i64 * 1000)?;
            }
        }
    }
    seam.flush()?;
    let indices = TerrainTile::indices();
    if indices != strata_terrain::c1::TerrainTile::indices()
        || indices.len() != 600
        || indices.iter().any(|&i| i >= 121)
    {
        return Err("terrain triangle indices differ".into());
    }
    let mut f = BufWriter::new(File::create(out.join("triangles.bin"))?);
    for i in indices {
        f.write_all(&i.to_le_bytes())?;
    }
    f.flush()?;
    fs::write(out.join("manifest.bin"), m.encode())?;
    fs::write(out.join("region-evidence.txt"), evidence)?;
    fs::write(
        out.join("world.txt"),
        format!("{id}\nquality=0\nnatural_only=true\n"),
    )?;
    println!("A03 natural: world={id} cells=512 tiles=3200 seam_vertices=401 quality=0");
    Ok(())
}
