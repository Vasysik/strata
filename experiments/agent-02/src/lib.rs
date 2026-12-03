//! Experimental render-only geometry. No canonical world generation.
use std::{cell::RefCell, collections::BTreeMap, sync::OnceLock};

pub mod c1;
mod external;

type V = [f32; 3];
pub const STRIDE: usize = 7; // xyz, normal xyz, gray albedo
const MAX_FLOATS: usize = 2_000_000;
const SKY: f32 = 0.53;

#[derive(Clone, Copy)]
struct Block {
    x: f32,
    z: f32,
    bays: u32,
    floors: u32,
}
const ESTATE: [Block; 5] = [
    Block {
        x: -40.,
        z: -16.,
        bays: 9,
        floors: 5,
    },
    Block {
        x: 8.,
        z: -16.,
        bays: 8,
        floors: 9,
    },
    Block {
        x: -40.,
        z: -46.,
        bays: 10,
        floors: 5,
    },
    Block {
        x: 8.,
        z: -48.,
        bays: 8,
        floors: 9,
    },
    Block {
        x: -14.,
        z: -78.,
        bays: 9,
        floors: 7,
    },
];

fn sub(a: V, b: V) -> V {
    [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
}
fn cross(a: V, b: V) -> V {
    [
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ]
}
fn dot(a: V, b: V) -> f32 {
    a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
}
fn unit(a: V) -> V {
    let n = dot(a, a).sqrt();
    if n > 0. {
        [a[0] / n, a[1] / n, a[2] / n]
    } else {
        [0., 1., 0.]
    }
}
fn tri(out: &mut Vec<f32>, a: V, b: V, c: V, normal: V, gray: f32) {
    for p in [a, b, c] {
        out.extend_from_slice(&[p[0], p[1], p[2], normal[0], normal[1], normal[2], gray]);
    }
}
fn quad(out: &mut Vec<f32>, a: V, b: V, c: V, d: V, gray: f32) {
    tri(out, a, b, c, unit(cross(sub(b, a), sub(c, a))), gray);
    tri(out, a, c, d, unit(cross(sub(c, a), sub(d, a))), gray);
}
fn cuboid(out: &mut Vec<f32>, lo: V, hi: V, gray: f32) {
    let [x, y, z] = lo;
    let [a, b, c] = hi;
    quad(out, [x, y, z], [x, b, z], [a, b, z], [a, y, z], gray);
    quad(out, [x, y, c], [a, y, c], [a, b, c], [x, b, c], gray);
    quad(out, [x, y, z], [x, y, c], [x, b, c], [x, b, z], gray);
    quad(out, [a, y, z], [a, b, z], [a, b, c], [a, y, c], gray);
    quad(out, [x, b, z], [x, b, c], [a, b, c], [a, b, z], gray);
    quad(out, [x, y, z], [a, y, z], [a, y, c], [x, y, c], gray);
}
fn height(x: f32, z: f32) -> f32 {
    // Smooth transition to the engineered (flat) test district.
    let edge = ((x.abs() - 53.).max(z.abs() - 95.) / 45.).clamp(0., 1.);
    edge * (3.4 * (x * 0.047).sin() + 5.2 * (z * 0.031).cos() + 2.0 * ((x + z) * 0.064).sin())
}
fn building(out: &mut Vec<f32>, b: Block) {
    let w = b.bays as f32 * 3.2;
    let h = b.floors as f32 * 3.0;
    let d = 10.4;
    cuboid(out, [b.x, -0.5, b.z], [b.x + w, 0.65, b.z + d], 0.38);
    cuboid(out, [b.x, 0.65, b.z], [b.x + w, h + 0.65, b.z + d], 0.59);
    cuboid(
        out,
        [b.x - 0.18, h + 0.65, b.z - 0.18],
        [b.x + w + 0.18, h + 1.05, b.z + d + 0.18],
        0.40,
    );
    cuboid(
        out,
        [b.x + w * 0.42, h + 1.05, b.z + 3.4],
        [b.x + w * 0.58, h + 2.9, b.z + 7.0],
        0.45,
    );
    for floor in 0..b.floors {
        let y = 0.65 + floor as f32 * 3.0;
        for bay in 0..b.bays {
            let x = b.x + bay as f32 * 3.2;
            let glass = if (bay + floor * 3) % 11 == 0 {
                0.26
            } else {
                0.13
            };
            for (za, zb) in [(b.z - 0.09, b.z - 0.015), (b.z + d + 0.015, b.z + d + 0.09)] {
                cuboid(
                    out,
                    [x + 0.65, y + 0.85, za],
                    [x + 2.55, y + 2.35, zb],
                    0.31,
                );
                cuboid(
                    out,
                    [x + 0.80, y + 1.0, za - 0.015],
                    [x + 2.40, y + 2.20, zb + 0.015],
                    glass,
                );
                cuboid(
                    out,
                    [x + 1.55, y + 1.0, za - 0.03],
                    [x + 1.65, y + 2.20, zb + 0.03],
                    0.48,
                );
            }
            // Physical balcony slabs and parapets, not texture-only windows.
            if floor > 0 && bay % 3 == 1 {
                cuboid(
                    out,
                    [x + 0.3, y + 0.45, b.z + d],
                    [x + 2.9, y + 0.65, b.z + d + 1.4],
                    0.44,
                );
                cuboid(
                    out,
                    [x + 0.3, y + 0.65, b.z + d + 1.25],
                    [x + 2.9, y + 1.45, b.z + d + 1.4],
                    0.39,
                );
            }
        }
        // Floor seams on two longitudinal facades.
        cuboid(out, [b.x, y, b.z - 0.045], [b.x + w, y + 0.045, b.z], 0.39);
        cuboid(
            out,
            [b.x, y, b.z + d],
            [b.x + w, y + 0.045, b.z + d + 0.045],
            0.39,
        );
    }
    for bay in 1..b.bays {
        let x = b.x + bay as f32 * 3.2;
        cuboid(
            out,
            [x - 0.025, 0.65, b.z - 0.03],
            [x + 0.025, h + 0.65, b.z],
            0.43,
        );
        cuboid(
            out,
            [x - 0.025, 0.65, b.z + d],
            [x + 0.025, h + 0.65, b.z + d + 0.03],
            0.43,
        );
    }
    // Entry canopy; door is a facade panel, not a traversable portal.
    let x = b.x + w * 0.5;
    cuboid(
        out,
        [x - 0.85, 0.65, b.z + d + 0.02],
        [x + 0.85, 2.95, b.z + d + 0.08],
        0.19,
    );
    cuboid(
        out,
        [x - 1.6, 3.0, b.z + d],
        [x + 1.6, 3.22, b.z + d + 1.8],
        0.44,
    );
}
fn fixture() -> Vec<f32> {
    let mut out = Vec::new();
    let limits = c1::Limits {
        horizontal: 1_000_000_000_000,
        vertical: 10_000_000,
    };
    // Authored test heights only, deliberately not A03 canonical data.
    for x in -2..2i64 {
        for z in -2..2i64 {
            let origin = [x * c1::CHUNK_CM, 0, z * c1::CHUNK_CM];
            let heights = std::array::from_fn(|i| {
                let px = origin[0] as f32 * 0.01 + (i % 11) as f32 * 10.;
                let pz = origin[2] as f32 * 0.01 + (i / 11) as f32 * 10.;
                (height(px, pz) * 100.).round() as i64
            });
            let tile = c1::TerrainTile {
                chunk: [x, z],
                epoch: 1,
                layer: 1,
                origin,
                step_cm: 1000,
                heights,
                material: c1::MaterialId::Concrete,
            };
            // Sentinel IDs only inside the synthetic fixture. They are NOT C1 hashes.
            let batch = tile.mesh([1; 32], [2; 32], 1, limits).unwrap();
            out.extend(batch.to_gpu([1; 32], limits, [0; 3]).unwrap());
        }
    }
    // Road and sidewalks occupy the flat fixture, separated from terrain depth.
    cuboid(&mut out, [-5., 0.015, -94.], [5., 0.09, 36.], 0.25);
    for x in [-7., 5.] {
        cuboid(&mut out, [x, 0.02, -94.], [x + 2., 0.22, 36.], 0.48);
    }
    cuboid(&mut out, [-53., 0.015, -30.], [47., 0.09, -24.], 0.27);
    for b in ESTATE {
        building(&mut out, b);
    }
    assert!(valid_mesh(&out));
    out
}
fn valid_mesh(v: &[f32]) -> bool {
    !v.is_empty()
        && v.len() <= MAX_FLOATS
        && v.chunks_exact(STRIDE * 3).remainder().is_empty()
        && v.chunks_exact(STRIDE).all(|a| {
            a.iter().all(|n| n.is_finite())
                && (dot([a[3], a[4], a[5]], [a[3], a[4], a[5]]) - 1.).abs() < 0.001
                && (0.0..=1.0).contains(&a[6])
        })
}
// Finite render fixture grouped by triangle centroid into 100m bins. AABB
// uses all actual triangle vertices, including cross-bin geometry. Production
// producer batches will replace this grouping (no canonical clipping here).
struct Scene {
    vertices: Vec<f32>,
    ranges: Vec<f32>,
}
static MESH: OnceLock<Scene> = OnceLock::new();
thread_local! { static MATRIX: RefCell<[f32;16]>=const { RefCell::new([0.;16]) }; }

fn scene() -> &'static Scene {
    MESH.get_or_init(|| {
        let mesh = fixture();
        let mut chunks: BTreeMap<(i32, i32), Vec<f32>> = BTreeMap::new();
        for t in mesh.chunks_exact(21) {
            let x = ((t[0] + t[7] + t[14]) / 300.).floor() as i32;
            let z = ((t[2] + t[9] + t[16]) / 300.).floor() as i32;
            chunks.entry((x, z)).or_default().extend_from_slice(t);
        }
        let mut scene = Scene {
            vertices: Vec::with_capacity(mesh.len()),
            ranges: Vec::with_capacity(chunks.len() * 10),
        };
        for ((x, z), mut vertices) in chunks {
            let ox = x as f32 * 100.;
            let oz = z as f32 * 100.;
            let mut min = [f32::INFINITY; 3];
            let mut max = [f32::NEG_INFINITY; 3];
            for v in vertices.chunks_exact_mut(STRIDE) {
                v[0] -= ox;
                v[2] -= oz;
                for i in 0..3 {
                    min[i] = min[i].min(v[i]);
                    max[i] = max[i].max(v[i]);
                }
            }
            scene.ranges.extend_from_slice(&[
                (scene.vertices.len() / STRIDE) as f32,
                (vertices.len() / STRIDE) as f32,
                ox,
                oz,
                min[0],
                min[1],
                min[2],
                max[0],
                max[1],
                max[2],
            ]);
            scene.vertices.extend(vertices);
        }
        scene
    })
}
#[no_mangle]
pub extern "C" fn mesh_ptr() -> *const f32 {
    scene().vertices.as_ptr()
}
#[no_mangle]
pub extern "C" fn mesh_len() -> usize {
    scene().vertices.len()
}
#[no_mangle]
pub extern "C" fn chunk_count() -> usize {
    scene().ranges.len() / 10
}
#[no_mangle]
pub extern "C" fn chunk_ranges_ptr() -> *const f32 {
    scene().ranges.as_ptr()
}
#[no_mangle]
pub extern "C" fn sky_gray() -> f32 {
    SKY
}

