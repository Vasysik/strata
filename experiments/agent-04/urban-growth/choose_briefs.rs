//! Execute the exact A05 chooser against historical capacity requests.
//! All policy coefficients are development-only, not historical measurements.
use std::{fmt::Write as _, fs};
use strata_architecture::design::{choose, Brief, Purpose, Technology};
use strata_math::{Aabb, Vec3};

fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().collect();
    if a.len() != 3 {
        return Err("usage: choose-briefs REQUESTS.tsv DESIGNS.tsv".into());
    }
    let mut out = String::new();
    for row in fs::read_to_string(&a[1])
        .map_err(|e| e.to_string())?
        .lines()
    {
        let c: Vec<_> = row.split('\t').collect();
        if c.len() != 17 {
            return Err("invalid request field count".into());
        }
        let number = |i: usize| c[i].parse::<i64>().map_err(|e| e.to_string());
        let hash = |s: &str| -> Result<[u8; 32], String> {
            if s.len() != 64 || !s.is_ascii() {
                return Err("invalid lineage".into());
            }
            let mut id = [0; 32];
            for (i, b) in id.iter_mut().enumerate() {
                *b = u8::from_str_radix(&s[i * 2..i * 2 + 2], 16).map_err(|e| e.to_string())?;
            }
            Ok(id)
        };
        let epoch = number(2)?;
        let use_kind = c[3];
        let residents = u32::try_from(number(4)?).map_err(|_| "residents")?;
        let jobs = u32::try_from(number(5)?).map_err(|_| "jobs")?;
        let (purpose, capacity, area) = match use_kind {
            "cottage" | "worker-housing" | "panel-nine" => {
                (Purpose::Housing, residents.div_ceil(6), 500_000)
            }
            "workshop" => (Purpose::Workshop, jobs, 60_000),
            "school" => (Purpose::School, jobs + 48, 25_000),
            "clinic" => (Purpose::Clinic, jobs * 2, 60_000),
            "heating" => (Purpose::Workshop, jobs, 120_000),
            "substation" => (Purpose::Warehouse, jobs, 100_000),
            _ => return Err("unknown historical use".into()),
        };
        let (technology, floors, height, span) = match epoch {
            1 => (Technology::LowRise, 1, 565, 2200),
            2 => (Technology::Panel, 5, 1460, 2200),
            3 | 4 => (Technology::Panel, 9, 2540, 2400),
            5 => (Technology::AdvancedFrame, 16, 4430, 3000),
            _ => return Err("invalid construction epoch".into()),
        };
        // Provisional gross floor-area allocation, fixed before calling choose:
        // housing 100m² per dwelling; other uses 180% of minimum usable area.
        let budget = if purpose == Purpose::Housing {
            u64::from(capacity) * 1_000_000
        } else {
            u64::from(capacity) * area * 18 / 10
                + if matches!(use_kind, "heating" | "substation") {
                    800_000
                } else {
                    0
                }
        };
        let width = if matches!(purpose, Purpose::Workshop | Purpose::Warehouse) {
            300
        } else {
            200
        };
        let brief = Brief {
            purpose,
            technology,
            capacity,
            min_unit_area_cm2: area,
            gross_area_budget_cm2: budget,
            max_storeys: floors,
            max_height_cm: height,
            max_span_cm: span,
            max_sections: 1,
            access_width_cm: width,
            lineage: hash(c[1])?,
        };
        let site = Aabb {
            min: Vec3 {
                x: number(6)?,
                y: number(13)?,
                z: number(7)?,
            },
            max: Vec3 {
                x: number(8)?,
                y: number(14)? + i64::from(height) + 100,
                z: number(9)?,
            },
        };
        let entrance = Vec3 {
            x: number(10)?,
            y: number(14)?,
            z: number(12)?,
        };
        let d = choose(site, entrance, &brief);
        write!(
            out,
            "{}\t{:?}\t{:?}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}\t{}",
            c[0], purpose, technology, capacity, area, budget, floors, height, span, 1, width, c[1]
        )
        .unwrap();
        match d {
            Ok(d) => writeln!(
                out,
                "\tOK\t{:?}\t{}\t{}\t{}\t{}\t{}\t{}",
                d.kind, d.floors, d.sections, d.width_cm, d.depth_cm, d.capacity, d.gross_area_cm2
            )
            .unwrap(),
            Err(e) => writeln!(out, "\tREJECT\t{}", e.replace('\t', " ")).unwrap(),
        };
    }
    fs::write(&a[2], out).map_err(|e| e.to_string())
}
