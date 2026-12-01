use std::io::{self, BufRead};
use strata_a07_controller::{Controller, Input, World, V};

fn report(label: &str, c: &Controller) {
    let V(x, y, z) = c.position();
    println!(
        "{},{},{:.5},{:.5},{:.5},{},{}",
        label,
        c.ticks(),
        x,
        y,
        z,
        c.grounded(),
        c.crouched()
    );
}
fn main() {
    let w = World::fixture();
    let mut c = Controller::spawn(&w, V(-6., 1., 0.)).expect("fixture spawn");
    println!("phase,tick,x_m,y_m,z_m,grounded,crouched");
    report("spawn", &c);
    if std::env::args().any(|a| a == "--trace") {
        for (label, n, input) in [
            (
                "door_stairs_ramp",
                200,
                Input {
                    x: 1.,
                    ..Input::default()
                },
            ),
            (
                "ceiling_block",
                60,
                Input {
                    x: 1.,
                    ..Input::default()
                },
            ),
            (
                "crouch_tunnel",
                100,
                Input {
                    x: 1.,
                    crouch: true,
                    ..Input::default()
                },
            ),
            ("stand", 1, Input::default()),
        ] {
            for _ in 0..n {
                assert!(c.tick(&w, input));
                report(label, &c);
            }
        }
        return;
    }
    eprintln!("Commands: w/s +/-X, a/d +/-Z, c crouch, l climb, j descend, f sprint, k jump; combine letters. Each line = 15 ticks. b blur, r recover, q quit.");
    for line in io::stdin().lock().lines() {
        let line = line.expect("stdin");
        let s = line.trim();
        if s == "q" {
            break;
        }
        if s == "r" {
            assert!(c.recover(&w));
        } else if s == "b" {
            assert!(c.advance(&w, 250_000_000, Input::default(), false));
        } else {
            let axis = |p, n| {
                if s.contains(p) {
                    1.
                } else if s.contains(n) {
                    -1.
                } else {
                    0.
                }
            };
            let input = Input {
                x: axis('w', 's'),
                z: axis('d', 'a'),
                climb: axis('l', 'j'),
                sprint: s.contains('f'),
                crouch: s.contains('c'),
                jump: s.contains('k'),
            };
            for _ in 0..15 {
                assert!(c.tick(&w, input));
            }
        }
        report("interactive", &c);
    }
}
