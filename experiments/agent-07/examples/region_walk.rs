// Independent native playback of the same axis/swap commands in binary input tape.
#[cfg(feature = "dev-region-walk")]
fn main() {
    use std::{env, fs};
    use strata_a07_controller::c1::region_walk::Walker;
    let a: Vec<_> = env::args().skip(1).collect();
    assert_eq!(a.len(), 3);
    let mut w = Walker::from_verified_packet(&fs::read(&a[0]).unwrap()).unwrap();
    let mut bytes = Vec::new();
    for &op in &fs::read(&a[1]).unwrap() {
        match op {
            0 => w.walk(1., 0.),
            1 => w.walk(-1., 0.),
            2 => w.walk(0., 1.),
            3 => w.walk(0., -1.),
            4..=6 => w.switch(op - 4),
            _ => panic!("op"),
        }
        .unwrap();
        for x in w.sample() {
            bytes.extend(x.to_le_bytes());
        }
    }
    fs::write(&a[2], bytes).unwrap();
}
#[cfg(not(feature = "dev-region-walk"))]
fn main() {
    eprintln!("enable --features dev-region-walk");
}
