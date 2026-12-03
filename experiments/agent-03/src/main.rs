use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::Path;
use std::time::Instant;
use strata_a03_terrain::{MacroTerrain, Sample, Water, REGIONS_PER_MACRO, REGION_STEPS, SIDE};

fn ppm(
    path: &Path,
    samples: &[Sample],
    side: usize,
    pixel: impl Fn(&Sample) -> [u8; 3],
) -> io::Result<()> {
    let mut f = BufWriter::new(File::create(path)?);
    writeln!(f, "P6\n{side} {side}\n255")?;
    for s in samples {
        f.write_all(&pixel(s))?;
    }
    f.flush()
}

fn byte(v: i64) -> u8 {
    v.clamp(0, 255) as u8
}

fn water_color(s: &Sample) -> [u8; 3] {
    match s.water {
        Water::Ocean => [20, 45, 80],
        Water::Lake => [65, 140, 180],
        Water::River => [45, 190, 230],
        Water::Land => {
            let v = byte(25 + i64::from(s.discharge.ilog2()) * 14);
            [v, v, v]
        }
    }
}

fn layers(dir: &Path, prefix: &str, a: &[Sample], side: usize) -> io::Result<()> {
    ppm(&dir.join(format!("{prefix}-height.ppm")), a, side, |s| {
        let v = byte((i64::from(s.natural_cm) + 100_000) * 255 / 350_000);
        [v, v, v]
    })?;
    ppm(
        &dir.join(format!("{prefix}-flow.ppm")),
        a,
        side,
        water_color,
    )?;
    ppm(&dir.join(format!("{prefix}-slope.ppm")), a, side, |s| {
        let v = byte(i64::from(s.slope_permille) * 255 / 500);
        [v, v, v]
    })?;
    ppm(&dir.join(format!("{prefix}-moisture.ppm")), a, side, |s| {
        [30, byte(i64::from(s.moisture) * 255 / 1000), 90]
    })?;
    ppm(
        &dir.join(format!("{prefix}-suitability.ppm")),
        a,
        side,
        |s| {
            [
                byte(255 - i64::from(s.suitability) * 255 / 1000),
                byte(i64::from(s.suitability) * 255 / 1000),
                30,
            ]
        },
    )?;
    Ok(())
}

fn csv(path: &Path, a: &[Sample]) -> io::Result<()> {
    let mut f = BufWriter::new(File::create(path)?);
    writeln!(f, "x,y,natural_cm,drainage_cm,slope_permille,temperature,moisture,rock,soil,minerals,rainfall,discharge,down_x,down_y,outlet_x,outlet_y,water,flood_risk,suitability")?;
    for s in a {
        let (dx, dy) = s
            .downstream
            .map(|(x, y)| (x.to_string(), y.to_string()))
            .unwrap_or_default();
        writeln!(
            f,
            "{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{:?},{},{}",
            s.x,
            s.y,
            s.natural_cm,
            s.drainage_cm,
            s.slope_permille,
            s.temperature,
            s.moisture,
            s.rock,
            s.soil,
            s.minerals,
            s.rainfall,
            s.discharge,
            dx,
            dy,
            s.outlet.0,
            s.outlet.1,
            s.water,
            s.flood_risk,
            s.suitability
        )?;
    }
    f.flush()
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.len() != 4 {
        return Err("usage: strata-a03-terrain SEED MACRO_X MACRO_Y OUTPUT_DIR".into());
    }
    let seed: u64 = args[0].parse()?;
    let mx: i32 = args[1].parse()?;
    let my: i32 = args[2].parse()?;
    let dir = Path::new(&args[3]);
    let start = Instant::now();
    let m = MacroTerrain::generate(seed, mx, my).map_err(|e| format!("{e:?}"))?;
    let elapsed = start.elapsed();
    let rx = mx * REGIONS_PER_MACRO + 7;
    let ry = my * REGIONS_PER_MACRO + 7;
    let a = m.region(rx, ry).map_err(|e| format!("{e:?}"))?;
    let b = m.region(rx + 1, ry).map_err(|e| format!("{e:?}"))?;
    fs::create_dir_all(dir)?;
    layers(dir, "macro", m.samples(), SIDE)?;
    layers(dir, "west", &a, REGION_STEPS + 1)?;
    layers(dir, "east", &b, REGION_STEPS + 1)?;
    csv(&dir.join("macro.csv"), m.samples())?;
    csv(&dir.join("west.csv"), &a)?;
    csv(&dir.join("east.csv"), &b)?;
    let metrics = format!("seed={seed}\nmacro={mx},{my}\nregions={rx},{ry};{},{}\nsamples={}\ngeneration_us={}\nretained_sample_bytes={}\n",
        rx + 1, ry, m.samples().len(), elapsed.as_micros(), m.retained_sample_bytes());
    fs::write(dir.join("metrics.txt"), &metrics)?;
    print!("{metrics}");
    strata_a03_terrain::atlas::write_fixture(seed, mx, my, &dir.join("web"))?;
    Ok(())
}
