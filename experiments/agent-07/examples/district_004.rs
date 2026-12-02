//! Actual 004 district-stream replay with exact producer packets and route.
use std::fmt::Write as _;
use std::{env, fs, path::Path};
use strata_a07_controller::{bridge, Input, V};

fn main() {
    let args: Vec<_> = env::args().collect();
    let packets = Path::new(&args[1]);
    let switches = fs::read_to_string(packets.join("switches.csv")).unwrap();
    let mut schedule = switches.lines().map(|line| {
        let (tick, name) = line.split_once(',').unwrap();
        (tick.parse::<u64>().unwrap(), packets.join(name))
    });
    let (tick, first) = schedule.next().unwrap();
    assert_eq!(tick, 0);
    let read = |path| bridge::decode_district(&fs::read(path).unwrap()).unwrap();
    let mut scene = read(first).build().unwrap();
    let mut next = schedule.next();
    let raw = fs::read_to_string(&args[2]).unwrap();
    let mut trace = String::from("phase,waypoint,tick,x_m,y_m,z_m,target_x,target_y,target_z,material,recoveries,eye_x,eye_y,eye_z,grounded,global_x,global_y,global_z,stance\n");
    let mut reached = 0;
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
        let mut ok = false;
        for _ in 0..1800 {
            let player = scene.player();
            let p = player.position();
            let eye = player.eye();
            let pose = scene.pose().unwrap();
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
            if next.as_ref().is_some_and(|(at, _)| *at == tick) {
                let (_, path) = next.take().unwrap();
                let prepared = scene.prepare_district(read(path)).unwrap();
                assert_eq!(scene.pose(), Some(pose));
                scene.validate_district(&prepared).unwrap();
                scene.commit_district(prepared).unwrap();
                assert_eq!(scene.pose(), Some(pose));
                assert_eq!(scene.player().eye(), eye);
                next = schedule.next();
            }
            let scale = dist.max(0.06);
            assert!(scene.advance(
                16_666_667,
                Input {
                    x: dx / scale,
                    z: dz / scale,
                    ..Input::default()
                },
                true,
                [0, 0],
                false
            ));
            assert!(!scene.stream_blocked());
            let player = scene.player();
            assert_eq!(player.ticks(), tick + 1);
            assert_eq!(player.recovery_count(), 0);
            assert_eq!(scene.dropped_events(), 0);
            while scene.next_event().is_some() {}
        }
        assert!(
            ok,
            "actual streamed native route blocked at {phase} {index}"
        );
        reached += 1;
    }
    assert!(next.is_none());
    assert_eq!(reached, 544);
    assert_eq!(scene.player().ticks(), 9328);
    fs::write(&args[3], trace).unwrap();
    println!(
        "Actual 004 native streamed route {reached}/544, ticks={}, zero recovery",
        scene.player().ticks()
    );
}
