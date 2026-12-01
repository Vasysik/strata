//! Staged bridge: canonical codecs and pose producer belong to A01/A07/A09.
use std::sync::Mutex;
use strata_a07_controller::c1::PoseSample;
use strata_a09_signed_log::{decode_manifest, SignedEvent};
use strata_core::{Hash, Manifest};
use strata_math::Vec3;
use strata_world::records::PlayerPose;

pub fn encode_sample(
    manifest: &Manifest,
    author: Hash,
    session: [u8; 16],
    seq: u64,
    sample: PoseSample,
) -> Option<Vec<u8>> {
    PlayerPose {
        author,
        session,
        seq,
        tick: sample.tick,
        feet: Vec3 {
            x: sample.feet[0],
            y: sample.feet[1],
            z: sample.feet[2],
        },
        yaw: sample.yaw,
        pitch: sample.pitch,
        velocity: (sample.velocity[0], sample.velocity[1], sample.velocity[2]),
        stance: sample.stance,
        flags: 0,
    }
    .encode(manifest)
    .ok()
}

fn event_id(manifest: &Manifest, bytes: &[u8]) -> Option<Hash> {
    // A09 currently pins an earlier A01 Git revision. Decode the same canonical
    // bytes through its exported Manifest API; never cast between crate versions.
    let a09 = decode_manifest(&manifest.encode()).ok()?;
    if a09.world_id().bytes() != manifest.world_id().bytes() {
        return None;
    }
    let event = SignedEvent::decode(bytes, &a09).ok()?;
    // A09 validates signed frame and region. Bind the validated frame to our world.
    if bytes.get(8..40)? != manifest.world_id().bytes().as_slice() {
        return None;
    }
    Some(event.id())
}

// Single-threaded WASM glue: fixed-size mailbox, no heap pointer lifetime across calls.
// Host writes input only between synchronous calls and copies output immediately.
static INPUT: Mutex<[u8; 2048]> = Mutex::new([0; 2048]);
static OUTPUT: Mutex<[u8; 256]> = Mutex::new([0; 256]);

#[no_mangle]
pub extern "C" fn a08_input_ptr() -> *mut u8 {
    INPUT.lock().unwrap().as_mut_ptr()
}
#[no_mangle]
pub extern "C" fn a08_output_ptr() -> *const u8 {
    OUTPUT.lock().unwrap().as_ptr()
}
fn output(bytes: &[u8]) -> u32 {
    let mut out = OUTPUT.lock().unwrap();
    out[..bytes.len()].copy_from_slice(bytes);
    bytes.len() as u32
}
#[no_mangle]
pub extern "C" fn a08_world_id() -> u32 {
    let input = INPUT.lock().unwrap();
    Manifest::decode(&input[..160])
        .map(|m| output(&m.world_id().bytes()))
        .unwrap_or(0)
}
#[no_mangle]
pub extern "C" fn a08_validate_pose() -> u32 {
    let input = INPUT.lock().unwrap();
    let Ok(m) = Manifest::decode(&input[..160]) else {
        return 0;
    };
    u32::from(PlayerPose::decode(&input[160..301], &m).is_ok())
}
#[no_mangle]
pub extern "C" fn a08_verify_event(len: u32) -> u32 {
    if !(232..=1512).contains(&len) {
        return 0;
    }
    let input = INPUT.lock().unwrap();
    let Ok(m) = Manifest::decode(&input[..160]) else {
        return 0;
    };
    event_id(&m, &input[160..160 + len as usize])
        .map(|id| output(&id))
        .unwrap_or(0)
}
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub extern "C" fn a08_encode_pose(
    seq: u64,
    tick: u64,
    x: i64,
    y: i64,
    z: i64,
    yaw: i32,
    pitch: i32,
    vx: i32,
    vy: i32,
    vz: i32,
    stance: u32,
) -> u32 {
    let input = INPUT.lock().unwrap();
    let Ok(m) = Manifest::decode(&input[..160]) else {
        return 0;
    };
    let (Ok(yaw), Ok(pitch), Ok(stance)) =
        (i16::try_from(yaw), i16::try_from(pitch), u8::try_from(stance))
    else {
        return 0;
    };
    let sample = PoseSample {
        tick,
        feet: [x, y, z],
        yaw,
        pitch,
        velocity: [vx, vy, vz],
        stance,
    };
    encode_sample(
        &m,
        input[160..192].try_into().unwrap(),
        input[192..208].try_into().unwrap(),
        seq,
        sample,
    )
    .map(|bytes| output(&bytes))
    .unwrap_or(0)
}

#[cfg(test)]
mod tests {
    use super::*;
    use strata_a07_controller::{c1, Controller, V, World};

    #[test]
    fn actual_a07_pose_to_a01_record() {
        let path = std::env::var("A08_MANIFEST_HEX").expect("staged manifest");
        let text = std::fs::read_to_string(path).unwrap();
        let text = text.trim();
        let bytes: Vec<_> = (0..text.len())
            .step_by(2)
            .map(|i| u8::from_str_radix(&text[i..i + 2], 16).unwrap())
            .collect();
        let manifest = Manifest::decode(&bytes).unwrap();
        // Diagnostic controller fixture only; not a claim about S1 geometry.
        let world =
            World::from_local_boxes(&[(V(-20., -2., -20.), V(20., 0., 20.))]).unwrap();
        let player = Controller::spawn(&world, V(0., 0., 0.)).unwrap();
        let frame = c1::Frame {
            origin: [0; 3],
            horizontal_limit: manifest.genesis().l,
            vertical_limit: manifest.genesis().v,
        };
        let sample = c1::pose(frame, &player, player.position(), 1, 0, 0).unwrap();
        let bytes = encode_sample(&manifest, [7; 32], [8; 16], 0, sample).unwrap();
        assert_eq!(bytes.len(), 141);
        let pose = PlayerPose::decode(&bytes, &manifest).unwrap();
        assert_eq!(pose.tick, sample.tick);
        assert_eq!(pose.feet.x, sample.feet[0]);
        assert_eq!(pose.feet.y, sample.feet[1]);
        assert_eq!(pose.feet.z, sample.feet[2]);
        if let Ok(path) = std::env::var("A08_POSE_JSON") {
            std::fs::write(
                path,
                format!(
                    "{{\"tick\":{},\"feet\":{:?},\"yaw\":{},\"pitch\":{},\"velocity\":{:?},\"stance\":{}}}",
                    sample.tick, sample.feet, sample.yaw, sample.pitch, sample.velocity, sample.stance
                ),
            )
            .unwrap();
        }
        let event = std::fs::read(std::env::var("A08_EVENT_FILE").unwrap()).unwrap();
        assert_eq!(event_id(&manifest, &event).unwrap().len(), 32);
        let mut corrupt = event;
        let last = corrupt.len() - 1;
        corrupt[last] ^= 1;
        assert!(event_id(&manifest, &corrupt).is_none());
    }
}
