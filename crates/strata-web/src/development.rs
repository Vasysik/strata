//! Browser validation for non-release development architecture records.
//! All record parsing and semantic checks stay in strata-world.
use std::sync::{Mutex, OnceLock};
use strata_world::records::development::{
    DevelopmentContext, DevelopmentGeometry, DevelopmentPlan, CONTEXT_LEN,
};

const MAX_INPUT: usize = 8 * 1024 * 1024 + 32;

struct State {
    context: Option<DevelopmentContext>,
    input: Vec<u8>,
}
static STATE: Mutex<State> = Mutex::new(State {
    context: None,
    input: Vec::new(),
});
static VECTORS: OnceLock<String> = OnceLock::new();

#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_abi_version() -> u32 {
    1
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_reserve(len: usize) -> *mut u8 {
    let mut s = STATE.lock().unwrap();
    s.input.clear();
    if len == 0 || len > MAX_INPUT || s.input.try_reserve_exact(len).is_err() {
        return std::ptr::null_mut();
    }
    s.input.resize(len, 0);
    s.input.as_mut_ptr()
}

/// Input = independently expected context ID followed by descriptor bytes.
#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_open() -> u32 {
    let mut s = STATE.lock().unwrap();
    s.context = None;
    let input = std::mem::take(&mut s.input);
    if input.len() != 32 + CONTEXT_LEN {
        return 1;
    }
    match DevelopmentContext::decode(&input[32..]) {
        Ok(c) if c.context_id() == input[..32] => {
            s.context = Some(c);
            0
        }
        _ => 2,
    }
}

/// Input = independently expected development source hash, then v2 bytes.
#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_verify_plan() -> u32 {
    let mut s = STATE.lock().unwrap();
    let input = std::mem::take(&mut s.input);
    let Some(c) = &s.context else {
        return 2;
    };
    if input.len() <= 32 {
        return 1;
    }
    match DevelopmentPlan::decode(&input[32..], c).and_then(|p| p.hash(c)) {
        Ok(hash) if hash == input[..32] => 0,
        _ => 3,
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_close() {
    let mut s = STATE.lock().unwrap();
    s.context = None;
    s.input = Vec::new();
}

fn vectors() -> &'static String {
    VECTORS.get_or_init(strata_world::fixture_development::vector_text)
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_vector_len() -> usize {
    vectors().len()
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_vector_ptr() -> *const u8 {
    vectors().as_ptr()
}

/// Input = expected geometry hash[32], plan length u32 LE, plan, record.
#[unsafe(no_mangle)]
pub extern "C" fn strata_dev_verify_geometry(kind: u32) -> u32 {
    let mut s = STATE.lock().unwrap();
    let input = std::mem::take(&mut s.input);
    let Some(c) = &s.context else {
        return 2;
    };
    if input.len() <= 36 {
        return 1;
    }
    let len = u32::from_le_bytes(input[32..36].try_into().unwrap()) as usize;
    if len == 0 || len >= input.len() - 36 {
        return 1;
    }
    let Ok(plan) = DevelopmentPlan::decode(&input[36..36 + len], c) else {
        return 3;
    };
    let Ok(g) = DevelopmentGeometry::new(c, &plan) else {
        return 3;
    };
    let body = &input[36 + len..];
    let hash = match kind {
        6 => g.decode_mesh(body).and_then(|v| g.mesh_hash(&v)),
        7 => g.decode_collider(body).and_then(|v| g.collider_hash(&v)),
        _ => return 1,
    };
    match hash {
        Ok(h) if h == input[..32] => 0,
        _ => 3,
    }
}
