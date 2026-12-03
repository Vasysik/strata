//! Pack canonical terrain for the game client. No generation or alternate codec.
use std::collections::BTreeMap;
use std::fs;
use std::io::{BufWriter, Write};
use std::path::Path;
use strata_core::{domain_hash, hex, Manifest};
use strata_world::records::{TerrainQuery, TerrainTile};

#[path = "city_support/engineering.rs"]
mod engineering;

const TILE: usize = 1057;
type Key = (u8, i64, i64);
type Entry = (TerrainTile, Vec<u8>, [u8; 32]);

fn fail<T>(value: T) -> Box<dyn std::error::Error>
where
    T: std::fmt::Debug,
{
    format!("{value:?}").into()
}

fn check(ok: bool, message: &str) -> Result<(), Box<dyn std::error::Error>> {
    if !ok {
        return Err(message.into());
    }
    Ok(())
}

// Render-only LOD: 2x2 groups. Boundary groups keep all outer edge vertices;
// interior groups use two triangles. No skirts, no collision substitution.
fn lod_indices() -> Vec<usize> {
    let mut out = Vec::new();
    for z in (0..10).step_by(2) {
        for x in (0..10).step_by(2) {
            let at = |dx: usize, dz: usize| (z + dz) * 11 + x + dx;
            if x != 0 && x != 8 && z != 0 && z != 8 {
                out.extend([at(0, 0), at(0, 2), at(2, 0), at(2, 0), at(0, 2), at(2, 2)]);
                continue;
            }
            let mut ring = vec![at(0, 0)];
            if x == 0 {
                ring.push(at(0, 1));
            }
            ring.push(at(0, 2));
            if z == 8 {
                ring.push(at(1, 2));
            }
            ring.push(at(2, 2));
            if x == 8 {
                ring.push(at(2, 1));
            }
            ring.push(at(2, 0));
            if z == 0 {
                ring.push(at(1, 0));
            }
            for i in 0..ring.len() {
                out.extend([at(1, 1), ring[i], ring[(i + 1) % ring.len()]]);
            }
        }
    }
    out
}

