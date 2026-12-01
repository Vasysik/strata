const SEED: u32 = 0x5a17a202;
#[no_mangle]
pub extern "C" fn world_hash(x: i32, z: i32, s: i32) -> u32 {
    let mut h = (x as u32).wrapping_mul(0x1f123bb5)
        ^ (z as u32).wrapping_mul(0x5f356495)
        ^ SEED
        ^ (s as u32).wrapping_mul(0x9e3779b9);
    h = (h ^ (h >> 16)).wrapping_mul(0x7feb352d);
    h = (h ^ (h >> 15)).wrapping_mul(0x846ca68b);
    h ^ (h >> 16)
}
fn rand(x: i32, z: i32, s: i32) -> f64 {
    world_hash(x, z, s) as f64 / 4294967296.0
}
fn mix(a: f64, b: f64, t: f64) -> f64 {
    a + (b - a) * t
}
fn noise(x: f64, z: f64, scale: f64, s: i32) -> f64 {
    let (x, z) = (x / scale, z / scale);
    let (a, b) = (x.floor() as i32, z.floor() as i32);
    let (u, v) = (x - a as f64, z - b as f64);
    let (u, v) = (u * u * (3.0 - 2.0 * u), v * v * (3.0 - 2.0 * v));
    mix(
        mix(rand(a, b, s), rand(a + 1, b, s), u),
        mix(rand(a, b + 1, s), rand(a + 1, b + 1, s), u),
        v,
    )
}
fn natural(x: f64, z: f64) -> f64 {
    (noise(x, z, 245.0, 1) - 0.5) * 39.0
        + (noise(x, z, 76.0, 2) - 0.5) * 12.0
        + (noise(x, z, 23.0, 3) - 0.5) * 2.5
}
#[no_mangle]
pub extern "C" fn urban_density(x: f64, z: f64) -> f64 {
    let (gx, gz) = ((x / 576.0).floor() as i32, (z / 576.0).floor() as i32);
    let mut best: f64 = 0.0;
    for i in -1..=1 {
        for j in -1..=1 {
            let (a, b) = (gx + i, gz + j);
            let (mut cx, mut cz) = (
                a as f64 * 576.0 + rand(a, b, 13) * 190.0 + 160.0,
                b as f64 * 576.0 + rand(a, b, 14) * 190.0 + 160.0,
            );
            if a == 0 && b == 0 {
                cx = 0.0;
                cz = 0.0;
            }
            let d = (x - cx).hypot(z - cz);
            best = best.max(1.0 - d / (225.0 + rand(a, b, 15) * 100.0));
        }
    }
    best.max(0.0)
}
#[no_mangle]
pub extern "C" fn ground_height(x: f64, z: f64) -> f64 {
    let h = natural(x, z);
    let u = urban_density(x, z);
    if u < 0.13 {
        return h;
    }
    let (ix, iz) = ((x / 48.0).floor(), (z / 48.0).floor());
    let base = (natural(ix * 48.0 + 24.0, iz * 48.0 + 24.0) / 2.0 + 0.5).floor() * 2.0;
    let (a, b) = (x.rem_euclid(48.0), z.rem_euclid(48.0));
    let d = a.min(48.0 - a).min(b).min(48.0 - b);
    mix(
        h,
        base,
        ((d - 5.0) / 10.0).clamp(0.0, 1.0) * ((u - 0.13) * 5.0).clamp(0.0, 0.92),
    )
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn deterministic() {
        assert_eq!(world_hash(-24, 17, 7), world_hash(-24, 17, 7));
        assert_ne!(world_hash(-24, 17, 7), world_hash(-24, 17, 8));
    }
    #[test]
    fn finite() {
        for x in -8..8 {
            for z in -8..8 {
                let x = x as f64 * 96.0;
                let z = z as f64 * 96.0;
                assert!(ground_height(x, z).is_finite());
                assert!((0.0..=1.0).contains(&urban_density(x, z)));
            }
        }
    }
}
