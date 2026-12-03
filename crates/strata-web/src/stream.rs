//! Bounded input/output ABI for the browser world streaming adapter.
use std::sync::Mutex;
use strata_world::runtime::{request_bytes, RuntimeError, RuntimeWorld, MAX_INPUT};
use strata_world::ChunkKey;

struct State {
    world: Option<RuntimeWorld>,
    input: Vec<u8>,
    output: Vec<u8>,
}
static STATE: Mutex<State> = Mutex::new(State {
    world: None,
    input: Vec::new(),
    output: Vec::new(),
});

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_abi_version() -> u32 {
    1
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_reserve(len: usize) -> *mut u8 {
    let mut s = STATE.lock().unwrap();
    s.input.clear();
    s.output.clear();
    if len == 0 || len > MAX_INPUT || s.input.try_reserve_exact(len).is_err() {
        return std::ptr::null_mut();
    }
    s.input.resize(len, 0);
    s.input.as_mut_ptr()
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_open() -> u32 {
    let mut s = STATE.lock().unwrap();
    s.output.clear();
    s.world = None;
    let input = std::mem::take(&mut s.input);
    match RuntimeWorld::open(&input) {
        Ok(world) => {
            s.world = Some(world);
            0
        }
        Err(e) => e as u32,
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_plan(x: i64, z: i64, radius: u32) -> u32 {
    let mut s = STATE.lock().unwrap();
    s.input.clear();
    s.output.clear();
    let Some(world) = &s.world else {
        return RuntimeError::Closed as u32;
    };
    match world.window(x, z, radius) {
        Ok(requests) => {
            s.output = request_bytes(&requests);
            0
        }
        Err(e) => e as u32,
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_tile(cx: i64, cz: i64, epoch: u32, layer: u32) -> u32 {
    let mut s = STATE.lock().unwrap();
    s.output.clear();
    let input = std::mem::take(&mut s.input);
    let Some(world) = &s.world else {
        return RuntimeError::Closed as u32;
    };
    let Some(hash) = input.get(..32) else {
        return RuntimeError::Input as u32;
    };
    match world.verify_tile(
        ChunkKey { cx, cz },
        epoch,
        layer,
        hash.try_into().unwrap(),
        &input[32..],
    ) {
        Ok(()) => 0,
        Err(e) => e as u32,
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_parcel() -> u32 {
    let mut s = STATE.lock().unwrap();
    s.output.clear();
    let input = std::mem::take(&mut s.input);
    let Some(world) = &s.world else {
        return RuntimeError::Closed as u32;
    };
    let Some(hash) = input.get(..32) else {
        return RuntimeError::Input as u32;
    };
    match world.parcel_chunks(hash.try_into().unwrap(), &input[32..]) {
        Ok(requests) => {
            s.output = request_bytes(&requests);
            0
        }
        Err(e) => e as u32,
    }
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_output_ptr() -> *const u8 {
    STATE.lock().unwrap().output.as_ptr()
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_output_len() -> usize {
    STATE.lock().unwrap().output.len()
}

#[unsafe(no_mangle)]
pub extern "C" fn strata_stream_close() {
    let mut s = STATE.lock().unwrap();
    s.world = None;
    s.input = Vec::new();
    s.output = Vec::new();
}
