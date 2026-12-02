//! Read-only raw development projection. Nothing here opens a public world,
//! decodes an A05 BuildingPlan, or updates a prepared renderer/physics scene.
pub mod pilot_stage;
#[cfg(target_arch = "wasm32")]
mod wasm_stage;

use serde_json::Value;
use std::collections::BTreeSet;
use strata_a07_controller::{
    c1::{Frame, Id},
    successor_prism::VerifiedRationalVerticalPrism,
    Controller, Input, World, V,
};
use strata_core::{commitment, domain_hash, hex};

pub type Result<T> = std::result::Result<T, &'static str>;

const MAX_BYTES: usize = 2 * 1024 * 1024;
const MAX_SOLIDS: usize = 4096;
const ZERO: Id = [0; 32];

/// Provision independently from the verified producer pin file, never from
/// the record passed to decode(). ZIP + assignments are provenance receipts,
/// not in the inner parcel JSON; keep them attached in stage admission.
#[derive(Clone, Debug)]
pub struct SourcePin {
    pub context: Id,
    pub archive_sha256: Id,
    pub assignments_sha256: Id,
    pub parcel: Id,
    pub nature_sha256: Id,
    pub raw_sha256: Id,
}

#[derive(Debug)]
pub struct RawProjection {
    pub decision: Id,
    pub assignment: Id,
    pub pin: SourcePin,
    pub solids: Vec<VerifiedRationalVerticalPrism>,
    pub wall_indices: Vec<usize>,
}

pub fn parse_hex(s: &str) -> Result<Id> {
    if s.len() != 64 || !s.bytes().all(|c| c.is_ascii_digit() || (b'a'..=b'f').contains(&c)) {
        return Err("invalid lowercase SHA-256");
    }
    let mut result = ZERO;
    for (i, dst) in result.iter_mut().enumerate() {
        *dst = u8::from_str_radix(&s[i*2..i*2+2],16).map_err(|_| "invalid hex")?;
    }
    if result == ZERO { return Err("zero identity"); }
    Ok(result)
}

fn id(value: &Value) -> Result<Id> {
    parse_hex(value.as_str().ok_or("identity must be a string")?)
}

fn number(value: &Value) -> Result<i64> {
    value.as_i64().ok_or("source ordinate is not an exact signed integer")
}

fn pair(value: &Value) -> Result<[i64; 2]> {
    let a = value.as_array().filter(|v| v.len()==2).ok_or("expected exact pair")?;
    Ok([number(&a[0])?, number(&a[1])?])
}

/// Only admits the genuine A00/A10 canonical raw parcel response over an
/// independently pinned exact-byte digest. Hash checks precede any semantic
/// projection. No default identities, shape fallback, or lossy XZ rounding.
pub fn decode(bytes: &[u8], pin: &SourcePin) -> Result<RawProjection> {
    if bytes.is_empty() || bytes.len() > MAX_BYTES {
        return Err("raw parcel resource limit");
    }
    if [pin.context, pin.archive_sha256, pin.assignments_sha256, pin.parcel,
        pin.nature_sha256, pin.raw_sha256].contains(&ZERO) || commitment(bytes) != pin.raw_sha256
    {
        return Err("raw parcel SHA-256 or independent pins mismatch");
    }
    // A00 canonical JSON is compact, recursively key-sorted, ASCII. Reject
    // ambiguous formatting/duplicate map keys instead of normalizing input.
    if !bytes.is_ascii() {
        return Err("raw parcel must use ASCII JSON");
    }
    let raw: Value = serde_json::from_slice(bytes).map_err(|_| "invalid raw parcel JSON")?;
    if serde_json::to_vec(&raw).map_err(|_| "invalid raw parcel JSON")? != bytes
        || id(&raw["parcel_id"])? != pin.parcel
        || raw.get("a05_admission") != Some(&Value::Null)
        || raw.get("a07_admission") != Some(&Value::Null)
        || raw["draw_double_sided"].as_bool() != Some(true)
    {
        return Err("raw parcel canonical/source scope mismatch");
    }
    let mut model = raw["decision"].as_object().ok_or("missing producer decision")?.clone();
    let decision = id(&model.remove("decision_id").ok_or("missing decision digest")?)?;
    let assignment = id(model.get("assignment_id").ok_or("missing assignment reference")?)?;
    id(model.get("street_id").ok_or("missing street reference")?)?;
    if id(model.get("parcel_id").ok_or("decision must bind parcel")?)? != pin.parcel
        || id(model.get("source_nature_sha256").ok_or("decision must bind nature")?)? != pin.nature_sha256
        || model.get("engineered_foundation_accepted").and_then(Value::as_bool) != Some(false)
        || model.get("access").and_then(|v| v.get("foot_access_accepted")).and_then(Value::as_bool) != Some(false)
        || domain_hash(b"STRATA/a00-dev-exterior-decision/v1",
            &serde_json::to_vec(&model).map_err(|_| "invalid decision JSON")?) != decision
    {
        return Err("producer decision digest, source, or scope mismatch");
    }
    let src = raw["raw_development_collision_solids"].as_array()
        .filter(|a| (1..=MAX_SOLIDS).contains(&a.len())).ok_or("raw solids resource limit")?;
    let mut solids = Vec::with_capacity(src.len());
    let mut wall_indices = Vec::new();
    for (i, solid) in src.iter().enumerate() {
        let role = solid["role"].as_str().ok_or("missing solid role")?;
        if solid.as_object().map(|m| m.len()) != Some(5)
            || solid["kind"].as_str() != Some("extruded-quad-xzy")
            || solid["xz_denominator"].as_i64() != Some(1_000_000)
            || role.is_empty()
            || role.len() > 41
            || !role.as_bytes()[0].is_ascii_lowercase()
            || !role.bytes().all(|b| b.is_ascii_lowercase() || b == b'-')
        {
            return Err("unsupported raw solid type/denominator/role");
        }
        let points = solid["corners_xz_numerator_cm"].as_array()
            .filter(|a| a.len() == 4).ok_or("source solid must have four corners")?;
        let corners = [pair(&points[0])?,pair(&points[1])?,pair(&points[2])?,pair(&points[3])?];
        let y = pair(&solid["y_range_cm"])?;
        if y[0] >= y[1] {
            return Err("source solid has empty height");
        }
        let mut identity = [0u8; 68];
        identity[..32].copy_from_slice(&decision);
        identity[32..64].copy_from_slice(&pin.raw_sha256);
        identity[64..].copy_from_slice(&(i as u32).to_le_bytes());
        // Local diagnostic material only. Source rendering has a separate
        // material vocabulary and is not authorized by this projection.
        solids.push(VerifiedRationalVerticalPrism {
            context: pin.context,
            source_decision: decision,
            collider: domain_hash(b"STRATA/a07-raw-prism-projection/v1", &identity),
            corners_xz_numerator_cm: corners,
            y_range_cm: y,
            material: 2,
        });
        if role == "wall" { wall_indices.push(i); }
    }
    Ok(RawProjection { decision, assignment, pin: pin.clone(), solids, wall_indices })
}

