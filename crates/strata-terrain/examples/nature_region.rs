use std::{env, fs};
use strata_terrain::successor::Nature;
fn main() -> Result<(), String> {
    let a: Vec<_> = env::args().skip(1).collect();
    if a.len() != 5 || a[0].len() != 64 {
        return Err("usage: SEED_HEX RX RZ LEVEL OUTPUT".into());
    }
    let mut seed = [0; 32];
    for (i, b) in seed.iter_mut().enumerate() {
        *b = u8::from_str_radix(a[0].get(i * 2..i * 2 + 2).ok_or("seed")?, 16)
            .map_err(|e| e.to_string())?;
    }
    let n = Nature::new(seed);
    let tile = n
        .map(
            a[1].parse().map_err(|_| "rx")?,
            a[2].parse().map_err(|_| "rz")?,
            a[3].parse().map_err(|_| "level")?,
        )
        .map_err(|e| format!("{e:?}"))?;
    fs::write(&a[4], tile.bytes()).map_err(|e| e.to_string())?;
    if tile.level == 0 {
        let geometry = n.water_geometry(&tile).map_err(|e| format!("{e:?}"))?;
        fs::write(format!("{}.water.json", a[4]), geometry.json()).map_err(|e| e.to_string())?;
        println!(
            "water_triangles={} channel_edges={}",
            geometry.triangles.len(),
            geometry.channels.len()
        );
    }
    let count = |kind| tile.cells.iter().filter(|c| c.kind == kind).count();
    println!("height_cm={}..{} streams={} rivers={} lake_vertices={} sea_vertices={} lake_receipts={} truncated={} unresolved={} bytes={}",tile.cells.iter().map(|c|c.height_cm).min().unwrap(),tile.cells.iter().map(|c|c.height_cm).max().unwrap(),count(2),count(3),count(4),count(1),tile.lakes.len(),tile.cells.iter().filter(|c|c.flags&1!=0).count(),tile.cells.iter().filter(|c|c.flags&2!=0).count(),tile.bytes().len());
    Ok(())
}
