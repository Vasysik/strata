//! A05 canonical panel-nine producer. One legacy local grammar, one C1 projection.
//! A01 owns all record codecs; callers verify A03 natural anchor and A04 lineage.
pub mod design;
pub mod district;
pub mod panel;
mod slots;

use std::collections::{BTreeMap, BTreeSet};

use strata_core::{Hash, Manifest};
use strata_math::{Aabb, Vec3};
use strata_world::{records as rec, ObjectKey, Stage};

use panel::{generate, validate, Bounds, BuildingPlan, Point, SiteFixture, Solid};

type Cm = [i64; 3];
const ZERO: Hash = [0; 32];

fn err(e: impl std::fmt::Debug) -> String {
    format!("{e:?}")
}
fn vec3(p: Cm) -> Vec3 {
    Vec3 {
        x: p[0],
        y: p[1],
        z: p[2],
    }
}
fn cm(p: Vec3) -> Cm {
    [p.x, p.y, p.z]
}
fn aabb(min: Cm, max: Cm) -> Aabb {
    Aabb {
        min: vec3(min),
        max: vec3(max),
    }
}
fn local(p: Point, turn: u8) -> Cm {
    let [x, z, y] = p.map(i64::from);
    match turn {
        0 => [x, y, z],
        1 => [z, y, -x],
        2 => [-x, y, -z],
        3 => [-z, y, x],
        _ => unreachable!(),
    }
}
fn box_c1(b: Bounds, turn: u8) -> Aabb {
    let a = local(b.min, turn);
    let b = local(b.max, turn);
    aabb(
        std::array::from_fn(|i| a[i].min(b[i])),
        std::array::from_fn(|i| a[i].max(b[i])),
    )
}
fn add(a: Cm, b: Cm) -> Result<Cm, String> {
    let mut out = [0; 3];
    for i in 0..3 {
        out[i] = a[i].checked_add(b[i]).ok_or("coordinate overflow")?;
    }
    Ok(out)
}
fn place(
    m: &Manifest,
    p: &rec::ParcelPlan,
    natural_y: i64,
) -> Result<(BuildingPlan, Cm, u8, Cm), String> {
    let lo = cm(p.footprint.min);
    let hi = cm(p.footprint.max);
    let entry = cm(p.entrance);
    let x = (lo[0] + hi[0]).div_euclid(2);
    let z = (lo[2] + hi[2]).div_euclid(2);
    let anchor = [x, natural_y, z];
    vec3(anchor).validate(m).map_err(err)?;
    let width = 1400_i64;
    let (origin, turn) = match (entry[0], entry[2]) {
        (a, b) if a == x && b == lo[2] => ([x - width / 2, entry[1], b + 400], 0),
        (a, b) if a == lo[0] && b == z => ([a + 400, entry[1], z + width / 2], 1),
        (a, b) if a == x && b == hi[2] => ([x + width / 2, entry[1], b - 400], 2),
        (a, b) if a == hi[0] && b == z => ([a - 400, entry[1], z - width / 2], 3),
        _ => return Err("S1 requires centered entrance on parcel boundary".into()),
    };
    let mut plan = generate(SiteFixture {
        parcel: 101,
        sections: 1,
        width: width as i32,
    })?;
    if p.grade_delta_cm > 15 {
        plan.solids.push(Solid {
            id: "101/approach-foundation".into(),
            material: "concrete",
            bounds: Bounds {
                min: [-100, -400, -p.grade_delta_cm],
                max: [width as i32 + 100, 0, -15],
            },
        });
    }
    validate(&plan)?;
    for s in &plan.solids {
        let b = box_c1(s.bounds, turn);
        let a = add(origin, cm(b.min))?;
        let d = add(origin, cm(b.max))?;
        vec3(a).validate(m).map_err(err)?;
        vec3(d).validate(m).map_err(err)?;
        if [0, 2].into_iter().any(|i| a[i] < lo[i] || d[i] > hi[i]) {
            return Err("building outside historical footprint".into());
        }
    }
    Ok((plan, origin, turn, anchor))
}

