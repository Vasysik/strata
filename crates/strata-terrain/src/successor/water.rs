//! Standing-water triangles and conservative route queries on the actual
//! natural surface. No new height field, excavation, or collision plane.
use super::{add, valid, Cell, Error, MapTile, Nature, Sampler, DIRS, REGION_SIDE, STEP_CM};
use std::collections::BTreeMap;
use std::fmt::Write as _;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct Ground {
    pub height_cm: i32,
    pub standing_water: bool,
    /// Conservative triangle-wide candidate: not a surveyed channel width.
    pub channel_candidate: bool,
    pub slope_permille: u32,
    pub flood_risk: u16,
    pub suitability: u16,
    pub flags: u8,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Ord, PartialOrd)]
pub struct WaterVertex {
    pub x_num: i64,
    pub z_num: i64,
    pub denominator: u32,
    pub y_cm: i32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Channel {
    pub from_cm: [i64; 3],
    pub to_cm: [i64; 3],
    pub width_cm: u16,
    pub flow: u32,
    pub kind: u8,
    pub flags: u8,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct WaterGeometry {
    pub vertices: Vec<WaterVertex>,
    pub triangles: Vec<[u32; 3]>,
    pub kinds: Vec<u8>,
    pub channels: Vec<Channel>,
}

fn gcd(mut a: u64, mut b: u64) -> u64 {
    while b != 0 {
        (a, b) = (b, a % b);
    }
    a
}

fn vertex(x: i64, z: i64, d: u32, y: i32) -> WaterVertex {
    let g = gcd(gcd(x.unsigned_abs(), z.unsigned_abs()), u64::from(d)).max(1);
    WaterVertex {
        x_num: x / g as i64,
        z_num: z / g as i64,
        denominator: d / g as u32,
        y_cm: y,
    }
}

fn cross(a: WaterVertex, b: WaterVertex, c: WaterVertex) -> i128 {
    let delta = |p: WaterVertex, x: bool| {
        let q = if x { p.x_num } else { p.z_num };
        let r = if x { a.x_num } else { a.z_num };
        i128::from(q) * i128::from(a.denominator) - i128::from(r) * i128::from(p.denominator)
    };
    delta(b, true) * delta(c, false) - delta(b, false) * delta(c, true)
}

fn water_level(cells: [Cell; 3]) -> Result<Option<(i32, u8)>, Error> {
    let mut level = None;
    for c in cells {
        if c.height_cm.unsigned_abs() > 1_000_000 {
            return Err(Error::Invalid);
        }
        if matches!(c.kind, 1 | 4) {
            let y = c.water_cm.ok_or(Error::Invalid)?;
            if y < c.height_cm || y.unsigned_abs() > 1_000_000 {
                return Err(Error::Invalid);
            }
            if y > c.height_cm {
                if level.is_some_and(|v| v != (y, c.kind)) {
                    return Err(Error::Invalid);
                }
                level = Some((y, c.kind));
            }
        }
    }
    if let Some((y, kind)) = level {
        // Every edge below the same level is connected in the source
        // triangulation; a conflicting basin cannot silently overlap it.
        if cells
            .iter()
            .any(|c| c.height_cm < y && (c.water_cm != Some(y) || c.kind != kind))
        {
            return Err(Error::Invalid);
        }
    }
    Ok(level)
}

impl MapTile {
    fn check_near(&self) -> Result<(), Error> {
        if self.level != 0
            || self.stride != 1
            || self.cells.len() != REGION_SIDE * REGION_SIDE
            || !valid(self.origin, 128)
        {
            return Err(Error::Bounds);
        }
        Ok(())
    }

    /// Half-open region query, using the same two source triangles as C1.
    /// No nearest-neighbor substitution of terrain heights.
    pub fn ground(&self, x_cm: i64, z_cm: i64) -> Result<Ground, Error> {
        self.check_near()?;
        let x = x_cm
            .checked_sub(self.origin.0 * STEP_CM)
            .ok_or(Error::Bounds)?;
        let z = z_cm
            .checked_sub(self.origin.1 * STEP_CM)
            .ok_or(Error::Bounds)?;
        if !(0..40 * STEP_CM).contains(&x) || !(0..40 * STEP_CM).contains(&z) {
            return Err(Error::Bounds);
        }
        let i = (z / STEP_CM) as usize * REGION_SIDE + (x / STEP_CM) as usize;
        let u = x % STEP_CM;
        let v = z % STEP_CM;
        let a = self.cells[i];
        let b = self.cells[i + 1];
        let c = self.cells[i + REGION_SIDE];
        let d = self.cells[i + REGION_SIDE + 1];
        let (cells, weights, dx, dz) = if u + v <= STEP_CM {
            (
                [a, b, c],
                [STEP_CM - u - v, u, v],
                i64::from(b.height_cm) - i64::from(a.height_cm),
                i64::from(c.height_cm) - i64::from(a.height_cm),
            )
        } else {
            (
                [b, c, d],
                [STEP_CM - v, STEP_CM - u, u + v - STEP_CM],
                i64::from(d.height_cm) - i64::from(c.height_cm),
                i64::from(d.height_cm) - i64::from(b.height_cm),
            )
        };
        let level = water_level(cells)?;
        let h = cells
            .iter()
            .zip(weights)
            .map(|(c, w)| i64::from(c.height_cm) * w)
            .sum::<i64>();
        let standing_water = level.is_some_and(|(y, _)| h < i64::from(y) * STEP_CM);
        let channel_candidate = cells.iter().any(|c| matches!(c.kind, 2 | 3));
        let gradient2 = (dx * dx + dz * dz) as u64;
        let root = gradient2.isqrt();
        let gradient = root + u64::from(root * root != gradient2);
        Ok(Ground {
            height_cm: h.div_euclid(STEP_CM) as i32,
            standing_water,
            channel_candidate,
            slope_permille: (gradient * 1000).div_ceil(STEP_CM as u64) as u32,
            flood_risk: cells.iter().map(|c| c.flood_risk).max().unwrap(),
            suitability: if standing_water || channel_candidate {
                0
            } else {
                cells.iter().map(|c| c.suitability).min().unwrap()
            },
            flags: cells.iter().fold(0, |f, c| f | c.flags),
        })
    }

    fn standing_water(&self) -> Result<WaterGeometry, Error> {
        self.check_near()?;
        let mut out = WaterGeometry {
            vertices: Vec::new(),
            triangles: Vec::new(),
            kinds: Vec::new(),
            channels: Vec::new(),
        };
        let mut index = BTreeMap::new();
        for z in 0..40 {
            for x in 0..40 {
                let i = z * REGION_SIDE + x;
                let p = (
                    (self.origin.0 + x as i64) * STEP_CM,
                    (self.origin.1 + z as i64) * STEP_CM,
                );
                let a = (p, self.cells[i]);
                let b = (add(p, (STEP_CM, 0)), self.cells[i + 1]);
                let c = (add(p, (0, STEP_CM)), self.cells[i + REGION_SIDE]);
                let d = (add(p, (STEP_CM, STEP_CM)), self.cells[i + REGION_SIDE + 1]);
                for t in [[a, c, b], [b, c, d]] {
                    let Some((level, kind)) = water_level(t.map(|v| v.1))? else {
                        continue;
                    };
                    let mut poly = Vec::with_capacity(4);
                    for j in 0..3 {
                        let (p, s) = t[j];
                        let (q, v) = t[(j + 1) % 3];
                        if s.height_cm <= level {
                            poly.push(vertex(p.0, p.1, 1, level));
                        }
                        if (s.height_cm < level && v.height_cm > level)
                            || (s.height_cm > level && v.height_cm < level)
                        {
                            let mut den = i64::from(v.height_cm - s.height_cm);
                            let mut num = i64::from(level - s.height_cm);
                            if den < 0 {
                                den = -den;
                                num = -num;
                            }
                            let project = |a: i64, b: i64| {
                                i64::try_from(
                                    i128::from(a) * i128::from(den)
                                        + i128::from(b - a) * i128::from(num),
                                )
                                .map_err(|_| Error::Bounds)
                            };
                            poly.push(vertex(
                                project(p.0, q.0)?,
                                project(p.1, q.1)?,
                                den as u32,
                                level,
                            ));
                        }
                    }
                    poly.dedup();
                    for j in 1..poly.len().saturating_sub(1) {
                        let t = [poly[0], poly[j], poly[j + 1]];
                        let ar = cross(t[0], t[1], t[2]);
                        if ar == 0 {
                            continue;
                        }
                        if ar > 0 {
                            return Err(Error::Invalid);
                        }
                        let ids = t.map(|v| {
                            *index.entry(v).or_insert_with(|| {
                                let id = out.vertices.len() as u32;
                                out.vertices.push(v);
                                id
                            })
                        });
                        out.triangles.push(ids);
                        out.kinds.push(kind);
                    }
                }
            }
        }
        Ok(out)
    }
}

impl Nature {
    /// Source-owned channel edges and clipped standing-water faces. Only
    /// half-open region vertices own outgoing channels, including crossings.
    /// Channels are actual downhill centerlines, not an excavated water mesh.
    pub fn water_geometry(&self, tile: &MapTile) -> Result<WaterGeometry, Error> {
        if tile.context != self.context() {
            return Err(Error::Invalid);
        }
        let mut out = tile.standing_water()?;
        let mut s = Sampler::new(self.context());
        for z in 0..40 {
            for x in 0..40 {
                let c = tile.cells[z * REGION_SIDE + x];
                if !matches!(c.kind, 2 | 3) || c.downstream == (0, 0) {
                    continue;
                }
                let delta = (i64::from(c.downstream.0), i64::from(c.downstream.1));
                if !DIRS.contains(&delta) {
                    return Err(Error::Invalid);
                }
                let p = add(tile.origin, (x as i64, z as i64));
                let q = add(p, delta);
                let h = s.height(q);
                if h >= c.height_cm {
                    return Err(Error::Invalid);
                }
                out.channels.push(Channel {
                    from_cm: [p.0 * STEP_CM, i64::from(c.height_cm), p.1 * STEP_CM],
                    to_cm: [q.0 * STEP_CM, i64::from(h), q.1 * STEP_CM],
                    width_cm: c.channel_width_cm,
                    flow: c.flow,
                    kind: c.kind,
                    flags: c.flags,
                });
            }
        }
        Ok(out)
    }
}

impl WaterGeometry {
    /// Noncanonical consumer projection. Rational shoreline coordinates:
    /// x=x_num/denominator, z=z_num/denominator, y in cm.
    pub fn json(&self) -> String {
        let mut s = String::from("{\"vertices_rational_cm\":[");
        for (i, v) in self.vertices.iter().enumerate() {
            if i != 0 {
                s.push(',');
            }
            write!(
                s,
                "[\"{}\",\"{}\",{},{}]",
                v.x_num, v.z_num, v.denominator, v.y_cm
            )
            .unwrap();
        }
        s.push_str("],\"triangles\":[");
        for (i, (t, k)) in self.triangles.iter().zip(&self.kinds).enumerate() {
            if i != 0 {
                s.push(',');
            }
            write!(s, "[{},{},{},{}]", t[0], t[1], t[2], k).unwrap();
        }
        s.push_str("],\"channel_edges\":[");
        for (i, c) in self.channels.iter().enumerate() {
            if i != 0 {
                s.push(',');
            }
            write!(
                s,
                "[{},{},{},{},{},{},{},{},{},{}]",
                c.from_cm[0],
                c.from_cm[1],
                c.from_cm[2],
                c.to_cm[0],
                c.to_cm[1],
                c.to_cm[2],
                c.width_cm,
                c.flow,
                c.kind,
                c.flags
            )
            .unwrap();
        }
        s.push_str("]}\n");
        s
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;

    #[test]
    fn actual_water_geometry_and_ground() {
        let n = Nature::new(std::array::from_fn(|i| i as u8));
        let a = n.map(-1, 0, 0).unwrap();
        let b = n.map(0, 0, 0).unwrap();
        let mut channels = BTreeSet::new();
        let mut water_faces = 0;
        for tile in [&a, &b] {
            let mesh = n.water_geometry(tile).unwrap();
            assert!(!mesh.channels.is_empty());
            assert!(!mesh.triangles.is_empty());
            water_faces += mesh.triangles.len();
            for c in &mesh.channels {
                assert!(channels.insert(c.from_cm));
                assert!(c.to_cm[1] < c.from_cm[1]);
            }
            for t in &mesh.triangles {
                let v = t.map(|i| mesh.vertices[i as usize]);
                assert!(cross(v[0], v[1], v[2]) < 0);
                assert!(v.iter().all(|q| q.y_cm == v[0].y_cm));
            }
            for z in [0, 1234, 19555, 399999] {
                for x in [0, 3456, 25011, 399999] {
                    let p = (tile.origin.0 * STEP_CM + x, tile.origin.1 * STEP_CM + z);
                    assert_eq!(
                        tile.ground(p.0, p.1).unwrap().height_cm,
                        n.height_cm(p.0, p.1).unwrap()
                    );
                }
            }
        }
        assert!(water_faces > 0);
        // Any wet shared boundary interval must have identical rational
        // endpoints in both independently produced water meshes.
        let left = n.water_geometry(&a).unwrap();
        let right = n.water_geometry(&b).unwrap();
        let seam = |g: &WaterGeometry| {
            g.vertices
                .iter()
                .filter(|v| v.x_num == 0)
                .copied()
                .collect::<BTreeSet<_>>()
        };
        let ls = seam(&left);
        let rs = seam(&right);
        for z in 0..40 {
            let c = a.cells[z * REGION_SIDE + 40];
            let d = a.cells[(z + 1) * REGION_SIDE + 40];
            let Some(y) = c
                .water_cm
                .filter(|&y| c.height_cm < y)
                .or(d.water_cm.filter(|&y| d.height_cm < y))
            else {
                continue;
            };
            let lo = z as i64 * STEP_CM;
            let hi = lo + STEP_CM;
            let within = |s: &BTreeSet<WaterVertex>| {
                s.iter()
                    .filter(|v| {
                        v.y_cm == y
                            && v.z_num >= lo * i64::from(v.denominator)
                            && v.z_num <= hi * i64::from(v.denominator)
                    })
                    .copied()
                    .collect::<BTreeSet<_>>()
            };
            assert_eq!(within(&ls), within(&rs));
            assert!(within(&ls).len() >= 2);
        }
        assert_eq!(a.ground(0, 0), Err(Error::Bounds));
        assert_eq!(
            n.water_geometry(&n.map(0, 0, 1).unwrap()),
            Err(Error::Bounds)
        );
    }
}
