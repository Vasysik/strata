//! A06 bridge to A01's actual shared C1 records; no duplicate canonical codec.
use std::fmt::Write as _;
use strata_a06_decay_experiment::{tile_origin, Material, VISUAL_VERSION};
use strata_core::{hex, Manifest};
use strata_world::records::{visual_seed, BuildingPlan, HistoryGraph, MaterialId, ParcelPlan, TerrainQuery, TerrainTile};

fn read(path: &str, max: u64) -> Result<Vec<u8>, String> {
    if std::fs::metadata(path).map_err(|e| e.to_string())?.len() > max {
        return Err("input limit".into());
    }
    std::fs::read(path).map_err(|e| e.to_string())
}

fn palette(id: MaterialId) -> Material {
    // Shared C1 type at the integration boundary. The experimental enum
    // remains a private-in-practice palette selector, never a second wire codec.
    match id {
        MaterialId::Concrete => Material::Concrete,
        MaterialId::PanelJoint => Material::PanelJoint,
        MaterialId::Asphalt => Material::Asphalt,
        MaterialId::Steel => Material::Steel,
        MaterialId::Glass => Material::Glass,
        MaterialId::Paint => Material::Paint,
    }
}

fn main() -> Result<(), String> {
    let args: Vec<_> = std::env::args().skip(1).collect();
    if !(8..=70).contains(&args.len()) {
        return Err("usage: visual-seed MANIFEST GENERATOR PARAMETERS BUILDING TERRAIN_QUERY PARCEL HISTORY ENGINEERED_TILE...".into());
    }
    let limit = 64 * 1024 * 1024;
    let m = Manifest::decode(&read(&args[0], 160)?).map_err(|e| format!("{e:?}"))?;
    m.verify_generator(&read(&args[1], limit)?).map_err(|e| format!("{e:?}"))?;
    m.verify_parameters(&read(&args[2], limit)?).map_err(|e| format!("{e:?}"))?;
    let b = BuildingPlan::decode(&read(&args[3], limit)?, &m).map_err(|e| format!("{e:?}"))?;
    let t = TerrainQuery::decode(&read(&args[4], limit)?, &m).map_err(|e| format!("{e:?}"))?;
    let p = ParcelPlan::decode(&read(&args[5], limit)?, &m).map_err(|e| format!("{e:?}"))?;
    let h = HistoryGraph::decode(&read(&args[6], limit)?, &m).map_err(|e| format!("{e:?}"))?;
    let epoch = m.genesis().final_epoch;
    let cx = (p.footprint.min.x + p.footprint.max.x).div_euclid(2);
    let cz = (p.footprint.min.z + p.footprint.max.z).div_euclid(2);
    if b.parcel != p.id || b.history != p.history || b.typology != 1 || b.floors != 9
        || p.typology != 1 || !p.abandoned || h.region != p.region || h.final_epoch != epoch
        || t.request.x != cx || t.request.z != cz || t.request.epoch != epoch
        || t.request.layer != 0
        || t.sample.natural_y.checked_add(i64::from(p.grade_delta_cm)) != Some(p.entrance.y)
    {
        return Err("S1 parcel, plan, history, terrain or grade mismatch".into());
    }
    let e = h.events.iter().find(|e| e.id == p.history).ok_or("missing final event")?;
    if e.parcel != Some(p.id) || e.kind != 9 || !e.abandoned || e.maintenance != p.maintenance {
        return Err("final history mismatch".into());
    }
    let source = b.hash(&m).map_err(|e| format!("{e:?}"))?;
    let terrain = t.hash(&m).map_err(|e| format!("{e:?}"))?;
    let parcel = p.hash(&m).map_err(|e| format!("{e:?}"))?;
    let history = h.hash(&m).map_err(|e| format!("{e:?}"))?;
    let seed = visual_seed(&m, b.id, VISUAL_VERSION, 0);
    let mut out = format!(
        r#"{{"world":"{}","building":"{}","parcel":"{}","history":"{}","source_hash":"{}","terrain_source":"{}","parcel_source":"{}","history_source":"{}","seed":"{}","visual_version":{},"epoch":{},"moisture":{},"terrain_quality":{},"tiles":["#,
        hex(&m.world_id().bytes()), hex(&b.id), hex(&p.id), hex(&p.history), hex(&source),
        hex(&terrain), hex(&parcel), hex(&history), seed, VISUAL_VERSION, epoch, t.sample.moisture, t.sample.quality
    );
    for id in 1..=6u16 {
        let material = MaterialId::try_from(id).map_err(|e| format!("{e:?}"))?;
        let (x, y) = tile_origin(palette(material), 2).ok_or("missing atlas tile")?;
        if id > 1 { out.push(','); }
        write!(out, r#"{{"id":{id},"x":{x},"y":{y},"width":64,"height":64}}"#).unwrap();
    }
    let origin = b.origin;
    write!(out, r#"],"origin_cm":[{},{},{}],"rooms":["#, origin.x, origin.y, origin.z).unwrap();
    for (i, room) in b.rooms.iter().enumerate() {
        if i > 0 { out.push(','); }
        let a = room.bounds.min;
        let z = room.bounds.max;
        write!(out, r#"{{"id":"{}","bounds_cm":[{},{},{},{},{},{}]}}"#,
               hex(&room.id), a.x, a.y, a.z, z.x, z.y, z.z).unwrap();
    }
    out.push_str(r#"],"parcel_events":["#);
    for (i, event) in h.events.iter().filter(|e| e.parcel == Some(p.id)).enumerate() {
        if i > 0 { out.push(','); }
        write!(out, r#"{{"id":"{}","epoch":{},"stage":{},"kind":{},"maintenance":{},"abandoned":{},"predecessors":["#,
               hex(&event.id), event.epoch, event.stage, event.kind, event.maintenance, event.abandoned).unwrap();
        for (j, predecessor) in event.predecessors.iter().enumerate() {
            if j > 0 { out.push(','); }
            write!(out, r#""{}""#, hex(predecessor)).unwrap();
        }
        out.push_str("]}");
    }
    out.push_str(r#"],"terrain_tiles":["#);
    let mut seen = std::collections::BTreeSet::new();
    for (i, path) in args[7..].iter().enumerate() {
        let tile = TerrainTile::decode(&read(path, limit)?, &m).map_err(|e| format!("{e:?}"))?;
        if tile.layer != 1 || tile.epoch != epoch
            || !seen.insert((tile.chunk.cx, tile.chunk.cz))
        {
            return Err("wrong epoch/layer or duplicate engineered tile".into());
        }
        let hash = tile.hash(&m).map_err(|e| format!("{e:?}"))?;
        if i > 0 { out.push(','); }
        write!(out, r#"{{"chunk":[{},{}],"source_hash":"{}","heights":{:?}}}"#,
               tile.chunk.cx, tile.chunk.cz, hex(&hash), tile.heights).unwrap();
    }
    out.push_str("]}");
    println!("{out}");
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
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
}
