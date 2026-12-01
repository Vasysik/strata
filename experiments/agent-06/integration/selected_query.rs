//! Export the real selected-parcel moisture using A03's existing producer.
use strata_a03_c1::{basin, produce_query};
use strata_core::Manifest;
use strata_world::records::{ParcelPlan, TerrainRequest};

fn main() -> Result<(), String> {
    let a: Vec<_> = std::env::args().skip(1).collect();
    if a.len() != 5 {
        return Err("usage: selected-query MANIFEST GENERATOR PARAMS PARCEL OUTPUT".into());
    }
    let read = |i: usize| std::fs::read(&a[i]).map_err(|e| e.to_string());
    let m = Manifest::decode(&read(0)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(1)?).map_err(|e| format!("{e:?}"))?;
    m.verify_parameters(&read(2)?).map_err(|e| format!("{e:?}"))?;
    let p = ParcelPlan::decode(&read(3)?, &m).map_err(|e| format!("{e:?}"))?;
    if p.typology != 1 || !p.abandoned {
        return Err("not a final S1 panel-nine parcel".into());
    }
    let request = TerrainRequest {
        x: (p.footprint.min.x + p.footprint.max.x).div_euclid(2),
        z: (p.footprint.min.z + p.footprint.max.z).div_euclid(2),
        epoch: m.genesis().final_epoch,
        layer: 0,
    };
    let terrain = basin(&m).map_err(|e| format!("{e:?}"))?;
    let query = produce_query(&m, &terrain, request, None).map_err(|e| format!("{e:?}"))?;
    if query.sample.natural_y.checked_add(i64::from(p.grade_delta_cm)) != Some(p.entrance.y) {
        return Err("A03 query / selected parcel grade mismatch".into());
    }
    let bytes = query.encode(&m).map_err(|e| format!("{e:?}"))?;
    std::fs::write(&a[4], bytes).map_err(|e| e.to_string())?;
    Ok(())
}