struct Keys<'a> {
    manifest: &'a Manifest,
    anchor: Cm,
    birth: u32,
    seen: BTreeSet<Hash>,
}
impl Keys<'_> {
    fn make(&mut self, stage: Stage, parent: Hash, label: &str) -> Result<Hash, String> {
        let id = ObjectKey {
            stage,
            parent,
            anchor: vec3(self.anchor),
            birth_epoch: self.birth,
            slot: slots::slot(stage, label)?,
        }
        .id(self.manifest)
        .map_err(err)?
        .bytes();
        if id == ZERO || !self.seen.insert(id) {
            return Err("duplicate semantic ID".into());
        }
        Ok(id)
    }
}
fn role(s: &Solid) -> u16 {
    if s.id.contains("foundation") || s.id.contains("footing") {
        6
    } else if s.id.contains("rail-") || s.id.contains("parapet-") {
        5
    } else if s.id.contains("-step-") || s.id.contains("half-landing") {
        3
    } else if s.id.contains("/floor/9/roof-") {
        4
    } else if s.id.contains("/panel/") {
        1
    } else {
        2
    }
}
fn material(s: &Solid) -> Result<rec::MaterialId, String> {
    match s.material {
        "concrete" => Ok(rec::MaterialId::Concrete),
        "metal" => Ok(rec::MaterialId::Steel),
        _ => Err("unknown material".into()),
    }
}
fn union(lo: &mut Cm, hi: &mut Cm, b: Aabb) {
    for i in 0..3 {
        lo[i] = lo[i].min(cm(b.min)[i]);
        hi[i] = hi[i].max(cm(b.max)[i]);
    }
}
pub struct Output {
    pub plan: rec::BuildingPlan,
    pub source: Hash,
    pub colliders: Vec<rec::Collider>,
    pub room_ids: BTreeMap<String, Hash>,
}
pub fn project(m: &Manifest, p: &rec::ParcelPlan, natural_y: i64) -> Result<Output, String> {
    // Only the decoded A04 parcel is accepted. The legacy grammar provides local shape.
    p.encode(m).map_err(err)?;
    if p.typology != 1 || natural_y.checked_add(i64::from(p.grade_delta_cm)) != Some(p.entrance.y) {
        return Err("invalid panel-nine parcel or natural birth anchor".into());
    }
    let (plan, origin, turn, anchor) = place(m, p, natural_y)?;
    let mut keys = Keys {
        manifest: m,
        anchor,
        birth: p.birth_epoch,
        seen: BTreeSet::new(),
    };
    let id = keys.make(Stage::Building, p.id, "panel-nine/v1")?;
    let mut components = Vec::new();
    let mut lo = [i64::MAX; 3];
    let mut hi = [i64::MIN; 3];
    for solid in &plan.solids {
        let component = keys.make(Stage::Component, id, &solid.id)?;
        let bounds = box_c1(solid.bounds, turn);
        union(&mut lo, &mut hi, bounds);
        components.push(rec::Component {
            id: component,
            role: role(solid),
            material: material(solid)?,
            bounds,
        });
    }
    components.sort_by_key(|c| c.id);
    let mut room_ids = BTreeMap::new();
    let mut rooms = Vec::new();
    for r in &plan.rooms {
        let room_id = keys.make(Stage::Room, id, &r.id)?;
        room_ids.insert(r.id.clone(), room_id);
        let bounds = box_c1(r.bounds, turn);
        union(&mut lo, &mut hi, bounds);
        rooms.push(rec::Room {
            id: room_id,
            bounds,
        });
    }
    rooms.sort_by_key(|r| r.id);
    let mut portals = Vec::new();
    for e in &plan.portals {
        let from = *room_ids.get(&e.from).unwrap_or(&ZERO);
        let to = *room_ids.get(&e.to).unwrap_or(&ZERO);
        if from == ZERO && to == ZERO {
            continue;
        }
        if from == to {
            return Err("portal self edge".into());
        }
        let (kind, opening) = if let Some(name) = &e.opening {
            let opening = plan
                .openings
                .iter()
                .find(|o| o.id == *name)
                .ok_or("opening missing")?;
            (1, box_c1(opening.bounds, turn))
        } else {
            let stair = plan.nodes[&e.from][2] != plan.nodes[&e.to][2];
            let mut a = [i64::MAX; 3];
            let mut b = [i64::MIN; 3];
            for &q in &e.waypoints {
                let v = local(q, turn);
                union(
                    &mut a,
                    &mut b,
                    aabb(
                        [v[0] - 30, v[1], v[2] - 30],
                        [v[0] + 30, v[1] + 175, v[2] + 30],
                    ),
                );
            }
            (if stair { 2 } else { 4 }, aabb(a, b))
        };
        let name = format!("{}->{}", e.from, e.to);
        let mut waypoints = vec![vec3(local(plan.nodes[&e.from], turn))];
        waypoints.extend(e.waypoints.iter().map(|&q| vec3(local(q, turn))));
        waypoints.push(vec3(local(plan.nodes[&e.to], turn)));
        portals.push(rec::Portal {
            id: keys.make(Stage::Portal, id, &name)?,
            from,
            to,
            opening,
            kind,
            blocked: false,
            waypoints,
        });
    }
    portals.sort_by_key(|p| p.id);
    let canonical = rec::BuildingPlan {
        id,
        parcel: p.id,
        history: p.history,
        origin: vec3(origin),
        bounds: aabb(lo, hi),
        typology: 1,
        floors: 9,
        components,
        rooms,
        portals,
    };
    let bytes = canonical.encode(m).map_err(err)?;
    let decoded = rec::BuildingPlan::decode(&bytes, m).map_err(err)?;
    if decoded != canonical {
        return Err("A01 BuildingPlan roundtrip mismatch".into());
    }
    let source = decoded.hash(m).map_err(err)?;
    let mut colliders = Vec::new();
    for c in &decoded.components {
        let col = rec::Collider {
            id: keys.make(Stage::Collider, c.id, "aabb")?,
            component: c.id,
            source_hash: source,
            origin: decoded.origin,
            shape: 0,
            bounds: c.bounds,
            vertices: vec![],
        };
        let bytes = col.encode(m).map_err(err)?;
        if rec::Collider::decode(&bytes, m).map_err(err)? != col {
            return Err("A01 Collider roundtrip mismatch".into());
        }
        colliders.push(col);
    }
    colliders.sort_by_key(|c| c.id);
    Ok(Output {
        plan: decoded,
        source,
        colliders,
        room_ids,
    })
}
