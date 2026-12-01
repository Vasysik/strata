//! Experimental A03: integer terrain and bounded macro drainage.
//! Not the canonical generator. No external dependencies.

use std::cmp::Reverse;
use std::collections::{BinaryHeap, VecDeque};

pub mod atlas;
pub mod c1;

pub const REGION_STEPS: usize = 16;
pub const REGIONS_PER_MACRO: i32 = 16;
pub const MACRO_STEPS: usize = REGION_STEPS * REGIONS_PER_MACRO as usize;
pub const SIDE: usize = MACRO_STEPS + 1;
pub const STEP_CM: i64 = 25_000;
pub const MAX_MACRO: i32 = 4096;
const RIVER_THRESHOLD: u32 = 300;
const NONE: usize = usize::MAX;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Error {
    MacroOutsideDomain,
    RegionOutsideMacro,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Water {
    Land,
    Ocean,
    Lake,
    River,
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Sample {
    // Global lattice coordinates; multiply by STEP_CM for world centimeters.
    pub x: i64,
    pub y: i64,
    pub natural_cm: i32,
    pub slope_permille: u16,
    pub temperature: u16,
    pub moisture: u16,
    pub rock: u16,
    pub soil: u16,
    pub minerals: u16,
    pub rainfall: u32,
    pub drainage_cm: i32,
    pub discharge: u32,
    pub downstream: Option<(i64, i64)>,
    pub outlet: (i64, i64),
    pub water: Water,
    pub flood_risk: u16,
    pub suitability: u16,
}

// Local prototype PRNG, not A01's canonical world-ID/stage-keyed contract.
fn mix(mut v: u64) -> u64 {
    v ^= v >> 30;
    v = v.wrapping_mul(0xbf58476d1ce4e5b9);
    v ^= v >> 27;
    v = v.wrapping_mul(0x94d049bb133111eb);
    v ^ (v >> 31)
}

fn lattice(seed: u64, x: i64, y: i64, stage: u64) -> i64 {
    let v = mix(seed ^ mix(x as u64) ^ mix((y as u64).rotate_left(27)) ^ mix(stage));
    (v % 2001) as i64 - 1000
}

fn fade(t: i64) -> i64 {
    t * t * (3000 - 2 * t) / 1_000_000
}

fn lerp(a: i64, b: i64, t: i64) -> i64 {
    a + ((b - a) * t).div_euclid(1000)
}

fn field(
    sample: &impl Fn(i64, i64, i64, u64) -> i64,
    x: i64,
    y: i64,
    scale: i64,
    stage: u64,
) -> i64 {
    let ix = x.div_euclid(scale);
    let iy = y.div_euclid(scale);
    let tx = fade(x.rem_euclid(scale) * 1000 / scale);
    let ty = fade(y.rem_euclid(scale) * 1000 / scale);
    let a = lerp(
        sample(ix, iy, scale, stage),
        sample(ix + 1, iy, scale, stage),
        tx,
    );
    let b = lerp(
        sample(ix, iy + 1, scale, stage),
        sample(ix + 1, iy + 1, scale, stage),
        tx,
    );
    lerp(a, b, ty)
}

fn elevation(sample: &impl Fn(i64, i64, i64, u64) -> i64, x: i64, y: i64) -> i32 {
    let continent = field(sample, x, y, 512, 1);
    let uplift = field(sample, x, y, 128, 2).max(0);
    let ridge = 1000 - field(sample, x, y, 64, 3).abs();
    let rolling = field(sample, x, y, 24, 4);
    let detail = field(sample, x, y, 6, 5);
    // Centimeters. Large-scale coast/uplift plus coherent shorter variation.
    (continent * 70 + uplift * ridge / 1000 * 100 + rolling * 13 + detail * 3 + 10_000) as i32
}

// Pairwise conservative talus relaxation. Each edge transfers the same
// amount out of the higher sample and into the lower one, capped at 2 m.
fn transfer(a: i32, b: i32) -> i32 {
    let diff = a - b;
    diff.signum() * ((diff.abs() - 3_000).max(0) / 8).min(200)
}

fn eroded(base: &[i32], n: usize, i: usize) -> i32 {
    let h = base[i];
    h - neighbors(i, n)
        .into_iter()
        .flatten()
        .map(|j| transfer(h, base[j]))
        .sum::<i32>()
}

fn score(v: i64) -> u16 {
    v.clamp(0, 1000) as u16
}

fn neighbors(i: usize, n: usize) -> [Option<usize>; 4] {
    let column = i % n;
    [
        (column > 0).then(|| i - 1),
        (column + 1 < n).then(|| i + 1),
        (i >= n).then(|| i - n),
        (i / n + 1 < n).then(|| i + n),
    ]
}

fn boundary(i: usize, n: usize) -> bool {
    let column = i % n;
    column == 0 || column == n - 1 || i / n == 0 || i / n == n - 1
}

fn coastal_ocean(h: &[i32], n: usize) -> Vec<bool> {
    let mut ocean = vec![false; h.len()];
    let mut q = VecDeque::new();
    for i in 0..h.len() {
        if boundary(i, n) && h[i] <= 0 {
            ocean[i] = true;
            q.push_back(i);
        }
    }
    while let Some(i) = q.pop_front() {
        for j in neighbors(i, n).into_iter().flatten() {
            if h[j] <= 0 && !ocean[j] {
                ocean[j] = true;
                q.push_back(j);
            }
        }
    }
    ocean
}

struct Drainage {
    filled: Vec<i32>,
    parent: Vec<usize>,
    outlet: Vec<usize>,
    flow: Vec<u32>,
    order: Vec<usize>,
}

// Priority flood: all ocean nodes and macro perimeter samples are terminal
// outlets. Equal fill levels resolve by canonical row-major index.
// A parent is always popped before its child, including flat spill paths.
fn drain(h: &[i32], rain: &[u32], ocean: &[bool], n: usize) -> Drainage {
    let len = h.len();
    let mut filled = vec![0; len];
    let mut parent = vec![NONE; len];
    let mut outlet = vec![NONE; len];
    let mut seen = vec![false; len];
    let mut heap = BinaryHeap::new();
    let mut order = Vec::with_capacity(len);
    for i in 0..len {
        if boundary(i, n) || ocean[i] {
            filled[i] = if ocean[i] { 0 } else { h[i] };
            outlet[i] = i;
            seen[i] = true;
            heap.push(Reverse((filled[i], i)));
        }
    }
    while let Some(Reverse((level, i))) = heap.pop() {
        order.push(i);
        for j in neighbors(i, n).into_iter().flatten() {
            if !seen[j] {
                seen[j] = true;
                filled[j] = level.max(h[j]);
                parent[j] = i;
                outlet[j] = outlet[i];
                heap.push(Reverse((filled[j], j)));
            }
        }
    }
    let mut flow = rain.to_vec();
    for &i in order.iter().rev() {
        if parent[i] != NONE {
            let p = parent[i];
            flow[p] += flow[i];
        }
    }
    Drainage {
        filled,
        parent,
        outlet,
        flow,
        order,
    }
}

// The same generator is used by the legacy macro and the multi-macro basin.
// Callers supply a bounded stage sampler; canonical C1 callers use A01.
fn generate_samples(
    sample: &impl Fn(i64, i64, i64, u64) -> i64,
    ox: i64,
    oy: i64,
    n: usize,
) -> Vec<Sample> {
    let len = n * n;
    let coord = |i: usize| (ox + (i % n) as i64, oy + (i / n) as i64);
    // Two global halo samples: one for erosion, one for post-erosion slope.
    let halo = n + 4;
    let base: Vec<_> = (0..halo * halo)
        .map(|i| {
            let x = ox + (i % halo) as i64 - 2;
            let z = oy + (i / halo) as i64 - 2;
            elevation(sample, x, z)
        })
        .collect();
    let mut h = Vec::with_capacity(len);
    let mut slopes = Vec::with_capacity(len);
    let mut rain = Vec::with_capacity(len);
    for i in 0..len {
        let (x, y) = coord(i);
        let center = (i / n + 2) * halo + i % n + 2;
        let height = eroded(&base, halo, center);
        h.push(height);
        let dz = neighbors(center, halo)
            .into_iter()
            .flatten()
            .map(|j| (height - eroded(&base, halo, j)).abs())
            .max()
            .unwrap_or(0);
        slopes.push((i64::from(dz) * 1000 / STEP_CM) as u16);
        let moisture = score(500 + field(sample, x, y, 160, 6) / 2);
        rain.push(1 + u32::from(moisture) * 15 / 1000);
    }
    let ocean = coastal_ocean(&h, n);
    let d = drain(&h, &rain, &ocean, n);
    debug_assert_eq!(d.order.len(), len);
    let mut samples = Vec::with_capacity(len);
    for i in 0..len {
        let (x, y) = coord(i);
        let z = h[i];
        let slope = slopes[i];
        let moisture = score(500 + field(sample, x, y, 160, 6) / 2);
        let temperature =
            score(650 + field(sample, x, y, 256, 7) / 4 - i64::from(z.max(0)) / 500);
        let rock = score(500 + field(sample, x, y, 96, 8) / 2);
        let minerals = score(500 + field(sample, x, y, 48, 9) / 3 + i64::from(rock) / 5 - 100);
        let soil =
            score(700 + i64::from(moisture) / 4 - i64::from(rock) / 3 - i64::from(slope));
        let water = if ocean[i] {
            Water::Ocean
        } else if d.filled[i] > z {
            Water::Lake
        } else if d.flow[i] >= RIVER_THRESHOLD {
            Water::River
        } else {
            Water::Land
        };
        let wet_neighbor = neighbors(i, n)
            .into_iter()
            .flatten()
            .any(|j| ocean[j] || d.filled[j] > h[j] || d.flow[j] >= RIVER_THRESHOLD);
        let risk = if water != Water::Land {
            1000
        } else if wet_neighbor {
            score(700 - i64::from(slope))
        } else {
            score(200 - i64::from(slope) / 2 - i64::from(z.max(0)) / 1000)
        };
        let suitability = if water != Water::Land {
            0
        } else {
            score(
                400 + i64::from(soil) / 2
                    + i64::from(minerals) / 6
                    + if wet_neighbor { 150 } else { 0 }
                    - i64::from(slope) * 2
                    - i64::from(risk) / 2,
            )
        };
        samples.push(Sample {
            x,
            y,
            natural_cm: z,
            slope_permille: slope,
            temperature,
            moisture,
            rock,
            soil,
            minerals,
            rainfall: rain[i],
            drainage_cm: d.filled[i],
            discharge: d.flow[i],
            downstream: (d.parent[i] != NONE).then(|| coord(d.parent[i])),
            outlet: coord(d.outlet[i]),
            water,
            flood_risk: risk,
            suitability,
        });
    }
    samples
}

#[derive(Debug)]
pub struct MacroTerrain {
    pub seed: u64,
    pub mx: i32,
    pub my: i32,
    samples: Vec<Sample>,
}

impl MacroTerrain {
    pub fn generate(seed: u64, mx: i32, my: i32) -> Result<Self, Error> {
        if !(-MAX_MACRO..=MAX_MACRO).contains(&mx) || !(-MAX_MACRO..=MAX_MACRO).contains(&my) {
            return Err(Error::MacroOutsideDomain);
        }
        let ox = i64::from(mx) * MACRO_STEPS as i64;
        let oy = i64::from(my) * MACRO_STEPS as i64;
        let samples = generate_samples(&|x, y, _, stage| lattice(seed, x, y, stage), ox, oy, SIDE);
        Ok(Self {
            seed,
            mx,
            my,
            samples,
        })
    }

    pub fn samples(&self) -> &[Sample] {
        &self.samples
    }

    pub fn at(&self, x: usize, y: usize) -> Option<&Sample> {
        if x < SIDE && y < SIDE {
            self.samples.get(y * SIDE + x)
        } else {
            None
        }
    }

    // Global region indices, Euclidean negative division. Includes east/south
    // sample edges, which are identical for adjacent regions in this macro.
    pub fn region(&self, rx: i32, ry: i32) -> Result<Vec<Sample>, Error> {
        if rx.div_euclid(REGIONS_PER_MACRO) != self.mx
            || ry.div_euclid(REGIONS_PER_MACRO) != self.my
        {
            return Err(Error::RegionOutsideMacro);
        }
        let x = rx.rem_euclid(REGIONS_PER_MACRO) as usize * REGION_STEPS;
        let y = ry.rem_euclid(REGIONS_PER_MACRO) as usize * REGION_STEPS;
        let mut out = Vec::with_capacity((REGION_STEPS + 1).pow(2));
        for j in y..=y + REGION_STEPS {
            out.extend_from_slice(&self.samples[j * SIDE + x..=j * SIDE + x + REGION_STEPS]);
        }
        Ok(out)
    }

    // Lower bound for retained heap storage, not peak RSS or allocator overhead.
    pub fn retained_sample_bytes(&self) -> usize {
        self.samples.capacity() * std::mem::size_of::<Sample>()
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn adjacent_regions_and_order() {
        let s = REGION_STEPS + 1;
        for seed in [0, 1, 42, u64::MAX] {
            let m = MacroTerrain::generate(seed, -1, 0).unwrap();
            let a = m.region(-9, 7).unwrap();
            let b = m.region(-8, 7).unwrap();
            let c = m.region(-9, 8).unwrap();
            for j in 0..s {
                assert_eq!(a[j * s + s - 1], b[j * s]);
                assert_eq!(a[(s - 1) * s + j], c[j]);
            }
            let m2 = MacroTerrain::generate(seed, -1, 0).unwrap();
            assert_eq!(m2.region(-8, 7).unwrap(), b);
            assert_eq!(m2.region(-9, 8).unwrap(), c);
            assert_eq!(m2.region(-9, 7).unwrap(), a);
        }
    }

    #[test]
    fn macro_geometry_edge_and_negative_coordinates() {
        let a = MacroTerrain::generate(42, -1, -1).unwrap();
        let b = MacroTerrain::generate(42, 0, -1).unwrap();
        for j in 0..SIDE {
            let l = a.at(MACRO_STEPS, j).unwrap();
            let r = b.at(0, j).unwrap();
            assert_eq!(
                (l.x, l.y, l.natural_cm, l.slope_permille, l.rock, l.moisture),
                (r.x, r.y, r.natural_cm, r.slope_permille, r.rock, r.moisture)
            );
        }
        assert_eq!(a.region(-16, -16).unwrap()[0].x, -256);
        assert!(a.region(0, -1).is_err());
        assert!(a.at(SIDE, 0).is_none());
        assert!(a.at(usize::MAX, usize::MAX).is_none());
        assert!(MacroTerrain::generate(0, i32::MIN, 0).is_err());
        assert!(MacroTerrain::generate(0, 0, MAX_MACRO + 1).is_err());
    }

    #[test]
    fn mass_conservation_and_routes() {
        for (seed, mx, my) in [
            (0, 0, 0),
            (42, -1, 0),
            (99, 2, -3),
            (u64::MAX, MAX_MACRO, -MAX_MACRO),
        ] {
            let m = MacroTerrain::generate(seed, mx, my).unwrap();
            let a = m.samples();
            let mut input = 0u64;
            let mut output = 0u64;
            let mut incoming = vec![0u32; a.len()];
            let origin = (a[0].x, a[0].y);
            let idx = |(x, y): (i64, i64)| {
                assert!((origin.0..=origin.0 + MACRO_STEPS as i64).contains(&x));
                assert!((origin.1..=origin.1 + MACRO_STEPS as i64).contains(&y));
                (y - origin.1) as usize * SIDE + (x - origin.0) as usize
            };
            for (i, v) in a.iter().enumerate() {
                assert!((-100_000..=250_000).contains(&v.natural_cm));
                assert!(v.drainage_cm >= v.natural_cm);
                assert!((1..=16).contains(&v.rainfall));
                assert!((v.rainfall..=16 * a.len() as u32).contains(&v.discharge));
                for val in [
                    v.moisture,
                    v.temperature,
                    v.rock,
                    v.soil,
                    v.minerals,
                    v.flood_risk,
                    v.suitability,
                ] {
                    assert!(val <= 1000);
                }
                input += u64::from(v.rainfall);
                let out = &a[idx(v.outlet)];
                assert!(out.downstream.is_none());
                if let Some(p) = v.downstream {
                    let j = idx(p);
                    assert_eq!((v.x - p.0).abs() + (v.y - p.1).abs(), 1);
                    assert!(a[j].drainage_cm <= v.drainage_cm);
                    assert!(a[j].discharge > v.discharge); // strictly increasing => no cycles
                    assert_eq!(a[j].outlet, v.outlet);
                    incoming[j] += v.discharge;
                } else {
                    assert!(boundary(i, SIDE) || v.water == Water::Ocean);
                    output += u64::from(v.discharge);
                }
            }
            for (i, v) in a.iter().enumerate() {
                assert_eq!(v.discharge, v.rainfall + incoming[i]);
            }
            assert_eq!(input, output);
        }
    }

    #[test]
    fn depression_spill_and_ocean_fixture() {
        let mut h = vec![10; 25];
        h[12] = -3;
        let ocean = coastal_ocean(&h, 5);
        assert!(!ocean[12]);
        let d = drain(&h, &[1; 25], &ocean, 5);
        assert_eq!(d.filled[12], 10);
        let mut i = 12;
        let mut count = 0;
        while d.parent[i] != NONE {
            i = d.parent[i];
            count += 1;
            assert!(count < 25);
        }
        assert!(boundary(i, 5));
        assert_eq!(i, d.outlet[12]);
        h[2] = -1;
        h[7] = -1;
        assert!(coastal_ocean(&h, 5)[12]);
    }

    #[test]
    fn thermal_transfer_conserves_closed_fixture() {
        let base = [0, 0, 0, 0, 20_000, 0, 0, 0, 0];
        let result: Vec<_> = (0..9).map(|i| eroded(&base, 3, i)).collect();
        assert_eq!(base.iter().sum::<i32>(), result.iter().sum::<i32>());
        assert_eq!(result[4], 19_200);
        assert_eq!(result[1], 200);
        assert_eq!(transfer(100, 0), 0);
        assert_eq!(transfer(0, 20_000), -200);
    }

    #[test]
    fn seed_changes_field() {
        let a = MacroTerrain::generate(42, 0, 0).unwrap();
        let b = MacroTerrain::generate(43, 0, 0).unwrap();
        assert_ne!(a.samples(), b.samples());
    }
}
