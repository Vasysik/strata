//! Deterministic design selection from a causal historical brief.
//! Proposed feasibility rules, not a second history/economy simulation.
use strata_core::Hash;
use strata_math::{Aabb, Vec3};

use crate::district::Kind;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Purpose {
    Housing,
    Civic,
    School,
    Clinic,
    Retail,
    Workshop,
    Warehouse,
    Heating,
    Substation,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Technology {
    LowRise,
    Panel,
    Frame,
    AdvancedFrame,
}
#[derive(Clone, Debug)]
pub struct Brief {
    pub purpose: Purpose,
    pub technology: Technology,
    /// Households for housing; occupants/workplaces for other uses.
    pub capacity: u32,
    /// Minimum usable area per capacity unit in square centimetres.
    pub min_unit_area_cm2: u64,
    /// A04's feasible gross floor-area budget, not invented monetary units.
    pub gross_area_budget_cm2: u64,
    pub max_storeys: u16,
    pub max_height_cm: u32,
    pub max_span_cm: u32,
    pub max_sections: u8,
    pub access_width_cm: u32,
    /// A04 design lineage: previous design/series or construction event.
    pub lineage: Hash,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Design {
    pub kind: Kind,
    pub floors: u16,
    pub sections: u8,
    pub width_cm: i32,
    pub depth_cm: i32,
    pub capacity: u32,
    pub gross_area_cm2: u64,
}

pub fn choose(site: Aabb, entrance: Vec3, b: &Brief) -> Result<Design, String> {
    site.validate().map_err(crate::err)?;
    // Bound all input dimensions before subtraction; no unchecked i64 span.
    if [site.min.x, site.min.z, site.max.x, site.max.z]
        .into_iter()
        .any(|v| v.unsigned_abs() > strata_core::LIMIT as u64)
        || b.capacity == 0
        || b.capacity > 10000
        || b.min_unit_area_cm2 == 0
        || b.gross_area_budget_cm2 == 0
        || !(1..=16).contains(&b.max_storeys)
        || !(1..=4).contains(&b.max_sections)
        || b.access_width_cm < 100
        || b.lineage == [0; 32]
    {
        return Err("invalid causal design brief".into());
    }
    let a = site.min;
    let c = site.max;
    let x = (a.x + c.x).div_euclid(2);
    let z = (a.z + c.z).div_euclid(2);
    let (frontage, depth) = match (entrance.x, entrance.z) {
        (u, v) if u == x && (v == a.z || v == c.z) => (c.x - a.x, c.z - a.z),
        (u, v) if v == z && (u == a.x || u == c.x) => (c.z - a.z, c.x - a.x),
        _ => return Err("non-centered road-facing entrance".into()),
    };
    let mut best: Option<Design> = None;
    let mut offer = |d: Design, height: u32, entry: u32| {
        if d.capacity < b.capacity
            || d.gross_area_cm2 > b.gross_area_budget_cm2
            || d.floors > b.max_storeys
            || height > b.max_height_cm
            || entry > b.access_width_cm
            || i64::from(d.width_cm) * i64::from(d.sections) + 200 > frontage
            || i64::from(d.depth_cm) + 410 > depth
        {
            return;
        }
        let score = |d: Design| {
            (
                d.capacity - b.capacity,
                d.gross_area_cm2,
                d.floors,
                d.sections,
                d.width_cm,
                d.depth_cm,
            )
        };
        if best.is_none_or(|old| score(d) < score(old)) {
            best = Some(d);
        }
    };
    if b.purpose == Purpose::Housing {
        let low = b.technology == Technology::LowRise;
        let max_floors = match b.technology {
            Technology::LowRise => 1,
            Technology::Panel => 9,
            Technology::Frame | Technology::AdvancedFrame => 16,
        };
        let min_floors = if low { 1 } else { 3 };
        for floors in min_floors..=max_floors {
            let kind = match floors {
                1 => Kind::Worker,
                3..=5 => Kind::PanelFive,
                6..=9 => Kind::PanelNine,
                _ => Kind::PanelSixteen,
            };
            for sections in 1..=b.max_sections {
                for width in (1200..=1800).step_by(100) {
                    let unit_width = if low {
                        width / 2 - 10
                    } else {
                        (width - 300) / 2 - 10
                    };
                    // Conservatively exclude partition bands/shafts from usable area.
                    let usable = (unit_width as u64) * 1100;
                    if usable < b.min_unit_area_cm2 || width as u32 > b.max_span_cm {
                        continue;
                    }
                    let area = width as u64 * 1200 * u64::from(sections) * u64::from(floors);
                    offer(
                        Design {
                            kind,
                            floors,
                            sections,
                            width_cm: width,
                            depth_cm: 1200,
                            capacity: 2 * u32::from(sections) * u32::from(floors),
                            gross_area_cm2: area,
                        },
                        u32::from(floors) * 270 + 110,
                        120,
                    );
                }
            }
        }
    } else if matches!(b.purpose, Purpose::Heating | Purpose::Substation) {
        // Compact plant/substation: directly accessible plant and service
        // rooms, no unnecessary public lobby or factory loading bay.
        let height = if b.purpose == Purpose::Heating {
            565
        } else {
            355
        };
        let entry = if b.purpose == Purpose::Heating {
            300
        } else {
            200
        };
        for width in (800..=2200).step_by(100) {
            if width as u32 > b.max_span_cm {
                continue;
            }
            for depth in (800..=2000).step_by(100) {
                let usable = ((width - 30) as u64) * ((depth - 20) as u64);
                let capacity = (usable / b.min_unit_area_cm2).min(10000) as u32;
                offer(
                    Design {
                        kind: Kind::Industrial,
                        floors: 1,
                        sections: 1,
                        width_cm: width,
                        depth_cm: depth,
                        capacity,
                        gross_area_cm2: width as u64 * depth as u64,
                    },
                    height,
                    entry,
                );
            }
        }
    } else {
        let industrial = matches!(b.purpose, Purpose::Workshop | Purpose::Warehouse);
        let kind = if industrial {
            Kind::Industrial
        } else {
            Kind::Civic
        };
        let height = if industrial { 565 } else { 355 };
        let entry = if industrial { 300 } else { 200 };
        for width in (1200..=3000).step_by(200) {
            if width as u32 > b.max_span_cm {
                continue;
            }
            for depth in (1200..=4000).step_by(200) {
                let usable = ((width - 40) as u64) * ((depth - 470) as u64);
                let capacity = (usable / b.min_unit_area_cm2).min(10000) as u32;
                offer(
                    Design {
                        kind,
                        floors: 1,
                        sections: 1,
                        width_cm: width,
                        depth_cm: depth,
                        capacity,
                        gross_area_cm2: width as u64 * depth as u64,
                    },
                    height,
                    entry,
                );
            }
        }
    }
    best.ok_or_else(|| "historical brief infeasible on supplied site/budget/technology".into())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn constraints_drive_mass_not_epoch_lookup() {
        let site = crate::aabb([0, 0, 0], [5000, 1000, 4000]);
        let entrance = crate::vec3([2500, 100, 0]);
        let mut b = Brief {
            purpose: Purpose::Housing,
            technology: Technology::AdvancedFrame,
            capacity: 10,
            min_unit_area_cm2: 500_000,
            gross_area_budget_cm2: 100_000_000,
            max_storeys: 16,
            max_height_cm: 5000,
            max_span_cm: 1800,
            max_sections: 1,
            access_width_cm: 150,
            lineage: [3; 32],
        };
        let a = choose(site, entrance, &b).unwrap();
        assert_eq!(a.floors, 5);
        b.capacity = 14;
        assert_eq!(choose(site, entrance, &b).unwrap().floors, 7);
        b.min_unit_area_cm2 = 700_000;
        assert!(choose(site, entrance, &b).unwrap().width_cm > a.width_cm);
        b.gross_area_budget_cm2 = 100;
        assert!(choose(site, entrance, &b).is_err());
    }
}