pub fn apply(world: World, frame: Frame, record: &RawProjection) -> Result<World> {
    world.with_verified_rational_vertical_prisms(
        frame, record.pin.context, &BTreeSet::from([record.decision]), &record.solids,
    ).map_err(|_| "source rational prism geometry failed A07 validation")
}

/// Actual source diagnostic: move the existing controller straight toward
/// an isolated real wall. This is not a complete-world or portal test.
pub fn source_wall_probe(record: &RawProjection, frame: Frame) -> Result<(f64,f64,usize)> {
    let solid = record.wall_indices.iter().map(|&i| &record.solids[i])
        .find(|p| p.y_range_cm[1].saturating_sub(p.y_range_cm[0]) >= 175 &&
            (0..4).any(|i| {
                let a = p.corners_xz_numerator_cm[i];
                let b = p.corners_xz_numerator_cm[(i+1)%4];
                a[0] != b[0] && a[1] != b[1]
            })).ok_or("no vertical oriented wall in this specific source parcel")?;
    let corners = solid.corners_xz_numerator_cm;
    let local = |p:[i64;2]| ((
        i128::from(p[0])-i128::from(frame.origin[0])*1_000_000) as f64/100_000_000.,
        (i128::from(p[1])-i128::from(frame.origin[2])*1_000_000) as f64/100_000_000.);
    let points = corners.map(local);
    let center = points.iter().fold((0.,0.), |(x,z),&(a,b)| (x+a/4.,z+b/4.));
    let longest = (0..4).filter_map(|i| {
        let a=points[i]; let b=points[(i+1)%4];
        let delta=(b.0-a.0,b.1-a.1);
        (delta.0!=0. && delta.1!=0.).then_some((delta.0.hypot(delta.1),a,b))
    }).max_by(|a,b| a.0.total_cmp(&b.0)).ok_or("oriented edge missing")?;
    let (len,a,b)=longest;
    let m=((a.0+b.0)*0.5,(a.1+b.1)*0.5);
    let mut nx=(b.1-a.1)/len;
    let mut nz=(a.0-b.0)/len;
    if nx*(center.0-m.0)+nz*(center.1-m.1)>0. { nx = -nx; nz = -nz; }
    let y = frame.local([frame.origin[0], solid.y_range_cm[0], frame.origin[2]], [0;3])
        .map_err(|_| "source diagnostic frame rejected")?.1;
    let world = World::from_local_boxes(&[(V(-100.,y-1.,-100.),V(100.,y,100.))])
        .ok_or("diagnostic footing rejected")?
        .with_verified_rational_vertical_prisms(frame,record.pin.context,&BTreeSet::from([record.decision]),
            std::slice::from_ref(solid)).map_err(|_| "diagnostic wall geometry rejected")?;
    let support = 0.30 * (nx.abs()+nz.abs());
    let reach = support+0.75;
    let mut c = Controller::spawn(&world,V(m.0+nx*reach,y,m.1+nz*reach)).ok_or("diagnostic spawn rejected")?;
    for _ in 0..50 {
        if !c.tick(&world,Input{x:-nx,z:-nz,..Input::default()}) { return Err("diagnostic movement failed"); }
    }
    let p=c.position();
    let gap=(p.0-m.0)*nx+(p.2-m.1)*nz;
    if (gap-support-0.0001).abs() > 0.002 || c.recovery_count()!=0 {
        return Err("actual source contact misses exact expanded prism");
    }
    Ok((gap,support,record.solids.iter().flat_map(|p|p.corners_xz_numerator_cm)
        .flatten().filter(|n| n.rem_euclid(1_000_000)!=0).count()))
}

