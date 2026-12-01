use std::{fmt::Write as _, fs, path::Path};
use strata_a05_panel::{fixtures, generate, terrace_fixture, validate, BuildingPlan, DEPTH, FLOOR};
fn floor_svg(p: &BuildingPlan, f: i32) -> String {
    let width = i32::from(p.site.sections) * p.site.width;
    let z = f * FLOOR + 100;
    let mut svg = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="750" viewBox="-180 -440 {} 1770"><rect x="-180" y="-440" width="{}" height="1770" fill="#222222"/><text x="0" y="-350" fill="white" font-size="55">Parcel {} / floor {}</text>"##,
        width + 360,
        width + 360,
        p.site.parcel,
        f
    );
    for r in p.rooms.iter().filter(|r| r.bounds.min[2] == f * FLOOR) {
        let [x, y, _] = r.bounds.min;
        let [a, b, _] = r.bounds.max;
        let color = match r.kind {
            "corridor" | "stair_landing" => "#828b88",
            "balcony" => "#59666a",
            "roof" | "roof_access" => "#828282",
            _ => "#b9b9b9",
        };
        write!(svg,r##"<rect x="{x}" y="{y}" width="{}" height="{}" fill="{color}"/><text x="{}" y="{}" font-size="26" fill="#222222">{}</text>"##,a-x,b-y,x+10,y+42,r.kind).unwrap();
    }
    for s in p
        .solids
        .iter()
        .filter(|s| s.bounds.min[2] <= z && z < s.bounds.max[2])
    {
        let [x, y, _] = s.bounds.min;
        let [a, b, _] = s.bounds.max;
        write!(
            svg,
            r##"<rect x="{x}" y="{y}" width="{}" height="{}" fill="#333333"/>"##,
            a - x,
            b - y
        )
        .unwrap();
    }
    for o in p
        .openings
        .iter()
        .filter(|o| o.bounds.min[2] <= z && z < o.bounds.max[2])
    {
        let [x, y, _] = o.bounds.min;
        let [a, b, _] = o.bounds.max;
        let color = if o.kind == "door" {
            "#e6b66e"
        } else {
            "#83c6d5"
        };
        write!(
            svg,
            r##"<rect x="{x}" y="{y}" width="{}" height="{}" fill="{color}"/>"##,
            a - x,
            b - y
        )
        .unwrap();
    }
    // Draw the whole physical stair projection, including treads outside the slice.
    for s in p
        .solids
        .iter()
        .filter(|s| s.id.contains(&format!("/floor/{f}/")) && s.id.contains("-step-"))
    {
        let [x, y, _] = s.bounds.min;
        let [a, b, _] = s.bounds.max;
        write!(svg,r##"<rect x="{x}" y="{y}" width="{}" height="{}" fill="none" stroke="#eeeeee" stroke-width="2"/>"##,a-x,b-y).unwrap();
    }
    svg.push_str("</svg>");
    svg
}
fn export(p: &BuildingPlan, out: &Path) -> Result<(), Box<dyn std::error::Error>> {
    validate(p)?;
    let dir = out.join(format!("parcel-{}", p.site.parcel));
    fs::create_dir_all(&dir)?;
    let mesh = p.mesh();
    let mut obj = String::from("# A05 fixture, meters, Y up. Component IDs preserved.\n");
    for [x, y, z] in mesh.vertices {
        writeln!(
            obj,
            "v {:.2} {:.2} {:.2}",
            x as f64 / 100.0,
            z as f64 / 100.0,
            -(y as f64) / 100.0
        )?;
    }
    for (i, (id, _material)) in mesh.components.iter().enumerate() {
        writeln!(obj, "g {}", id.replace('/', "_"))?;
        for j in (i * 36..(i + 1) * 36).step_by(3) {
            let a = mesh.indices[j] + 1;
            let b = mesh.indices[j + 1] + 1;
            let c = mesh.indices[j + 2] + 1;
            writeln!(obj, "f {a} {b} {c}")?;
        }
    }
    fs::write(dir.join("building.obj"), obj)?;
    let mut csv = String::from("id,min_x_cm,min_y_cm,min_z_cm,max_x_cm,max_y_cm,max_z_cm\n");
    for c in p.colliders() {
        let [x, y, z] = c.bounds.min;
        let [a, b, d] = c.bounds.max;
        writeln!(csv, "{},{x},{y},{z},{a},{b},{d}", c.id)?;
    }
    fs::write(dir.join("colliders.csv"), csv)?;
    let mut portals = String::from("from,to,opening\n");
    for e in &p.portals {
        writeln!(
            portals,
            "{},{},{}",
            e.from,
            e.to,
            e.opening.as_deref().unwrap_or("")
        )?;
    }
    fs::write(dir.join("portals.csv"), portals)?;
    for f in -1..=9 {
        fs::write(dir.join(format!("floor-{f}.svg")), floor_svg(p, f))?;
    }
    let path = p
        .route(
            &format!("{}/outside", p.site.parcel),
            &format!("{}/section/0/floor/8/landing", p.site.parcel),
        )
        .ok_or("route missing")?;
    let points = p.route_points(&path).ok_or("route points missing")?;
    let mut route = String::from("x_cm,y_cm,z_cm\n");
    let mut svg = String::from(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="750" viewBox="-450 -2300 1750 2450"><rect x="-450" y="-2300" width="1750" height="2450" fill="#222222"/>"##,
    );
    for f in 0..=8 {
        write!(
            svg,
            r##"<path d="M 0 {} H 1200" stroke="#666666" stroke-width="4"/><text x="-400" y="{}" font-size="40" fill="white">F{}</text>"##,
            -f * FLOOR,
            -f * FLOOR,
            f + 1
        )?;
    }
    svg.push_str(r##"<polyline fill="none" stroke="#e6b66e" stroke-width="8" points=""##);
    for [x, y, z] in points {
        writeln!(route, "{x},{y},{z}")?;
        write!(svg, "{y},{} ", -z)?;
    }
    svg.push_str(r##""/></svg>"##);
    fs::write(dir.join("route.csv"), route)?;
    fs::write(dir.join("route-elevation.svg"), svg)?;
    println!(
        "parcel {}: {} rooms, {} solids, {} openings, {} portals",
        p.site.parcel,
        p.rooms.len(),
        p.solids.len(),
        p.openings.len(),
        p.portals.len()
    );
    Ok(())
}
fn main() -> Result<(), Box<dyn std::error::Error>> {
    let arg = std::env::args().nth(1).unwrap_or_else(|| "out".into());
    let out = Path::new(&arg);
    fs::create_dir_all(out)?;
    for fixture in fixtures() {
        export(&generate(fixture)?, out)?;
    }
    let mut svg = format!(
        r##"<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="750" viewBox="-100 -50 1400 650"><rect x="-100" y="-50" width="1400" height="650" fill="#222222"/><text x="0" y="0" font-size="32" fill="white">Terrain fixture / depth {} cm</text>"##,
        DEPTH
    );
    for s in terrace_fixture() {
        let [x, _, z] = s.bounds.min;
        let [a, _, b] = s.bounds.max;
        write!(
            svg,
            r##"<rect x="{x}" y="{}" width="{}" height="{}" fill="#999999" stroke="#222222" stroke-width="4"/>"##,
            -b,
            a - x,
            b - z
        )?;
    }
    svg.push_str("</svg>");
    fs::write(out.join("terrain-terrace.svg"), svg)?;
    fs::write(out.join("index.html"), include_str!("../preview.html"))?;
    Ok(())
}
