//! Candidate-only natural terrain and bounded hydrology. No C1 schema changes.
use std::cmp::Reverse;
use std::collections::{BTreeMap, BTreeSet, BinaryHeap, VecDeque};
use strata_core::{domain_hash, Hash};

mod water;
pub use water::{Channel, Ground, WaterGeometry, WaterVertex};

pub const REGION_SIDE: usize = 41;
pub const STEP_CM: i64 = 10_000;
pub const HORIZON: usize = 64;
const LIMIT: i64 = 99_000_000;
const LAKE_RADIUS: usize = 24;
const NONE: usize = usize::MAX;
const DIRS: [(i64, i64); 6] = [(-1, 0), (0, -1), (1, -1), (1, 0), (0, 1), (-1, 1)];
pub type Point = (i64, i64);

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Error {
    Bounds,
    Invalid,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Cell {
    pub height_cm: i32,
    pub water_cm: Option<i32>,
    pub flow: u32,
    pub slope: u16,
    pub moisture: u16,
    pub flood_risk: u16,
    pub suitability: u16,
    pub rain: u16,
    pub channel_width_cm: u16,
    pub soil: u16,
    pub resource: u16,
    pub downstream: (i8, i8),
    // 0 land, 1 below sea level (model boundary), 2 stream, 3 river,
    // 4 bounded lake, 255 hydrology not evaluated (far map).
    pub kind: u8,
    // bit0 upstream extends beyond H; bit1 depression/terminal unresolved;
    // bit2 sea connectivity assumed; bit3 lake spill not routed;
    // bit4 far sample, hydrology absent.
    pub flags: u8,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Lake {
    pub sink: Point,
    pub level_cm: i32,
    pub wet: BTreeSet<Point>,
    /// Minimax path to lower ground; not an admitted downstream flow edge.
    pub spill_path: Vec<Point>,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MapTile {
    pub context: Hash,
    pub level: u8,
    pub origin: Point,
    pub stride: i64,
    pub cells: Vec<Cell>,
    pub lakes: Vec<Lake>,
}

struct Sampler {
    context: Hash,
    cache: BTreeMap<(i64, i64, i64, u8), i64>,
}
impl Sampler {
    fn new(context: Hash) -> Self {
        Self {
            context,
            cache: BTreeMap::new(),
        }
    }
    fn value(&mut self, x: i64, z: i64, scale: i64, stage: u8) -> i64 {
        let k = (x, z, scale, stage);
        if let Some(&v) = self.cache.get(&k) {
            return v;
        }
        let mut b = [0u8; 57];
        b[..32].copy_from_slice(&self.context);
        b[32..40].copy_from_slice(&x.to_le_bytes());
        b[40..48].copy_from_slice(&z.to_le_bytes());
        b[48..56].copy_from_slice(&scale.to_le_bytes());
        b[56] = stage;
        let h = domain_hash(b"STRATA/a03-nature-field/dev1", &b);
        let v = (u64::from_le_bytes(h[..8].try_into().unwrap()) % 2001) as i64 - 1000;
        self.cache.insert(k, v);
        v
    }
    fn field(&mut self, x: i64, z: i64, scale: i64, stage: u8) -> i64 {
        let fade = |v: i64| v * v * (3000 - 2 * v) / 1_000_000;
        let lerp = |a: i64, b: i64, t: i64| a + ((b - a) * t).div_euclid(1000);
        let a = x.div_euclid(scale);
        let b = z.div_euclid(scale);
        let u = fade(x.rem_euclid(scale) * 1000 / scale);
        let v = fade(z.rem_euclid(scale) * 1000 / scale);
        let p = self.value(a, b, scale, stage);
        let q = self.value(a + 1, b, scale, stage);
        let r = self.value(a, b + 1, scale, stage);
        let s = self.value(a + 1, b + 1, scale, stage);
        lerp(lerp(p, q, u), lerp(r, s, u), v)
    }
    fn raw(&mut self, (x, z): Point) -> i32 {
        let continent = self.field(x, z, 1024, 1);
        let uplift = self.field(x, z, 256, 2).max(0);
        let ridge = 1000 - self.field(x, z, 96, 3).abs();
        let rolling = self.field(x, z, 32, 4);
        let detail = self.field(x, z, 8, 5);
        let fine = self.field(x, z, 3, 6);
        (continent * 105
            + uplift * ridge / 1000 * 140
            + rolling * 22
            + detail * 6
            + fine * 2
            + 18_000) as i32
    }
    fn height(&mut self, p: Point) -> i32 {
        let h = self.raw(p);
        h - DIRS
            .iter()
            .map(|&(x, z)| {
                let d = h - self.raw((p.0 + x, p.1 + z));
                d.signum() * ((d.abs() - 2000).max(0) / 8).min(200)
            })
            .sum::<i32>()
    }
    fn climate(&mut self, (x, z): Point) -> (u16, u16, u16) {
        let moisture = (500 + self.field(x, z, 160, 7) / 2).clamp(0, 1000) as u16;
        let rock = (500 + self.field(x, z, 96, 8) / 2).clamp(0, 1000) as u16;
        let ore =
            (500 + self.field(x, z, 48, 9) / 3 + i64::from(rock) / 5 - 100).clamp(0, 1000) as u16;
        (moisture, rock, ore)
    }
}
fn valid(p: Point, margin: i64) -> bool {
    p.0.unsigned_abs() <= (LIMIT - margin) as u64 && p.1.unsigned_abs() <= (LIMIT - margin) as u64
}
fn add(a: Point, b: Point) -> Point {
    (a.0 + b.0, a.1 + b.1)
}
fn score(v: i64) -> u16 {
    v.clamp(0, 1000) as u16
}

struct Grid {
    origin: Point,
    side: usize,
    h: Vec<i32>,
    parent: Vec<usize>,
}
impl Grid {
    fn new(s: &mut Sampler, origin: Point, side: usize) -> Self {
        // Global 1-cell erosion halo, pairwise conservative transfer.
        let stride = side + 2;
        let raw: Vec<_> = (0..stride * stride)
            .map(|i| {
                s.raw((
                    origin.0 + (i % stride) as i64 - 1,
                    origin.1 + (i / stride) as i64 - 1,
                ))
            })
            .collect();
        let mut h = Vec::with_capacity(side * side);
        for i in 0..side * side {
            let at = (i / side + 1) * stride + i % side + 1;
            let y = raw[at];
            let flux = DIRS
                .iter()
                .map(|&(dx, dz)| {
                    let j = (at as i64 + dz * stride as i64 + dx) as usize;
                    let d = y - raw[j];
                    d.signum() * ((d.abs() - 2000).max(0) / 8).min(200)
                })
                .sum::<i32>();
            h.push(y - flux);
        }
        let mut g = Self {
            origin,
            side,
            h,
            parent: vec![NONE; side * side],
        };
        for i in 0..g.h.len() {
            if g.edge(i) || g.h[i] <= 0 {
                continue;
            }
            let mut best: Option<(i64, i64, Point, usize)> = None;
            for j in g.neighbors(i) {
                let drop = i64::from(g.h[i] - g.h[j]);
                if drop <= 0 {
                    continue;
                }
                let p = g.point(j);
                let q = g.point(i);
                let run2 = (p.0 - q.0).pow(2) + (p.1 - q.1).pow(2);
                // Compare exact squared grades; tie by global coordinate.
                let replace = best.is_none_or(|(d, r, old, _)| {
                    drop * drop * r > d * d * run2 || (drop * drop * r == d * d * run2 && p < old)
                });
                if replace {
                    best = Some((drop, run2, p, j));
                }
            }
            if let Some((_, _, _, j)) = best {
                g.parent[i] = j;
            }
        }
        g
    }
    fn point(&self, i: usize) -> Point {
        (
            self.origin.0 + (i % self.side) as i64,
            self.origin.1 + (i / self.side) as i64,
        )
    }
    fn index(&self, p: Point) -> Option<usize> {
        let (x, z) = (p.0 - self.origin.0, p.1 - self.origin.1);
        (x >= 0 && z >= 0 && x < self.side as i64 && z < self.side as i64)
            .then(|| z as usize * self.side + x as usize)
    }
    fn edge(&self, i: usize) -> bool {
        i % self.side == 0
            || i % self.side == self.side - 1
            || i / self.side == 0
            || i / self.side == self.side - 1
    }
    fn neighbors(&self, i: usize) -> impl Iterator<Item = usize> + '_ {
        let p = self.point(i);
        DIRS.into_iter().filter_map(move |d| self.index(add(p, d)))
    }
    fn slope(&self, i: usize) -> u16 {
        self.neighbors(i)
            .map(|j| {
                let p = self.point(j);
                let q = self.point(i);
                let d = i64::from((self.h[j] - self.h[i]).abs());
                let run = if p.0 != q.0 && p.1 != q.1 {
                    14_142
                } else {
                    STEP_CM
                };
                ((d * 1000 + run - 1) / run).min(65_535) as u16
            })
            .max()
            .unwrap_or(0)
    }
    fn terminal(&self, mut i: usize) -> Option<usize> {
        for _ in 0..=HORIZON {
            let j = self.parent[i];
            if j == NONE {
                return (!self.edge(i)).then_some(i);
            }
            i = j;
        }
        None
    }
}
fn lake(s: &mut Sampler, sink: Point) -> Option<Lake> {
    let r = LAKE_RADIUS as i64;
    let g = Grid::new(s, (sink.0 - r, sink.1 - r), 2 * LAKE_RADIUS + 1);
    let center = g.index(sink)?;
    if g.h[center] <= 0 || g.parent[center] != NONE {
        return None;
    }
    let mut seen = vec![false; g.h.len()];
    let mut prev = vec![NONE; g.h.len()];
    let mut heap = BinaryHeap::new();
    seen[center] = true;
    heap.push(Reverse((g.h[center], center)));
    let (level, target) = loop {
        let Reverse((y, i)) = heap.pop()?;
        // A lower unobserved saddle may exist beyond this search.
        if g.edge(i) {
            return None;
        }
        if g.h[i] < g.h[center] {
            break (y, i);
        }
        for j in g.neighbors(i) {
            if !seen[j] {
                seen[j] = true;
                prev[j] = i;
                heap.push(Reverse((y.max(g.h[j]), j)));
            }
        }
    };
    if level <= g.h[center] {
        return None;
    }
    let mut wet = BTreeSet::new();
    let mut q = VecDeque::from([center]);
    wet.insert(sink);
    while let Some(i) = q.pop_front() {
        // All inundated vertices must drain to this exact sink.
        if g.edge(i) || g.terminal(i) != Some(center) {
            return None;
        }
        for j in g.neighbors(i) {
            if g.h[j] < level && wet.insert(g.point(j)) {
                q.push_back(j);
            }
        }
    }
    let mut path = vec![g.point(target)];
    let mut i = target;
    while i != center {
        i = prev[i];
        if i == NONE {
            return None;
        }
        path.push(g.point(i));
    }
    path.reverse();
    Some(Lake {
        sink,
        level_cm: level,
        wet,
        spill_path: path,
    })
}

pub struct Nature {
    context: Hash,
}
impl Nature {
    pub fn new(seed: Hash) -> Self {
        Self {
            context: domain_hash(b"STRATA/a03-nature-dev/v1", &seed),
        }
    }
    pub fn context(&self) -> Hash {
        self.context
    }
    /// Exact piecewise triangular surface in integer cm, including negatives.
    pub fn height_cm(&self, x: i64, z: i64) -> Result<i32, Error> {
        let mut s = Sampler::new(self.context);
        Self::surface(&mut s, x, z)
    }
    fn surface(s: &mut Sampler, x: i64, z: i64) -> Result<i32, Error> {
        let p = (x.div_euclid(STEP_CM), z.div_euclid(STEP_CM));
        if !valid(p, 4) {
            return Err(Error::Bounds);
        }
        let u = x.rem_euclid(STEP_CM);
        let v = z.rem_euclid(STEP_CM);
        let a = i64::from(s.height(p));
        let b = i64::from(s.height(add(p, (1, 0))));
        let c = i64::from(s.height(add(p, (0, 1))));
        let d = i64::from(s.height(add(p, (1, 1))));
        let h = if u + v <= STEP_CM {
            a * (STEP_CM - u - v) + b * u + c * v
        } else {
            b * (STEP_CM - v) + c * (STEP_CM - u) + d * (u + v - STEP_CM)
        };
        Ok(h.div_euclid(STEP_CM) as i32)
    }
    pub fn chunk_heights(&self, cx: i64, cz: i64) -> Result<[i32; 121], Error> {
        let x = cx.checked_mul(STEP_CM).ok_or(Error::Bounds)?;
        let z = cz.checked_mul(STEP_CM).ok_or(Error::Bounds)?;
        if !valid((cx, cz), 4) {
            return Err(Error::Bounds);
        }
        let mut s = Sampler::new(self.context);
        let mut out = [0; 121];
        for (i, h) in out.iter_mut().enumerate() {
            *h = Self::surface(
                &mut s,
                x + (i % 11) as i64 * 1000,
                z + (i / 11) as i64 * 1000,
            )?;
        }
        Ok(out)
    }
    /// Level 0: exact finite-horizon regional hydrology, 4km. Level1/2:
    /// direct globally aligned 400m/1600m relief samples, not water inference.
    pub fn map(&self, rx: i32, rz: i32, level: u8) -> Result<MapTile, Error> {
        let stride = match level {
            0 => 1,
            1 => 4,
            2 => 16,
            _ => return Err(Error::Bounds),
        };
        let origin = (i64::from(rx) * 40 * stride, i64::from(rz) * 40 * stride);
        if !valid(origin, 256) || !valid(add(origin, (40 * stride, 40 * stride)), 256) {
            return Err(Error::Bounds);
        }
        let mut s = Sampler::new(self.context);
        let mut cells = Vec::with_capacity(REGION_SIDE * REGION_SIDE);
        let mut lakes = BTreeMap::<Point, Option<Lake>>::new();
        if level != 0 {
            for i in 0..REGION_SIDE * REGION_SIDE {
                let p = add(
                    origin,
                    (
                        (i % REGION_SIDE) as i64 * stride,
                        (i / REGION_SIDE) as i64 * stride,
                    ),
                );
                let (moisture, rock, ore) = s.climate(p);
                cells.push(Cell {
                    height_cm: s.height(p),
                    water_cm: None,
                    flow: 0,
                    slope: 0,
                    moisture,
                    flood_risk: 0,
                    suitability: 0,
                    rain: 1 + moisture * 15 / 1000,
                    channel_width_cm: 0,
                    soil: if rock >= 650 { 1 } else { 2 },
                    resource: if ore >= 650 {
                        2
                    } else if rock >= 600 {
                        1
                    } else {
                        0
                    },
                    downstream: (0, 0),
                    kind: 255,
                    flags: 16,
                });
            }
        } else {
            // H+1 arrivals determine truncation; extra halo supports each
            // parent, including neighboring cells used for flood risk.
            let margin = HORIZON + 3;
            let g = Grid::new(
                &mut s,
                add(origin, (-(margin as i64), -(margin as i64))),
                REGION_SIDE + 2 * margin,
            );
            let climate: Vec<_> = (0..g.h.len()).map(|i| s.climate(g.point(i))).collect();
            let rain: Vec<u32> = climate
                .iter()
                .map(|&(m, _, _)| 1 + u32::from(m) * 15 / 1000)
                .collect();
            let mut flow = rain.clone();
            let mut front = rain.clone();
            let mut next = vec![0u32; rain.len()];
            let mut truncated = vec![false; rain.len()];
            for step in 1..=HORIZON + 1 {
                next.fill(0);
                let mut absorbed = 0u64;
                for (i, &amount) in front.iter().enumerate() {
                    if g.parent[i] == NONE {
                        absorbed += u64::from(amount);
                    } else {
                        next[g.parent[i]] += amount;
                    }
                }
                if front.iter().map(|&v| u64::from(v)).sum::<u64>()
                    != absorbed + next.iter().map(|&v| u64::from(v)).sum::<u64>()
                {
                    return Err(Error::Invalid);
                }
                if step <= HORIZON {
                    for (a, &b) in flow.iter_mut().zip(&next) {
                        *a += b;
                    }
                } else {
                    for (a, &b) in truncated.iter_mut().zip(&next) {
                        *a = b != 0;
                    }
                }
                std::mem::swap(&mut front, &mut next);
            }
            for i in 0..REGION_SIDE * REGION_SIDE {
                let p = add(origin, ((i % REGION_SIDE) as i64, (i / REGION_SIDE) as i64));
                let j = g.index(p).ok_or(Error::Bounds)?;
                let (moisture, rock, ore) = climate[j];
                let slope = g.slope(j);
                let mut flags = u8::from(truncated[j]);
                let mut water = None;
                let mut kind = if flow[j] >= 512 {
                    3
                } else if flow[j] >= 64 {
                    2
                } else {
                    0
                };
                if g.h[j] <= 0 {
                    kind = 1;
                    water = Some(0);
                    flags |= 4;
                } else if let Some(t) = g.terminal(j) {
                    if g.h[t] > 0 {
                        let sink = g.point(t);
                        let result = lakes.entry(sink).or_insert_with(|| lake(&mut s, sink));
                        if let Some(l) = result {
                            if l.wet.contains(&p) {
                                kind = 4;
                                water = Some(l.level_cm);
                                flags |= 8;
                            }
                        } else {
                            flags |= 2;
                        }
                    }
                } else {
                    flags |= 2;
                }
                let channel = if matches!(kind, 2 | 3) {
                    (40 + flow[j].isqrt() * 8).min(1500) as u16
                } else {
                    0
                };
                let near_wet = g.neighbors(j).any(|k| g.h[k] <= 0 || flow[k] >= 64);
                let risk = if kind != 0 {
                    1000
                } else if near_wet {
                    score(700 - i64::from(slope) * 2)
                } else {
                    score(180 - i64::from(slope))
                };
                let suit = if kind != 0 {
                    0
                } else {
                    score(
                        650 + i64::from(moisture) / 5 - i64::from(slope) * 3 - i64::from(risk) / 2,
                    )
                };
                let to = if g.parent[j] == NONE {
                    (0, 0)
                } else {
                    let q = g.point(g.parent[j]);
                    ((q.0 - p.0) as i8, (q.1 - p.1) as i8)
                };
                cells.push(Cell {
                    height_cm: g.h[j],
                    water_cm: water,
                    flow: flow[j],
                    slope,
                    moisture,
                    flood_risk: risk,
                    suitability: suit,
                    rain: rain[j] as u16,
                    channel_width_cm: channel,
                    soil: if rock >= 650 {
                        1
                    } else if moisture >= 650 && slope < 100 {
                        3
                    } else {
                        2
                    },
                    resource: if kind != 0 {
                        3
                    } else if ore >= 650 {
                        2
                    } else if rock >= 600 {
                        1
                    } else {
                        0
                    },
                    downstream: to,
                    kind,
                    flags,
                });
            }
        }
        Ok(MapTile {
            context: self.context,
            level,
            origin,
            stride,
            cells,
            lakes: lakes.into_values().flatten().collect(),
        })
    }
}
impl MapTile {
    /// Development transport only, not a C1 record or official WorldId.
    /// 68-byte header, 32 bytes/sample. All scalars little endian.
    pub fn bytes(&self) -> Vec<u8> {
        let mut b = Vec::with_capacity(68 + self.cells.len() * 32);
        b.extend(b"STRNATD1");
        b.extend(self.context);
        b.push(self.level);
        b.push(0);
        b.extend((REGION_SIDE as u16).to_le_bytes());
        b.extend((self.origin.0 * STEP_CM).to_le_bytes());
        b.extend((self.origin.1 * STEP_CM).to_le_bytes());
        b.extend(((self.stride * STEP_CM) as u32).to_le_bytes());
        b.extend(32u16.to_le_bytes());
        b.extend(0u16.to_le_bytes());
        for c in &self.cells {
            b.extend(c.height_cm.to_le_bytes());
            b.extend(c.water_cm.unwrap_or(i32::MIN).to_le_bytes());
            b.extend(c.flow.to_le_bytes());
            for v in [
                c.slope,
                c.moisture,
                c.flood_risk,
                c.suitability,
                c.rain,
                c.channel_width_cm,
                c.soil,
                c.resource,
            ] {
                b.extend(v.to_le_bytes());
            }
            b.extend([c.downstream.0 as u8, c.downstream.1 as u8, c.kind, c.flags]);
        }
        b
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_region_seams_and_order() {
        let n = Nature::new(std::array::from_fn(|i| i as u8));
        for (x, z) in [(-1, -1), (15, 0), (-17, 5)] {
            let a = n.map(x, z, 0).unwrap();
            let b = n.map(x + 1, z, 0).unwrap();
            let c = n.map(x, z + 1, 0).unwrap();
            for i in 0..REGION_SIDE {
                assert_eq!(a.cells[i * REGION_SIDE + 40], b.cells[i * REGION_SIDE]);
                assert_eq!(a.cells[40 * REGION_SIDE + i], c.cells[i]);
            }
            assert_eq!(b.bytes(), n.map(x + 1, z, 0).unwrap().bytes());
            assert_eq!(a.bytes(), n.map(x, z, 0).unwrap().bytes());
            for cell in &a.cells {
                assert!(cell.flow >= u32::from(cell.rain));
                assert!(cell.moisture <= 1000);
            }
        }
    }
    #[test]
    fn edge_routes_and_relief_projection() {
        let n = Nature::new([42; 32]);
        let a = n.map(-1, 0, 0).unwrap();
        let b = n.map(0, 0, 0).unwrap();
        let mut s = Sampler::new(n.context());
        for j in 0..a.cells.len() {
            let c = a.cells[j];
            let (dx, dz) = c.downstream;
            let p = (a.origin.0 + (j % 41) as i64, a.origin.1 + (j / 41) as i64);
            assert_eq!(
                c.height_cm,
                Nature::surface(&mut s, p.0 * STEP_CM, p.1 * STEP_CM).unwrap()
            );
            if (dx, dz) != (0, 0) {
                let q = add(p, (i64::from(dx), i64::from(dz)));
                assert!(s.height(q) < c.height_cm);
                assert!(DIRS.contains(&(i64::from(dx), i64::from(dz))));
            }
        }
        for i in 0..41 {
            assert_eq!(a.cells[i * 41 + 40], b.cells[i * 41]);
        }
        let left = n.chunk_heights(-1, 0).unwrap();
        let right = n.chunk_heights(0, 0).unwrap();
        for i in 0..11 {
            assert_eq!(left[i * 11 + 10], right[i * 11]);
        }
        let far = n.map(-1, 0, 1).unwrap();
        for j in 0..far.cells.len() {
            let p = add(far.origin, ((j % 41) as i64 * 4, (j / 41) as i64 * 4));
            assert_eq!(far.cells[j].height_cm, s.height(p));
            assert_eq!(far.cells[j].kind, 255);
            assert_eq!(far.cells[j].flags, 16);
        }
        assert_eq!(n.map(i32::MAX, 0, 0), Err(Error::Bounds));
        assert_eq!(n.map(0, 0, 3), Err(Error::Bounds));
        assert_eq!(n.chunk_heights(i64::MAX, 0), Err(Error::Bounds));
        assert_eq!(n.height_cm(i64::MIN, 0), Err(Error::Bounds));
    }
    #[test]
    fn flow_horizon_and_lake_receipts() {
        let n = Nature::new(std::array::from_fn(|i| i as u8));
        let a = n.map(0, 0, 0).unwrap();
        let mut s = Sampler::new(n.context());
        for l in &a.lakes {
            assert!(l.wet.contains(&l.sink));
            assert!(l.spill_path.len() >= 2);
            assert_eq!(l.spill_path[0], l.sink);
            assert_eq!(
                l.spill_path.iter().map(|&p| s.height(p)).max(),
                Some(l.level_cm)
            );
            assert!(s.height(*l.spill_path.last().unwrap()) < s.height(l.sink));
            assert!(l.wet.iter().all(|&p| s.height(p) < l.level_cm));
        }
        assert_eq!(a.bytes().len(), 68 + 41 * 41 * 32);
        assert_ne!(a.context, Nature::new([0; 32]).context());
    }
}
