//! Local S1 WASM ABI. JS writes only into a Rust-owned staging allocation.
use crate::{
    bridge::{self, MAX_BYTES},
    c1::Error,
    scene::{Event, PreparedDistrict, Scene},
    Input,
};
use std::cell::RefCell;

struct State {
    upload: Vec<u8>,
    scene: Option<Scene>,
    event: Option<Event>,
    pending: Option<PreparedDistrict>,
}

thread_local! {
    static STATE: RefCell<State> = const { RefCell::new(State {
        upload: Vec::new(),
        scene: None,
        event: None,
        pending: None,
    }) };
}

fn code(error: Error) -> u32 {
    match error {
        Error::Bounds => 2,
        Error::SourceMismatch => 3,
        Error::UnsupportedShape => 4,
        Error::UnknownKind => 5,
        Error::ResourceLimit => 6,
        Error::InvalidId => 7,
    }
}

#[no_mangle]
pub extern "C" fn a07_scene_buffer(len: u32) -> *mut u8 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        s.upload.clear();
        let len = len as usize;
        if len == 0 || len > MAX_BYTES {
            return std::ptr::null_mut();
        }
        s.upload.resize(len, 0);
        s.upload.as_mut_ptr()
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_commit() -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        let bytes = std::mem::take(&mut s.upload);
        match bridge::decode(&bytes).and_then(|input| input.build()) {
            Ok(scene) => {
                s.scene = Some(scene);
                s.event = None;
                s.pending = None;
                0
            }
            Err(error) => code(error), // old scene survives rejected transaction
        }
    })
}

/// Separate v2 entry point: replace is never an implicit respawn.
#[no_mangle]
pub extern "C" fn a07_district_commit(replace: u32) -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        let bytes = std::mem::take(&mut s.upload);
        let input = match bridge::decode_district(&bytes) {
            Ok(input) => input,
            Err(error) => return code(error),
        };
        match replace {
            0 => match input.build() {
                Ok(scene) => {
                    s.scene = Some(scene);
                    s.event = None;
                    s.pending = None;
                    0
                }
                Err(error) => code(error),
            },
            1 if s.pending.is_some() => 6,
            1 => match s.scene.as_mut() {
                Some(scene) => scene.replace_district(input).err().map_or(0, code),
                None => 1,
            },
            _ => 2,
        }
    })
}

/// Stage against the actual A02 *inactive* GPU audit. Active scene is untouched.
#[no_mangle]
pub extern "C" fn a07_district_prepare() -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        let bytes = std::mem::take(&mut s.upload);
        if s.pending.is_some() {
            return 6;
        }
        let input = match bridge::decode_district(&bytes) {
            Ok(input) => input,
            Err(error) => return code(error),
        };
        let Some(scene) = &mut s.scene else {
            return 1;
        };
        match scene.prepare_district(input) {
            Ok(prepared) => {
                s.pending = Some(prepared);
                0
            }
            Err(error) => code(error),
        }
    })
}

/// Only for the output of the separate A01-linked development admission module.
#[no_mangle]
pub extern "C" fn a07_development_stage(mode: u32) -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        let bytes = std::mem::take(&mut s.upload);
        if s.pending.is_some() {
            return 6;
        }
        let (source, input) = match bridge::decode_development(&bytes) {
            Ok(value) => value,
            Err(error) => return code(error),
        };
        match mode {
            0 => match input.build_development(source) {
                Ok(scene) => {
                    s.scene = Some(scene);
                    s.event = None;
                    0
                }
                Err(error) => code(error),
            },
            1 => {
                let Some(scene) = &mut s.scene else {
                    return 1;
                };
                match scene.prepare_development(input, source) {
                    Ok(prepared) => {
                        s.pending = Some(prepared);
                        0
                    }
                    Err(error) => code(error),
                }
            }
            _ => 2,
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_district_prepared_revision() -> u32 {
    STATE.with(|state| {
        state
            .borrow()
            .pending
            .as_ref()
            .map_or(0, PreparedDistrict::revision)
    })
}

#[no_mangle]
pub extern "C" fn a07_district_validate_prepared(revision: u32) -> u32 {
    STATE.with(|state| {
        let s = state.borrow();
        let (Some(scene), Some(prepared)) = (&s.scene, &s.pending) else {
            return 1;
        };
        if prepared.revision() != revision {
            return 3;
        }
        scene.validate_district(prepared).err().map_or(0, code)
    })
}

#[no_mangle]
pub extern "C" fn a07_district_commit_prepared(revision: u32) -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        if s.pending.as_ref().map(PreparedDistrict::revision) != Some(revision) {
            return 3;
        }
        let prepared = s.pending.take().expect("checked revision");
        match s.scene.as_mut() {
            Some(scene) => scene.commit_district(prepared).err().map_or(0, code),
            None => 1,
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_district_abort(revision: u32) -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        if s.pending.as_ref().map(PreparedDistrict::revision) != Some(revision) {
            return 3;
        }
        s.pending = None;
        0
    })
}

