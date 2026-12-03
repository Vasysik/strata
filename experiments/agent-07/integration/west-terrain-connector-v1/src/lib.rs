//! Read-only raw development projection. Nothing here opens a public world,
//! decodes an A05 BuildingPlan, or updates a prepared renderer/physics scene.
use serde_json::Value;
use strata_a07_controller::{
    c1::Id,
    successor_prism::VerifiedRationalVerticalPrism,
};
use strata_core::{commitment, domain_hash};

pub mod near;
mod historic;
mod hillside;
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
    pub kind: &'static str,
}

#[derive(Debug)]
pub struct RawProjection {
    pub decision: Id,
    pub assignment: Id,
    pub pin: SourcePin,
    pub solids: Vec<VerifiedRationalVerticalPrism>,
    pub support_indices: Vec<usize>,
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
    let mut raw: Value = serde_json::from_slice(bytes).map_err(|_| "invalid raw parcel JSON")?;
    if serde_json::to_vec(&raw).map_err(|_| "invalid raw parcel JSON")? != bytes
        || id(&raw["parcel_id"])? != pin.parcel {
        return Err("unmatched canonical raw parcel");
    }
    let (decision,assignment)=match pin.kind {
        "building_draft_v1" => {
            if raw.get("a05_admission") != Some(&Value::Null)
                || raw.get("a07_admission") != Some(&Value::Null)
                || raw["draw_double_sided"].as_bool() != Some(true) {
                return Err("unverified legacy flags or material scope");
            }
            let mut d=raw["decision"].as_object().ok_or("missing producer decision")?.clone();
            let decision=id(&d.remove("decision_id").ok_or("missing decision digest")?)?;
            let a=id(d.get("assignment_id").ok_or("missing assignment")?)?;
            id(d.get("street_id").ok_or("missing street binding")?)?;
            if decision!=pin.decision || d.get("nature_source").is_some()
                || id(d.get("parcel_id").ok_or("missing decision parcel")?)?!=pin.parcel
                || id(d.get("source_nature_sha256").ok_or("missing nature claim")?)?!=pin.nature_sha256
                || d.get("purpose").and_then(Value::as_str)!=Some(pin.purpose) {
                return Err("unmatched raw building lineage");
            }
            let domain:&[u8]=if d.get("grammar").and_then(Value::as_str)==Some("late-stepped-heavy-panel-slab"){
                if pin.purpose!="housing" || d.get("no_fill_cut").and_then(Value::as_bool)!=Some(true)
                    || d.get("levels").and_then(Value::as_u64)!=Some(8)
                    || !d.get("internal_stairs_rise_run_cm").and_then(Value::as_array).is_some_and(|x|x.len()==7)
                {
                    return Err("unverified heavy staircase source scope");
                }
                b"STRATA/a00-dev-stepped-heavy-housing/v1"
            }else{
                if !matches!(pin.purpose,"housing"|"workshop")
                    || d.get("engineered_foundation_accepted").and_then(Value::as_bool)!=Some(false)
                    || d.get("access").and_then(|v|v.get("foot_access_accepted")).and_then(Value::as_bool)!=Some(false)
                {return Err("unverified revised massing scope");}
                id(d.get("old_decision_id").ok_or("missing old decision")?)?;
                b"STRATA/a00-dev-longitudinal-mass/v1"
            };
            if domain_hash(domain,&serde_json::to_vec(&d).map_err(|_|"invalid decision")?)!=decision {
                return Err("revised building decision hash");
            }
            (decision,a)
        },
        "civic_access_draft_v1" => {
            let decision=id(&raw["content_sha256"])?;
            if decision!=pin.decision || pin.purpose!="public"
                || raw["schema"].as_str()!=Some("STRATA_A00_DEV_CIVIC_ACCESS_DRAFT_V1")
                || raw.get("decision").is_some()
                || raw["a05_admitted"].as_bool()!=Some(false)
                || raw["a07_walk_test_accepted"].as_bool()!=Some(false)
                || raw["before_footprints_preserved"].as_bool()!=Some(true)
                || raw["no_terrain_flattening"].as_bool()!=Some(true)
                || raw["development_model_only"].as_bool()!=Some(true)
                || id(&raw["planning_context"])?!=pin.context
                || id(&raw["source_tile_sha256"])?!=pin.nature_sha256
                || id(&raw["native_assignment_sha256"])?!=pin.assignments_sha256
                || raw["original_raw_parcel_sha256"].as_str()!=Some("78ba674d0daacdb8947506ecffc5721b980c9e74952efd7154337780dd8c93f0") {
                return Err("civic outer case or lineage mismatch");
            }
            raw.as_object_mut().ok_or("invalid civic object")?.remove("content_sha256");
            if domain_hash(b"STRATA/a00-dev-civic-access-draft/v1",&serde_json::to_vec(&raw).map_err(|_|"invalid civic object")?)!=decision {
                return Err("civic decision body digest");
            }
            (decision,pin.assignments_sha256)
        },
        _=>return Err("unknown ensemble raw record kind"),
    };
    let src = raw["raw_development_collision_solids"].as_array()
        .filter(|a| (1..=MAX_SOLIDS).contains(&a.len())).ok_or("raw solids resource limit")?;
    let mut solids = Vec::with_capacity(src.len());
    let mut support_indices=Vec::new();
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
        if matches!(role,"bearing-pier"|"terrain-bearing-pier"|"access-bearing-pier"|
            "frontage-bearing-tread"|"grounded-frontage-tread"|"grounded-side-tread") {support_indices.push(i);}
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
    Ok(RawProjection { decision, assignment, pin: pin.clone(), solids, support_indices })
}


mod west_fixed;

mod pond;

mod west_edge;
