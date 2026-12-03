use std::{env, fs, io::{BufRead, BufReader}, path::Path};
use serde_json::{json, Value};
use strata_a07_west_terrain_connector_v1::near::EnsembleStage;

fn main() {
    let directory = env::args().nth(1).expect("usage: replay-tape PACKET-DIR");
    let dir = Path::new(&directory);
    let tape = BufReader::new(fs::File::open(dir.join("controller-tape.ndjson")).expect("WASM movement tape"));
    let mut state = EnsembleStage::default();
    let mut samples = 0;
    let mut commands = 0;
    let mut tick_steps = 0;
    for (i, line) in tape.lines().enumerate() {
        let value: Value = serde_json::from_str(&line.unwrap()).expect("tape triple");
        let opcode = value[0].as_str().unwrap();
        let a = value[1].as_array().unwrap();
        let n = |j: usize| a[j].as_u64().unwrap();
        let f = |j: usize| a[j].as_f64().unwrap();
        let r = |j: usize| u32::try_from(n(j)).unwrap();
        let code = match opcode {
            "reset" => { state = EnsembleStage::default(); 0 },
            "prepare" => {
                let pin = a[0].as_str().unwrap();
                assert!(pin.len()==64 && pin.bytes().all(|x|x.is_ascii_hexdigit()));
                let bytes = fs::read(dir.join(format!("{pin}.bin"))).expect("actual source packet");
                u32::from(state.prepare(&bytes).is_err())
            }
            "validate" => u32::from(state.validate(r(0)).is_err()),
            "commit" => u32::from(state.commit(r(0)).is_err()),
            "seal" => u32::from(state.seal(r(0)).is_err()),
            "rollback" => u32::from(state.rollback(r(0)).is_err()),
            "abort" => u32::from(state.abort(r(0)).is_err()),
            "advance" => { tick_steps += 1; u32::from(state.advance(n(0), f(1), f(2), r(3)).is_err()) },
            "door_prepare" => state.door_prepare(r(0),r(1),r(2),r(3)),
            "pose" => {
                let expected = value[2].as_array().unwrap();
                assert_eq!(expected.len(), 28);
                for (k, r) in expected.iter().enumerate() {
                    let actual = state.read(k as u32);
                    assert!(r.as_f64().map_or(actual.is_nan(),|x|(actual-x).abs()<=1e-8),
                        "wasm/native drift at tape line {}, field {k}: {actual} vs {r}",i+1);
                }
                samples += 1;
                continue;
            }
            other => panic!("unrecognized tape opcode {other}"),
        };
        assert_eq!(u64::from(code),value[2].as_u64().unwrap(),"at tape line {} {opcode}",i+1);
        commands += 1;
    }
    assert!(samples>220 && tick_steps>15_000);
    println!("{}",json!({"status":"PASS","pose_samples":samples,"commands":commands,
        "advance_calls":tick_steps,"final_pose_fields":(0..28).map(|i|state.read(i)).collect::<Vec<_>>()}));
}