fn mul(a: [f32; 16], b: [f32; 16]) -> [f32; 16] {
    let mut r = [0.; 16];
    for c in 0..4 {
        for row in 0..4 {
            for k in 0..4 {
                r[c * 4 + row] += a[k * 4 + row] * b[c * 4 + k];
            }
        }
    }
    r
}
fn matrix(eye: V, target: V, aspect: f32) -> [f32; 16] {
    matrix_far(eye, target, aspect, 260.)
}
fn matrix_far(eye: V, target: V, aspect: f32, far: f32) -> [f32; 16] {
    let back = unit(sub(eye, target));
    let right = unit(cross([0., 1., 0.], back));
    let up = cross(back, right);
    let view = [
        right[0],
        up[0],
        back[0],
        0.,
        right[1],
        up[1],
        back[1],
        0.,
        right[2],
        up[2],
        back[2],
        0.,
        -dot(right, eye),
        -dot(up, eye),
        -dot(back, eye),
        1.,
    ];
    let near = 0.2;
    let f = 1. / (60_f32.to_radians() / 2.).tan();
    let proj = [
        f / aspect,
        0.,
        0.,
        0.,
        0.,
        f,
        0.,
        0.,
        0.,
        0.,
        (far + near) / (near - far),
        -1.,
        0.,
        0.,
        2. * far * near / (near - far),
        0.,
    ];
    mul(proj, view)
}
/// Reference route: 30-second continuous orbit around the district, elevated view.
#[no_mangle]
pub extern "C" fn camera_ptr(t: f32, aspect: f32) -> *const f32 {
    let t = if t.is_finite() { t } else { 0. };
    let aspect = if aspect.is_finite() && (0.5..=4.).contains(&aspect) {
        aspect
    } else {
        16. / 9.
    };
    let angle = t.rem_euclid(30.) * std::f32::consts::TAU / 30.;
    let eye = [
        64. * angle.sin(),
        17. + 5. * angle.sin(),
        -27. + 79. * angle.cos(),
    ];
    MATRIX.with(|m| {
        *m.borrow_mut() = matrix(eye, [0., 9., -31.], aspect);
        m.borrow().as_ptr()
    })
}
/// Temporary render-only free camera, not A07 authoritative PlayerPose.
#[no_mangle]
pub extern "C" fn free_camera_ptr(
    x: f32,
    y: f32,
    z: f32,
    yaw: f32,
    pitch: f32,
    aspect: f32,
) -> *const f32 {
    if ![x, y, z, yaw, pitch, aspect].iter().all(|v| v.is_finite()) || !(0.5..=4.).contains(&aspect)
    {
        return camera_ptr(0., 16. / 9.);
    }
    let pitch = pitch.clamp(-1.5, 1.5);
    let eye = [x, y, z];
    let target = [
        x + yaw.sin() * pitch.cos(),
        y + pitch.sin(),
        z - yaw.cos() * pitch.cos(),
    ];
    MATRIX.with(|m| {
        *m.borrow_mut() = matrix(eye, target, aspect);
        m.borrow().as_ptr()
    })
}

