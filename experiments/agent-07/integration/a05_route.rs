// Compile against actual A05 source checkout, not a local building substitute.
use strata_a05_panel::{fixtures, generate, Point};
use strata_a07_controller::{Controller, Input, World, V};

fn point(p: Point) -> V {
    V(f64::from(p[0]) / 100., f64::from(p[2]) / 100., f64::from(p[1]) / 100.)
}

fn main() {
    let site = fixtures()[0].clone();
    let plan = generate(site.clone()).expect("A05 generate");
    let boxes: Vec<_> = plan.colliders().iter()
        .map(|c| (point(c.bounds.min), point(c.bounds.max))).collect();
    let mesh = plan.mesh();
    assert_eq!(mesh.components.len(), boxes.len());
    let world = World::from_local_boxes(&boxes).expect("A05 bounds");
    let outside = format!("{}/outside", site.parcel);
    let apartment = format!("{}/section/0/floor/1/left-front", site.parcel);

    let mut player = Controller::spawn(&world, point(plan.nodes[&outside])).expect("A05 spawn");
    println!("phase,waypoint,tick,x,y,z,target_x,target_y,target_z");
    for (from, to) in [(&outside, &apartment), (&apartment, &outside)] {
        let path = plan.route(from, to).expect("A05 portal graph");
        let points = plan.route_points(&path).expect("A05 portal points");
        for (i, raw) in points.into_iter().enumerate() {
            let goal = point(raw);
            let mut arrived = false;
            for _ in 0..1800 {
                let p = player.position();
                let dx = goal.0 - p.0;
                let dz = goal.2 - p.2;
                let distance = dx.hypot(dz);
                println!("{},{},{},{:.5},{:.5},{:.5},{:.5},{:.5},{:.5}", to, i, player.ticks(), p.0, p.1, p.2, goal.0, goal.1, goal.2);
                if distance < 0.08 && (p.1 - goal.1).abs() < 0.34 && player.grounded() {
                    arrived = true;
                    break;
                }
                let scale = (distance / 0.04).max(1.);
                let input = Input { x: dx / scale / 0.04, z: dz / scale / 0.04, ..Input::default() };
                assert!(player.tick(&world, input), "simulation recovery failure");
                assert_eq!(player.recovery_count(), 0, "route recovered instead of walking");
                let q = player.position();
                assert!((q.0-p.0).hypot(q.1-p.1).hypot(q.2-p.2) <= 0.55, "discontinuous route");
            }
            assert!(arrived, "blocked at {to} waypoint {i}: {:?} -> {:?}", player.position(), goal);
        }
        let p = player.position();
        assert!((p.1 - point(plan.nodes[to]).1).abs() < 0.05, "wrong target floor");
    }
}