#[no_mangle]
pub extern "C" fn a07_district_revision() -> u32 {
    STATE.with(|state| {
        state
            .borrow()
            .scene
            .as_ref()
            .and_then(Scene::district_revision)
            .unwrap_or(0)
    })
}

#[no_mangle]
pub extern "C" fn a07_district_blocked() -> u32 {
    STATE.with(|state| {
        u32::from(
            state
                .borrow()
                .scene
                .as_ref()
                .is_some_and(Scene::stream_blocked),
        )
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_advance(
    ns: u32,
    x: f64,
    z: f64,
    climb: f64,
    flags: u32,
    yaw: i32,
    pitch: i32,
) -> u32 {
    if flags & !31 != 0 || !x.is_finite() || !z.is_finite() || !climb.is_finite() {
        return 2;
    }
    let (Ok(yaw), Ok(pitch)) = (i16::try_from(yaw), i16::try_from(pitch)) else {
        return 2;
    };
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        let Some(scene) = &mut s.scene else {
            return 1;
        };
        let success = scene.advance(
            u64::from(ns),
            Input {
                x,
                z,
                climb,
                sprint: flags & 1 != 0,
                crouch: flags & 2 != 0,
                jump: flags & 4 != 0,
            },
            flags & 8 != 0,
            [yaw, pitch],
            flags & 16 != 0,
        );
        if success {
            0
        } else {
            2
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_read(field: u32) -> f64 {
    STATE.with(|state| {
        let s = state.borrow();
        let Some(scene) = &s.scene else {
            return f64::NAN;
        };
        let p = scene.player().position();
        match field {
            0 => p.0,
            1 => p.1,
            2 => p.2,
            3 => scene.player().eye().1,
            4 => f64::from(u8::from(scene.player().grounded())),
            5 => f64::from(u8::from(scene.pose().is_some())),
            6 => f64::from(scene.contact_material()),
            _ => f64::NAN,
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_i64(field: u32) -> i64 {
    STATE.with(|state| {
        let s = state.borrow();
        let Some(scene) = &s.scene else {
            return i64::MIN;
        };
        match field {
            0 => i64::try_from(scene.player().ticks()).unwrap_or(i64::MIN),
            1 => i64::try_from(scene.player().recovery_count()).unwrap_or(i64::MIN),
            2 => i64::try_from(scene.dropped_events()).unwrap_or(i64::MIN),
            3..=11 => {
                let Some(p) = scene.pose() else {
                    return i64::MIN;
                };
                match field {
                    3..=5 => p.feet[(field - 3) as usize],
                    6 => i64::from(p.yaw),
                    7 => i64::from(p.pitch),
                    8..=10 => i64::from(p.velocity[(field - 8) as usize]),
                    11 => i64::from(p.stance),
                    _ => i64::MIN,
                }
            }
            _ => i64::MIN,
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_recover() -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        let Some(scene) = &mut s.scene else {
            return 1;
        };
        if scene.recover() {
            0
        } else {
            2
        }
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_event_next() -> u32 {
    STATE.with(|state| {
        let mut s = state.borrow_mut();
        s.event = s.scene.as_mut().and_then(Scene::next_event);
        s.event.map_or(0, |event| u32::from(event.kind))
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_event_tick() -> i64 {
    STATE.with(|state| {
        state
            .borrow()
            .event
            .and_then(|event| i64::try_from(event.tick).ok())
            .unwrap_or(i64::MIN)
    })
}

#[no_mangle]
pub extern "C" fn a07_scene_event_id_word(index: u32) -> u32 {
    STATE.with(|state| {
        let s = state.borrow();
        let Some(event) = s.event else {
            return 0;
        };
        if index >= 8 {
            return 0;
        }
        let start = index as usize * 4;
        u32::from_le_bytes(event.portal[start..start + 4].try_into().unwrap())
    })
}