/// CLI helper: output receipt after all prisms validate and after physical
/// motion against one actual oriented source wall. Never emits a WASM packet.
pub fn diagnostic_receipt(raw: &[u8], pin: &SourcePin) -> Result<String> {
    let projected=decode(raw,pin)?;
    let first=projected.solids.first().ok_or("empty source parcel")?;
    let origin=[
        first.corners_xz_numerator_cm[0][0].div_euclid(1_000_000),
        first.y_range_cm[0],
        first.corners_xz_numerator_cm[0][1].div_euclid(1_000_000),
    ];
    let frame=Frame{origin,horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
    let world=World::from_local_boxes(&[]).ok_or("empty diagnostic world rejected")?;
    apply(world,frame,&projected)?;
    let (gap,support,fractional)=source_wall_probe(&projected,frame)?;
    let mut tampered=raw.to_vec();
    tampered[0]^=1;
    if decode(&tampered,pin).is_ok() { return Err("tampered source was admitted"); }
    Ok(format!("PASS raw={} parcel={} decision={} assignment={} prisms={} fractional_xz={} contact_m={gap:.9} support_m={support:.9} tamper=rejected; diagnostic only",
        hex(&pin.raw_sha256),hex(&pin.parcel),hex(&projected.decision),hex(&projected.assignment),
        projected.solids.len(),fractional))
}

#[cfg(test)]
mod tests {
    use super::*;
    use serde_json::json;

    fn fixture() -> (Value, SourcePin) {
        let pin=SourcePin{
            context:[1;32],archive_sha256:[2;32],assignments_sha256:[3;32],
            parcel:[4;32],nature_sha256:[5;32],raw_sha256:ZERO,
        };
        let mut d=json!({
            "assignment_id": hex(&[6;32]), "parcel_id": hex(&pin.parcel),
            "street_id": hex(&[7;32]), "source_nature_sha256": hex(&pin.nature_sha256),
            "engineered_foundation_accepted": false,
            "access":{"foot_access_accepted":false}
        });
        d["decision_id"]=json!(hex(&domain_hash(b"STRATA/a00-dev-exterior-decision/v1",&serde_json::to_vec(&d).unwrap())));
        (json!({
            "decision": d, "parcel_id": hex(&pin.parcel), "a05_admission":null,
            "a07_admission":null, "draw_double_sided":true,
            "raw_development_collision_solids":[{
                "kind":"extruded-quad-xzy","role":"wall","xz_denominator":1_000_000,
                "corners_xz_numerator_cm":[[100_000_001,0],[0,100_000_001],[-100_000_001,0],[0,-100_000_001]],
                "y_range_cm":[0,210]
            }]
        }),pin)
    }

    fn encoded(value: &Value, mut pin: SourcePin) -> (Vec<u8>, SourcePin) {
        let bytes=serde_json::to_vec(value).unwrap();
        pin.raw_sha256=commitment(&bytes);
        (bytes,pin)
    }

    #[test]
    fn exact_pin_tamper_and_scope() {
        let (value,pin)=fixture();
        let (mut bytes,pin)=encoded(&value,pin);
        let rec=decode(&bytes,&pin).unwrap();
        assert_eq!(rec.solids[0].corners_xz_numerator_cm[0][0],100_000_001);
        assert_eq!(rec.pin.archive_sha256,pin.archive_sha256);
        let (_,_,fractional)=source_wall_probe(&rec,
            Frame{origin:[0;3],horizontal_limit:1_000_000,vertical_limit:1_000_000}).unwrap();
        assert_eq!(fractional,4);
        bytes[0]^=1;
        assert!(decode(&bytes,&pin).unwrap_err().contains("SHA-256"));
        let (mut value,pin)=fixture();
        value["raw_development_collision_solids"][0]["xz_denominator"]=json!(1_000);
        let (bytes,pin)=encoded(&value,pin);
        assert!(decode(&bytes,&pin).unwrap_err().contains("denominator"));
    }

    #[test]
    fn repinned_wrong_decision_and_wrong_nature_rejected() {
        let (mut value,pin)=fixture();
        value["decision"]["assignment_id"]=json!(hex(&[9;32]));
        let (bytes,pin)=encoded(&value,pin);
        assert!(decode(&bytes,&pin).unwrap_err().contains("decision digest"));
        let (value,pin)=fixture();
        let (bytes,mut pin)=encoded(&value,pin);
        pin.nature_sha256=[11;32];
        assert!(decode(&bytes,&pin).unwrap_err().contains("source"));
    }
}