/// Development visual horizon only. Same eye, yaw, pitch and near plane.
#[no_mangle]
pub extern "C" fn city_camera_ptr(yaw: f32, pitch: f32, aspect: f32) -> *const f32 {
    if ![yaw, pitch, aspect].iter().all(|v| v.is_finite()) || !(0.5..=4.).contains(&aspect) {
        return free_camera_ptr(0., 0., 0., 0., 0., 16. / 9.);
    }
    let pitch = pitch.clamp(-1.5, 1.5);
    let target = [
        yaw.sin() * pitch.cos(),
        pitch.sin(),
        -yaw.cos() * pitch.cos(),
    ];
    MATRIX.with(|m| {
        *m.borrow_mut() = matrix_far([0.; 3], target, aspect, 750.);
        m.borrow().as_ptr()
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    fn transform(m: [f32; 16], v: [f32; 4]) -> [f32; 4] {
        std::array::from_fn(|r| (0..4).map(|c| m[c * 4 + r] * v[c]).sum())
    }
    #[test]
    fn fixture_is_bounded_and_repeatable() {
        let a = fixture();
        assert!(valid_mesh(&a));
        assert_eq!(a, fixture());
        assert!(a.chunks_exact(STRIDE).any(|p| p[1] > 25.));
        assert!(a.chunks_exact(STRIDE).any(|p| p[1] < -1.));
    }
    #[test]
    fn normals_and_terrain_seams() {
        assert_eq!(height(0., 0.), 0.);
        for i in -35..35 {
            let x = (i * 4) as f32;
            assert_eq!(
                height(x + 4., -100.).to_bits(),
                height(((i + 1) * 4) as f32, -100.).to_bits()
            );
        }
        assert!(valid_mesh(&scene().vertices));
    }
    #[test]
    fn depth_is_monotonic_and_clips() {
        let m = matrix([0., 0., 0.], [0., 0., -1.], 1.);
        let depth = |z| {
            let p = transform(m, [0., 0., z, 1.]);
            p[2] / p[3]
        };
        assert!((depth(-0.2) + 1.).abs() < 0.0001);
        assert!(depth(-1.) < depth(-100.));
        assert!(depth(-0.1) < -1.);
        assert!(depth(-300.) > 1.);
    }
    #[test]
    fn city_horizon_keeps_near_plane_and_extends_depth() {
        let m = matrix_far([0.; 3], [0., 0., -1.], 1., 750.);
        let depth = |z| {
            let p = transform(m, [0., 0., z, 1.]);
            p[2] / p[3]
        };
        assert!((depth(-0.2) + 1.).abs() < 0.0001);
        assert!(depth(-260.) < depth(-700.));
        assert!(depth(-700.) < 1.);
        assert!(depth(-800.) > 1.);
    }

    #[test]
    fn invalid_mesh_rejected() {
        assert!(!valid_mesh(&[]));
        assert!(!valid_mesh(&[0.; 20]));
        let mut a = vec![0.; 21];
        assert!(!valid_mesh(&a));
        a[0] = f32::NAN;
        assert!(!valid_mesh(&a));
        assert!(!valid_mesh(&vec![0.; MAX_FLOATS + 1]));
    }
    #[test]
    fn route_inputs_are_finite() {
        for i in -90..90 {
            let p = camera_ptr(i as f32, 1.7);
            assert!(!p.is_null());
            MATRIX.with(|m| assert!(m.borrow().iter().all(|x| x.is_finite())));
        }
        camera_ptr(f32::NAN, 0.);
        MATRIX.with(|m| assert!(m.borrow().iter().all(|x| x.is_finite())));
    }
}
