//! Actual 004 execution harness. Inputs are the unmodified A05 scene and route.
use std::fmt::Write as _;
use std::{env, fs, path::Path};
use strata_a07_controller::{bridge, Input, V};

fn main() {
    let args: Vec<_> = env::args().collect();
    let data = fs::read(&args[1]).expect("actual AS07 bytes");
    let input = bridge::decode(&data).expect("actual AS07 decode");
    let anchor = input.frame.local(input.spawn, [0; 3]).unwrap();
    let mut scene = input.build().expect("actual full SceneInput::build");
    let p = scene.player().position();
    let delta =
        ((p.0 - anchor.0).powi(2) + (p.1 - anchor.1).powi(2) + (p.2 - anchor.2).powi(2)).sqrt();
    println!("full scene anchor={anchor:?} landed={p:?} displacement_m={delta:.12}");
    assert!(delta <= 0.5 && scene.player().grounded());
    assert_eq!(scene.player().ticks(), 0);
    assert_eq!(scene.player().recovery_count(), 0);
    // Preserve A05's stricter road start requirement as well.
    assert!((p.0 - anchor.0).hypot(p.2 - anchor.2) <= 0.1);
    assert!((p.1 - anchor.1).abs() <= 0.2);
    if args[2] == "spawn-only" {
        return;
    }
    let out = Path::new(&args[3]);
    fs::create_dir_all(out).unwrap();
    let raw = fs::read_to_string(&args[2]).unwrap();
    let mut trace = String::from("phase,waypoint,tick,x_m,y_m,z_m,target_x,target_y,target_z,material,recoveries,eye_x,eye_y,eye_z,grounded,global_x,global_y,global_z,stance\n");
    let mut status = String::new();
    let mut events = String::from("tick,kind,portal\n");
    let mut reached = 0;
    let mut previous_phase = "";
    let mut phase_count = 0;
    let mut failed = false;
    for row in raw.lines() {
        let v: Vec<_> = row.split(',').collect();
        let phase = v[0];
        let index: usize = v[1].parse().unwrap();
        let goal = V(
            v[2].parse::<i64>().unwrap() as f64 / 100.,
            v[3].parse::<i64>().unwrap() as f64 / 100.,
            v[4].parse::<i64>().unwrap() as f64 / 100.,
        );
        let strict = v[5] == "1";
        if phase != previous_phase {
            phase_count = 0;
            previous_phase = phase;
        }
        let mut ok = false;
        for _ in 0..1800 {
            let player = scene.player();
            let p = player.position();
            let eye = player.eye();
            let pose = scene.pose().expect("native pose");
            let tick = player.ticks();
            writeln!(
                trace,
                "{phase},{index},{tick},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{}",
                p.0,
                p.1,
                p.2,
                goal.0,
                goal.1,
                goal.2,
                scene.contact_material(),
                player.recovery_count(),
                eye.0,
                eye.1,
                eye.2,
                player.grounded(),
                pose.feet[0],
                pose.feet[1],
                pose.feet[2],
                pose.stance
            )
            .unwrap();
            let dx = goal.0 - p.0;
            let dz = goal.2 - p.2;
            let dist = dx.hypot(dz);
            let dy = (goal.1 - p.1).abs();
            if dist < 0.08 && dy < 0.34 && player.grounded() {
                ok = !strict || (dy < 0.05 && dist < 0.10);
                break;
            }
            let scale = dist.max(0.06);
            if !scene.advance(
                16_666_667,
                Input {
                    x: dx / scale,
                    z: dz / scale,
                    ..Input::default()
                },
                true,
                [0, 0],
                false,
            ) {
                break;
            }
            let after = scene.player();
            let q = after.position();
            if after.ticks() != tick + 1
                || after.recovery_count() != 0
                || (q.0 - p.0).hypot(q.2 - p.2) > 0.20
                || (q.1 - p.1).abs() > 0.40
                || scene.pose().is_none()
                || scene.dropped_events() != 0
            {
                break;
            }
            while let Some(event) = scene.next_event() {
                let id = event
                    .portal
                    .iter()
                    .map(|b| format!("{b:02x}"))
                    .collect::<Vec<_>>()
                    .join("");
                writeln!(events, "{},{},{}", event.tick, event.kind, id).unwrap();
            }
        }
        if !ok {
            writeln!(
                status,
                "{phase}: FAIL {phase_count} at waypoint {index}, tick {}",
                scene.player().ticks()
            )
            .unwrap();
            failed = true;
            break;
        }
        reached += 1;
        phase_count += 1;
        if strict {
            writeln!(
                status,
                "{phase}: PASS {phase_count}/{phase_count} at {:?}",
                scene.player().position()
            )
            .unwrap();
        }
    }
    fs::write(out.join("a07-trace.csv"), trace).unwrap();
    fs::write(out.join("route-status.txt"), &status).unwrap();
    fs::write(out.join("contact-events.csv"), events).unwrap();
    println!("{status}reached={reached}");
    assert!(!failed && reached == 544, "actual route did not finish");
}
