use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::path::Path;
use std::time::Instant;
use strata_a03_c1_bridge::{
    basin, grade_from_shared, produce_tile, read_s1_manifest, region_evidence,
};
use strata_core::{hex, Manifest};
use strata_world::records::{GradeOverlay as SharedGrade, TerrainTile};

fn load_grade(path: &str, m: &Manifest) -> Result<Vec<SharedGrade>, String> {
    let text = fs::read_to_string(path).map_err(|e| e.to_string())?;
    if text.len() > 1_048_576 {
        return Err("grade file too large".into());
    }
    let mut lines = text.lines();
    if lines.next() != Some(hex(&m.world_id().bytes()).as_str()) {
        return Err("grade WorldId mismatch".into());
    }
    let mut patches = Vec::new();
    for line in lines {
        if patches.len() >= 4096 {
            return Err("too many grade patches".into());
        }
        let fields: Vec<_> = line.split(',').collect();
        if fields.len() != 7
            || fields[0].len() != 64
            || !fields[0].bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c))
        {
            return Err("invalid patch".into());
        }
        let mut parcel = [0; 32];
        for (i, b) in parcel.iter_mut().enumerate() {
            *b = u8::from_str_radix(&fields[0][i * 2..i * 2 + 2], 16)
                .map_err(|e| e.to_string())?;
        }
        let n = |i: usize| fields[i].parse::<i64>().map_err(|e| e.to_string());
        patches.push(SharedGrade {
            parcel,
            min_x: n(1)?,
            min_z: n(2)?,
            max_x: n(3)?,
            max_z: n(4)?,
            epoch: u32::try_from(n(5)?).map_err(|e| e.to_string())?,
            delta_cm: i32::try_from(n(6)?).map_err(|e| e.to_string())?,
        });
    }
    if patches.is_empty() {
        return Err("missing A04 grade patches".into());
    }
    Ok(patches)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if args.len() != 5 {
        return Err("usage: MANIFEST GENERATOR PARAMS GRADE_CSV OUTPUT".into());
    }
    let m = read_s1_manifest(&fs::read(&args[0])?, &fs::read(&args[1])?, &fs::read(&args[2])?)
        .map_err(|e| format!("{e:?}"))?;
    let patches = load_grade(&args[3], &m)?;
    let start = Instant::now();
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    let generation_us = start.elapsed().as_micros();
    let grade = grade_from_shared(&m, &terrain, 6, &patches).map_err(|e| format!("{e:?}"))?;
    let out = Path::new(&args[4]);
    fs::create_dir_all(out)?;
    strata_a03_terrain::atlas::write_basin(&terrain, 0, generation_us, out)?;
    let id = hex(&m.world_id().bytes());
    let html = fs::read_to_string(out.join("index.html"))?
        .replace("Rust fixture ·", "S1 natural terrain ·")
        .replace("Rust data loaded · seed '+data.getBigUint64(28,true)", &format!("Rust data loaded · WorldId '+ '{id}'"));
    let html = html.replace(
        "<aside><strong>",
        "<aside><a href=\"./engineering.html\">S1 engineered terrain (10 m)</a><p></p><strong>",
    );
    fs::write(out.join("index.html"), html)?;
    fs::write(out.join("engineering.html"), include_str!("engineering.html"))?;
    fs::write(out.join("manifest.bin"), m.encode())?;
    fs::write(out.join("world.txt"), format!("{id}\nquality=0\n"))?;
    fs::write(out.join("grade.csv"), fs::read(&args[3])?)?;
    let mut evidence = String::new();
    for layer in 0..=1 {
        let overlay = if layer == 1 { Some(&grade) } else { None };
        for (name, rx) in [("west", -1), ("east", 0)] {
            let hash = region_evidence(&m, &terrain, rx, 6, overlay, false)
                .map_err(|e| format!("{e:?}"))?;
            let reverse = region_evidence(&m, &terrain, rx, 6, overlay, true)
                .map_err(|e| format!("{e:?}"))?;
            if hash != reverse {
                return Err("region order mismatch".into());
            }
            evidence.push_str(&format!("{name}-{layer}={}\n", hex(&hash)));
            let mut records = BufWriter::new(File::create(out.join(format!("{name}-{layer}.bin")))?);
            let mut index = BufWriter::new(File::create(out.join(format!("{name}-{layer}.csv")))?);
            writeln!(index, "cx,cz,hash")?;
            for z in 0..40 {
                for x in 0..40 {
                    let chunk = (rx * 40 + x, z);
                    let t = produce_tile(&m, &terrain, chunk, 6, overlay)
                        .map_err(|e| format!("{e:?}"))?;
                    records.write_all(&t.record)?;
                    writeln!(index, "{},{},{}", chunk.0, chunk.1, hex(&t.source_hash))?;
                }
            }
            records.flush()?;
            index.flush()?;
        }
        for z in 0..40 {
            let a = produce_tile(&m, &terrain, (-1, z), 6, overlay).map_err(|e| format!("{e:?}"))?;
            let b = produce_tile(&m, &terrain, (0, z), 6, overlay).map_err(|e| format!("{e:?}"))?;
            for row in 0..11 {
                if a.tile.heights[row * 11 + 10] != b.tile.heights[row * 11] {
                    return Err("x=0 seam mismatch".into());
                }
            }
        }
    }
    fs::write(out.join("region-evidence.txt"), evidence)?;
    let mut triangles = BufWriter::new(File::create(out.join("triangles.bin"))?);
    for i in TerrainTile::indices() {
        triangles.write_all(&i.to_le_bytes())?;
    }
    triangles.flush()?;
    Ok(())
}
