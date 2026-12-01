//! Shared C1 adapter: validate actual selected producer records before sampling.
use crate::{Material, VISUAL_VERSION};
use strata_core::Manifest;
use strata_world::records::{
    visual_seed, BuildingPlan, HistoryGraph, MaterialId, ParcelPlan, TerrainQuery,
};

pub fn palette(id: MaterialId) -> Material {
    // The local enum selects a palette, not a second canonical wire type.
    match id {
        MaterialId::Concrete => Material::Concrete,
        MaterialId::PanelJoint => Material::PanelJoint,
        MaterialId::Asphalt => Material::Asphalt,
        MaterialId::Steel => Material::Steel,
        MaterialId::Glass => Material::Glass,
        MaterialId::Paint => Material::Paint,
    }
}

/// Return the C1 render-only seed for the exact selected S1 building.
/// Callers must decode producer records and verify manifest commitments first.
/// Does not create semantic events, change geometry or select a different parcel.
pub fn selected_seed(
    m: &Manifest,
    b: &BuildingPlan,
    t: &TerrainQuery,
    p: &ParcelPlan,
    h: &HistoryGraph,
) -> Result<u64, &'static str> {
    let epoch = m.genesis().final_epoch;
    let cx = (p.footprint.min.x + p.footprint.max.x).div_euclid(2);
    let cz = (p.footprint.min.z + p.footprint.max.z).div_euclid(2);
    if b.parcel != p.id
        || b.history != p.history
        || b.typology != 1
        || b.floors != 9
        || p.typology != 1
        || !p.abandoned
        || h.region != p.region
        || h.final_epoch != epoch
        || t.request.x != cx
        || t.request.z != cz
        || t.request.epoch != epoch
        || t.request.layer != 0
        || t.sample.natural_y.checked_add(i64::from(p.grade_delta_cm)) != Some(p.entrance.y)
    {
        return Err("S1 parcel, plan, history, terrain or grade mismatch");
    }
    let e = h
        .events
        .iter()
        .find(|e| e.id == p.history)
        .ok_or("missing final event")?;
    if e.parcel != Some(p.id) || e.kind != 9 || !e.abandoned || e.maintenance != p.maintenance {
        return Err("final history mismatch");
    }
    Ok(visual_seed(m, b.id, VISUAL_VERSION, 0))
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{atlas, tile_origin, SCENARIOS};
    use strata_core::{commitment, hex};

    #[test]
    fn exact_common_material_registry() {
        for id in 1..=6 {
            let m = MaterialId::try_from(id).unwrap();
            assert_eq!(palette(m).id(), id);
            assert_eq!(
                tile_origin(palette(m), 2),
                Some((usize::from(id - 1) * 68 + 2, 138))
            );
        }
        assert!(MaterialId::try_from(0).is_err());
        assert!(MaterialId::try_from(7).is_err());
    }

    #[test]
    fn frozen_v3_fixture_bytes() {
        let a = atlas(42, SCENARIOS).unwrap();
        assert_eq!(
            hex(&commitment(&a.rgba)),
            "3c402c1c70942e9b3406a7ceeada68d1debce095fa63beffe82f20f9700b5dcd"
        );
        assert_eq!(
            hex(&commitment(&a.roughness)),
            "c0d3c557b6a6af9eb681bf36c4fe1aec67c5d1192d480f4c53382597e34464bf"
        );
    }
}
