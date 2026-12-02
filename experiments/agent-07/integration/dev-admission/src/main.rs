use std::fmt::Write as _;
use std::{env, fs, path::Path};
use strata_a07_controller::{bridge, Input};
use strata_a07_dev_admission::{packet, project};

fn main() {
    let args: Vec<_> = env::args().skip(1).collect();
    let dir = Path::new(&args[0]);
    let raw = fs::read_to_string(dir.join("schedule.tsv")).unwrap();
    let mut schedule = raw.lines().map(|line| {
        let (tick, name) = line.split_once('\t').unwrap();
        (tick.parse::<u64>().unwrap(), dir.join(name))
    });
    let (tick, first) = schedule.next().unwrap();
    assert_eq!(tick, 0);
    let request = fs::read(first).unwrap();
    let (source, input) = project(&request).unwrap();
    let origin = input.frame.origin;
    let projected = packet(&request).unwrap();
    assert_eq!(projected, fs::read(dir.join("initial.ad07")).unwrap());
    assert!(bridge::decode_district(&projected).is_err());
    let mut scene = input.build_development(source).unwrap();
    let mut next = schedule.next();
    let route = fs::read_to_string(&args[1]).unwrap();
    let mut rows = String::from(
        "phase,point,tick,x,y,z,eye,grounded,material,recoveries,global_x,global_y,global_z\n",
    );
    for (i, line) in route.lines().enumerate() {
        let fields: Vec<&str> = line.split('\t').collect();
        let phase = fields[0];
        let global: Vec<i64> = fields[1..4].iter().map(|x| x.parse().unwrap()).collect();
        let strict = fields[4] == "1";
        let goal: Vec<f64> = global
            .iter()
            .zip(origin)
            .map(|(x, o)| (x - o) as f64 / 100.)
            .collect();
        let mut done = false;
        for _ in 0..1800 {
            let p = scene.player().position();
            let tick = scene.player().ticks();
            let dx = goal[0] - p.0;
            let dz = goal[2] - p.2;
            let dist = dx.hypot(dz);
            let dy = (goal[1] - p.1).abs();
            if dist < 0.08 && dy < 0.34 && scene.player().grounded() {
                assert!(!strict || dy < 0.05);
                done = true;
                break;
            }
            if next.as_ref().is_some_and(|(t, _)| *t == tick) {
                let (_, path) = next.take().unwrap();
                let (s, input) = project(&fs::read(path).unwrap()).unwrap();
                let before = scene.pose();
                let prepared = scene.prepare_development(input, s).unwrap();
                assert_eq!(scene.pose(), before);
                scene.validate_district(&prepared).unwrap();
                scene.commit_district(prepared).unwrap();
                assert_eq!(scene.pose(), before);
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
            let player = scene.player();
            assert_eq!(player.ticks(), tick + 1);
            assert_eq!(player.recovery_count(), 0);
            assert_eq!(scene.dropped_events(), 0);
            assert!(!scene.stream_blocked());
            let pose = scene.pose().unwrap();
            let p = player.position();
            writeln!(
                rows,
                "{phase},{i},{},{},{},{},{},{},{},{},{},{},{}",
                player.ticks(),
                p.0,
                p.1,
                p.2,
                player.eye().1,
                player.grounded(),
                scene.contact_material(),
                player.recovery_count(),
                pose.feet[0],
                pose.feet[1],
                pose.feet[2]
            )
            .unwrap();
            while scene.next_event().is_some() {}
        }
        assert!(done, "actual city point {i}");
    }
    assert!(next.is_none());
    fs::write(&args[2], rows).unwrap();
    println!("Actual city native ticks: {}", scene.player().ticks());
}