// Conservative bound between any two piecewise linear surfaces inside a 2x2
// group: both convex combinations of vertices between the group's min/max.
fn lod_bound(t: &TerrainTile) -> i64 {
    let mut max = 0;
    for z in (0..10).step_by(2) {
        for x in (0..10).step_by(2) {
            let mut lo = i64::MAX;
            let mut hi = i64::MIN;
            for dz in 0..=2 {
                for dx in 0..=2 {
                    let h = t.heights[(z + dz) * 11 + x + dx];
                    lo = lo.min(h);
                    hi = hi.max(h);
                }
            }
            max = max.max(hi - lo);
        }
    }
    max
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    check(
        args.len() == 2,
        "usage: city_stream VERIFIED_PRODUCER OUTPUT",
    )?;
    let root = Path::new(&args[0]);
    let out = Path::new(&args[1]);
    let m = Manifest::decode(&fs::read(root.join("genesis/manifest.bin"))?).map_err(fail)?;
    m.verify_generator(&fs::read(root.join("genesis/generator.txt"))?)
        .map_err(fail)?;
    m.verify_parameters(&fs::read(root.join("genesis/params.txt"))?)
        .map_err(fail)?;
    let epoch = m.genesis().final_epoch;
    fs::create_dir(out)?;
    fs::create_dir(out.join("pages"))?;
    let mut tiles: BTreeMap<Key, Entry> = BTreeMap::new();
    for layer in 0..=1 {
        for name in ["west", "east"] {
            let path = root.join(format!("terrain/{name}-{layer}"));
            let bytes = fs::read(path.with_extension("bin"))?;
            let csv = fs::read_to_string(path.with_extension("csv"))?;
            check(
                bytes.len() == 1600 * TILE && csv.lines().count() == 1601,
                "tile count",
            )?;
            check(csv.lines().next() == Some("cx,cz,hash"), "index header")?;
            for (record, row) in bytes.chunks_exact(TILE).zip(csv.lines().skip(1)) {
                let t = TerrainTile::decode(record, &m).map_err(fail)?;
                let hash = t.hash(&m).map_err(fail)?;
                let (x, z) = (t.chunk.cx, t.chunk.cz);
                check(t.epoch == epoch && t.layer == layer, "tile epoch/layer")?;
                check(row == format!("{x},{z},{}", hex(&hash)), "tile index/hash")?;
                check(
                    t.encode(&m).map_err(fail)? == record,
                    "tile canonical roundtrip",
                )?;
                check((-40..40).contains(&x) && (0..40).contains(&z), "coverage")?;
                check(
                    tiles
                        .insert((layer, x, z), (t, record.to_vec(), hash))
                        .is_none(),
                    "duplicate",
                )?;
            }
        }
    }
    check(tiles.len() == 6400, "coverage count")?;
    let mut seams = 0;
    for (&(layer, x, z), (t, _, _)) in &tiles {
        for i in 0..11 {
            if let Some((right, _, _)) = tiles.get(&(layer, x + 1, z)) {
                check(t.heights[i * 11 + 10] == right.heights[i * 11], "east seam")?;
                seams += 1;
            }
            if let Some((south, _, _)) = tiles.get(&(layer, x, z + 1)) {
                check(t.heights[110 + i] == south.heights[i], "south seam")?;
                seams += 1;
            }
        }
    }
    let mut pages = BufWriter::new(fs::File::create(out.join("pages.csv"))?);
    let mut index = BufWriter::new(fs::File::create(out.join("tiles.csv"))?);
    writeln!(pages, "layer,px,pz,bytes,hash")?;
    writeln!(index, "layer,cx,cz,hash,lod_bound_cm")?;
    let mut page_count = 0;
    for layer in 0..=1 {
        for pz in 0..8 {
            for px in -8..8 {
                let mut bytes = Vec::with_capacity(25 * TILE);
                for z in pz * 5..pz * 5 + 5 {
                    for x in px * 5..px * 5 + 5 {
                        let (t, record, hash) = &tiles[&(layer, x, z)];
                        bytes.extend_from_slice(record);
                        writeln!(index, "{layer},{x},{z},{},{}", hex(hash), lod_bound(t))?;
                    }
                }
                let digest = domain_hash(b"STRATA/a03-page/C1", &bytes);
                fs::write(out.join(format!("pages/{layer}_{px}_{pz}.bin")), &bytes)?;
                writeln!(pages, "{layer},{px},{pz},{},{}", bytes.len(), hex(&digest))?;
                page_count += 1;
            }
        }
    }
    pages.flush()?;
    index.flush()?;
    let natural = root.join("history/diagnostics/nature");
    let bytes = fs::read(natural.join("queries.bin"))?;
    let csv = fs::read_to_string(natural.join("queries.csv"))?;
    let mut next = 0;
    let mut count = 0;
    let mut cells = BTreeMap::new();
    let mut queries = BufWriter::new(fs::File::create(out.join("queries.csv"))?);
    writeln!(queries,"x,z,natural_cm,water_cm,biome,soil,resource,moisture,flood_risk,suitability,slope_permille,quality,hash")?;
    for row in csv.lines().skip(1) {
        let f: Vec<_> = row.split(',').collect();
        check(f.len() == 5, "query index")?;
        let (x, z, offset, n): (i64, i64, usize, usize) =
            (f[0].parse()?, f[1].parse()?, f[2].parse()?, f[3].parse()?);
        check(offset == next && n <= 256, "query offset/size")?;
        let b = bytes
            .get(offset..offset.checked_add(n).ok_or("offset overflow")?)
            .ok_or("query truncated")?;
        let q = TerrainQuery::decode(b, &m).map_err(fail)?;
        check(
            q.request.x == x * 25000
                && q.request.z == z * 25000
                && q.request.epoch == 0
                && q.request.layer == 0
                && hex(&q.hash(&m).map_err(fail)?) == f[4],
            "query identity",
        )?;
        let s = q.sample;
        check(cells.insert((x, z), s.clone()).is_none(), "query duplicate")?;
        writeln!(
            queries,
            "{x},{z},{},{},{},{},{},{},{},{},{},{},{}",
            s.natural_y,
            s.water_y.map(|v| v.to_string()).unwrap_or_default(),
            s.biome,
            s.soil,
            s.resource,
            s.moisture,
            s.flood_risk,
            s.suitability,
            s.slope_permille,
            s.quality,
            f[4]
        )?;
        next += n;
        count += 1;
    }
    check(count == 512 && next == bytes.len(), "query count")?;
    queries.flush()?;
    fs::write(out.join("queries.bin"), bytes)?;
    fs::copy(root.join("genesis/manifest.bin"), out.join("manifest.bin"))?;
    let mut lod = BufWriter::new(fs::File::create(out.join("lod-indices.csv"))?);
    for tri in lod_indices().chunks_exact(3) {
        writeln!(lod, "{},{},{}", tri[0], tri[1], tri[2])?;
    }
    lod.flush()?;
    println!("world={} tiles={} pages={page_count} seam_comparisons={seams} queries={count} lod_triangles={}",hex(&m.world_id().bytes()),tiles.len(),lod_indices().len()/3);
    // Verify actual 004 engineering using the same decoded tiles that are paged.
    let route = fs::read_to_string(root.join("terrain/approach-evidence.csv"))?;
    let mut samples = Vec::new();
    for row in route.lines().skip(1) {
        let f: Vec<_> = row.split(',').collect();
        check(f.len() == 5, "approach row")?;
        let x: i64 = f[0].parse()?;
        let z: i64 = f[1].parse()?;
        let y: i64 = f[2].parse()?;
        let t = &tiles[&(1, x.div_euclid(10000), z.div_euclid(10000))].0;
        let h = engineering::surface(t, x, z).ok_or("outside tile")?;
        check(h == f[3].parse::<i64>()?, "actual triangle mismatch")?;
        samples.push((x, z, y, h));
    }
    let result = engineering::access(&samples, 120, 5).map_err(fail)?;
    check(samples.len() == 239, "approach count")?;
    println!(
        "approach={} error_cm={} max_slope_permille={}",
        samples.len(),
        result.0,
        result.1
    );
    // Read-only assessment of all existing A04 lots and the existing approach.
    // 250m water/flood labels are coarse provisional observations; the output
    // explicitly does not replace the original 004 GradeOverlay.
    let vertex = |x: i64, z: i64| -> Result<engineering::SiteVertex, Box<dyn std::error::Error>> {
        let cx = x.div_euclid(10000);
        let cz = z.div_euclid(10000);
        let t = &tiles.get(&(0, cx, cz)).ok_or("natural tile unavailable")?.0;
        let h = engineering::surface(t, x, z).ok_or("vertex unavailable")?;
        let q = cells
            .get(&(x.div_euclid(25000), z.div_euclid(25000)))
            .ok_or("query unavailable")?;
        Ok(engineering::SiteVertex {
            x,
            z,
            natural_cm: h,
            water: q.water_y.is_some() || q.biome != 1,
            flood_risk: q.flood_risk,
        })
    };
    let mut report = BufWriter::new(fs::File::create(out.join("engineering-assessment.txt"))?);
    writeln!(report,"PROVISIONAL READ-ONLY 004 ASSESSMENT; NOT GRADE OVERLAY; coarse water/flood at 250m, quality=0; pad budget is diagnostic unlimited, road budget=0cm")?;
    for row in fs::read_to_string(root.join("lot-intents.csv"))?
        .lines()
        .skip(1)
    {
        let f: Vec<_> = row.split(',').collect();
        check(f.len() == 5, "lot intent")?;
        let rect = [
            f[1].parse::<i64>()?,
            f[2].parse::<i64>()?,
            f[3].parse::<i64>()?,
            f[4].parse::<i64>()?,
        ];
        check(
            rect[2] > rect[0]
                && rect[3] > rect[1]
                && (rect[2] - rect[0]) <= 100000
                && (rect[3] - rect[1]) <= 100000,
            "lot rectangle",
        )?;
        let mut vs = Vec::new();
        for z in (rect[1]..=rect[3]).step_by(1000) {
            for x in (rect[0]..=rect[2]).step_by(1000) {
                vs.push(vertex(x, z)?);
            }
        }
        let assessment = engineering::assess_pad(&vs, rect, u32::MAX, 800);
        writeln!(
            report,
            "parcel={} sampled_vertices={} result={assessment:?}",
            f[0],
            vs.len()
        )?;
    }
    let mut road = Vec::new();
    for &(x, z, _, _) in &samples {
        if x.rem_euclid(1000) == 0 && z.rem_euclid(1000) == 0 {
            road.push(vertex(x, z)?);
        }
    }
    let fixed = BTreeMap::new();
    let result = engineering::plan_street(&road, &fixed, 0, 120, 800);
    match result {
        Ok(targets) => {
            let mut merged = BTreeMap::new();
            engineering::merge_targets(&mut merged, &targets).map_err(fail)?;
            writeln!(
                report,
                "approach_centerline_vertices={} zero_cut_fill_feasible=true shared_targets={}",
                road.len(),
                merged.len()
            )?;
        }
        Err(reason) => writeln!(
            report,
            "approach_centerline_vertices={} zero_cut_fill_feasible=false reason={reason:?}",
            road.len()
        )?,
    }
    report.flush()?;
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeMap;

    #[test]
    fn lod_manifold_boundary_and_area() {
        let indices = lod_indices();
        assert!(indices.len() < TerrainTile::indices().len());
        let mut edges = BTreeMap::new();
        let mut area = 0i64;
        for t in indices.chunks_exact(3) {
            assert!(t.iter().all(|i| *i < 121));
            let (a, b, c) = (t[0], t[1], t[2]);
            let p = |i: usize| ((i % 11) as i64, (i / 11) as i64);
            let (a0, b0, c0) = (p(a), p(b), p(c));
            let cross = (b0.0 - a0.0) * (c0.1 - a0.1) - (b0.1 - a0.1) * (c0.0 - a0.0);
            assert!(cross < 0);
            area -= cross;
            for (u, v) in [(a, b), (b, c), (c, a)] {
                *edges.entry((u.min(v), u.max(v))).or_insert(0) += 1;
            }
        }
        assert_eq!(area, 200);
        let boundary: Vec<_> = edges
            .iter()
            .filter(|(_, n)| **n == 1)
            .map(|(e, _)| *e)
            .collect();
        assert_eq!(boundary.len(), 40);
        for i in 0..10 {
            for e in [
                (i, i + 1),
                (110 + i, 111 + i),
                (i * 11, (i + 1) * 11),
                (i * 11 + 10, (i + 1) * 11 + 10),
            ] {
                assert!(boundary.contains(&e));
            }
        }
        assert!(edges.values().all(|n| *n == 1 || *n == 2));
    }
}
