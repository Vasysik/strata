//! Static Pages bundle: Rust-generated binary fields, JS is display only.

use crate::c1::{BasinTerrain, TerrainTile, BASIN_SIDE, CHUNK_CM};
use crate::{Water, STEP_CM};
use std::fs::{self, File};
use std::io::{self, BufWriter, Write};
use std::path::Path;
use std::time::Instant;

pub fn write_fixture(seed: u64, mx: i32, mz: i32, dir: &Path) -> io::Result<()> {
    let start = Instant::now();
    let basin =
        BasinTerrain::fixture(seed, mx, mz).map_err(|e| io::Error::other(format!("{e:?}")))?;
    write_basin(&basin, seed, start.elapsed().as_micros(), dir)
}

/// Export an already generated basin without recreating its natural fields.
/// seed_tag is a display tag only; S1 exports replace it with full WorldId.
pub fn write_basin(
    basin: &BasinTerrain,
    seed_tag: u64,
    generation_us: u128,
    dir: &Path,
) -> io::Result<()> {
    let (ox, oz) = basin.origin();
    fs::create_dir_all(dir)?;
    let mut f = BufWriter::new(File::create(dir.join("terrain.bin"))?);
    f.write_all(b"A03ATLS1")?;
    f.write_all(&(BASIN_SIDE as u32).to_le_bytes())?;
    f.write_all(&ox.to_le_bytes())?;
    f.write_all(&oz.to_le_bytes())?;
    f.write_all(&seed_tag.to_le_bytes())?;
    // 24 bytes per sample, little endian, no native padding.
    for s in basin.samples() {
        f.write_all(&s.natural_cm.to_le_bytes())?;
        f.write_all(&s.drainage_cm.to_le_bytes())?;
        f.write_all(&s.discharge.to_le_bytes())?;
        for v in [
            s.slope_permille,
            s.moisture,
            s.minerals,
            s.suitability,
            s.flood_risk,
        ] {
            f.write_all(&v.to_le_bytes())?;
        }
        let water = match s.water {
            Water::Land => 0,
            Water::Ocean => 1,
            Water::Lake => 2,
            Water::River => 3,
        };
        let direction = match s.downstream.map(|(x, z)| (x - s.x, z - s.y)) {
            Some((-1, 0)) => 1,
            Some((1, 0)) => 2,
            Some((0, -1)) => 3,
            Some((0, 1)) => 4,
            _ => 0,
        };
        f.write_all(&[water, direction])?;
    }
    f.flush()?;
    // Exact C1-shaped tile at the internal macro seam for A02/A07.
    let chunk = ((ox + 256) * STEP_CM / CHUNK_CM, oz * STEP_CM / CHUNK_CM);
    let tile = basin
        .tile(basin.world().id, chunk, 0, 0)
        .map_err(|e| io::Error::other(format!("{e:?}")))?;
    let mut f = BufWriter::new(File::create(dir.join("tile.csv"))?);
    writeln!(f, "x_cm,y_cm,z_cm")?;
    for (i, y) in tile.heights.iter().enumerate() {
        writeln!(
            f,
            "{},{},{}",
            tile.origin.0 + (i % 11) as i64 * 1000,
            y,
            tile.origin.2 + (i / 11) as i64 * 1000
        )?;
    }
    f.flush()?;
    let mut f = BufWriter::new(File::create(dir.join("triangles.csv"))?);
    let indices = TerrainTile::indices();
    for triangle in 0..indices.len() / 3 {
        let i = triangle * 3;
        writeln!(f, "{},{},{}", indices[i], indices[i + 1], indices[i + 2])?;
    }
    f.flush()?;
    fs::write(dir.join("index.html"), include_str!("../web/index.html"))?;
    fs::write(
        dir.join("basin-metrics.txt"),
        format!(
            "fixture_seed={seed_tag}\norigin_lattice={ox},{oz}\nsamples={}\ngeneration_us={}\nquality=0\n",
            basin.samples().len(),
            generation_us
        ),
    )
}
