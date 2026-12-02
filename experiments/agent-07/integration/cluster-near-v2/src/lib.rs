//! Read-only raw development projection. Nothing here opens a public world,
//! decodes an A05 BuildingPlan, or updates a prepared renderer/physics scene.
use serde_json::Value;
use strata_a07_controller::{
    c1::Id,
    successor_prism::VerifiedRationalVerticalPrism,
};
use strata_core::{commitment, domain_hash};

pub mod near;
#[cfg(target_arch = "wasm32")]
mod wasm;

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
    pub decision: Id,
    pub purpose: &'static str,
}

#[derive(Debug)]
pub struct RawProjection {
    pub decision: Id,
    pub assignment: Id,
    pub pin: SourcePin,
    pub solids: Vec<VerifiedRationalVerticalPrism>,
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
        pin.nature_sha256, pin.raw_sha256, pin.decision].contains(&ZERO) || commitment(bytes) != pin.raw_sha256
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
    let domain: &[u8] = match pin.purpose {
        "housing" | "workshop" if model.get("engineered_foundation_accepted").and_then(Value::as_bool) == Some(false) =>
            b"STRATA/a00-dev-exterior-decision/v1",
        "public" if model.get("grammar").and_then(Value::as_str) == Some("two-terrace-public-pavilion")
            && model.get("source_terraces").and_then(Value::as_array).is_some_and(|t|
                t.len() == 2 && t.iter().all(|v| v["passage_to_other_terrace_accepted"].as_bool() == Some(false))) =>
            b"STRATA/a00-dev-public-terrace/v1",
        _ => return Err("unadmitted raw decision scope"),
    };
    if decision != pin.decision || model.get("purpose").and_then(Value::as_str) != Some(pin.purpose)
        || id(model.get("parcel_id").ok_or("decision must bind parcel")?)? != pin.parcel
        || id(model.get("source_nature_sha256").ok_or("decision must bind nature")?)? != pin.nature_sha256
        || model.get("access").and_then(|v| v.get("foot_access_accepted")).and_then(Value::as_bool) != Some(false)
        || domain_hash(domain,
            &serde_json::to_vec(&model).map_err(|_| "invalid decision JSON")?) != decision
    {
        return Err("producer decision digest, source, or scope mismatch");
    }
    let src = raw["raw_development_collision_solids"].as_array()
        .filter(|a| (1..=MAX_SOLIDS).contains(&a.len())).ok_or("raw solids resource limit")?;
    let mut solids = Vec::with_capacity(src.len());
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
    }
    Ok(RawProjection { decision, assignment, pin: pin.clone(), solids })
}

