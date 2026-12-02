//! Isolated visual exterior parity primitive. This module emits no colliders,
//! plans, historical acceptance or game admission. Do not use its bytes as A05.
use serde_json::{json, Value};
use sha2::{Digest, Sha256};
use std::{
    cmp::Ordering,
    fmt,
    ops::{Add, Div, Mul, Sub},
};

type Result<T> = std::result::Result<T, &'static str>;
const STEP: i64 = 10_000;
const SIDE: i64 = 41;
const NATURE: &str = "8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const CONTENT: &str = "0955a8054022bec987e4934bd20c8ea2cf1ba52b26fcd47309243d528c9576cb";
const BODY: &str = "b27621a8729150c10158592d38538053a080cb30a032194da7fab1f56cec7818";
const CONTEXT: &str = "93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0";
const IDENTITIES: [&str; 2] = [
    "c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9",
    "2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb",
];
const INSET: [[i64; 2]; 4] = [[0, 80], [1000, 80], [1000, 920], [0, 920]];
const MONITOR: [[i64; 2]; 4] = [[260, 350], [740, 350], [740, 650], [260, 650]];
fn need(value: bool, code: &'static str) -> Result<()> {
    if value {
        Ok(())
    } else {
        Err(code)
    }
}
fn gcd(mut n: i128, mut d: i128) -> i128 {
    n = n.abs();
    d = d.abs();
    while d != 0 {
        let x = n % d;
        n = d;
        d = x;
    }
    n
}
#[derive(Clone, Copy, Eq, PartialEq, Debug)]
struct Q(i128, i128);
impl Q {
    fn new(n: i128, d: i128) -> Self {
        assert_ne!(d, 0);
        let g = gcd(n, d) * d.signum();
        Self(n / g, d / g)
    }
    fn i(n: i64) -> Self {
        Self(n.into(), 1)
    }
    fn ceil(self) -> i64 {
        (-(-self.0).div_euclid(self.1)) as i64
    }
    fn abs(self) -> Self {
        Self(self.0.abs(), self.1)
    }
}
impl Ord for Q {
    fn cmp(&self, other: &Self) -> Ordering {
        let d = gcd(self.1, other.1);
        (self.0 * (other.1 / d)).cmp(&(other.0 * (self.1 / d)))
    }
}
impl PartialOrd for Q {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}
impl Add for Q {
    type Output = Self;
    fn add(self, o: Self) -> Self {
        let d = gcd(self.1, o.1);
        Self::new(self.0 * (o.1 / d) + o.0 * (self.1 / d), self.1 * (o.1 / d))
    }
}
impl Sub for Q {
    type Output = Self;
    fn sub(self, o: Self) -> Self {
        self + Self(-o.0, o.1)
    }
}
impl Mul for Q {
    type Output = Self;
    fn mul(self, o: Self) -> Self {
        let a = gcd(self.0, o.1);
        let b = gcd(o.0, self.1);
        Self((self.0 / a) * (o.0 / b), (self.1 / b) * (o.1 / a))
    }
}
impl Div for Q {
    type Output = Self;
    fn div(self, o: Self) -> Self {
        assert_ne!(o.0, 0);
        self * Self(o.1 * o.0.signum(), o.0.abs())
    }
}
impl fmt::Display for Q {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        if self.1 == 1 {
            write!(f, "{}", self.0)
        } else {
            write!(f, "{}/{}", self.0, self.1)
        }
    }
}
type P = [Q; 2];
fn cross(a: P, b: P, p: P) -> Q {
    (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
}
fn edges<T: Copy>(p: &[T]) -> impl Iterator<Item = (T, T)> + '_ {
    p.iter().copied().zip(p.iter().copied().cycle().skip(1))
}
fn area(p: &[P]) -> Q {
    edges(p)
        .fold(Q::i(0), |a, (p, q)| a + p[0] * q[1] - q[0] * p[1])
        .abs()
}
fn clip(poly: Vec<P>, a: P, b: P) -> Vec<P> {
    let zero = Q::i(0);
    let mut out = Vec::with_capacity(poly.len() + 2);
    for (p, q) in edges(&poly) {
        let u = cross(a, b, p);
        let v = cross(a, b, q);
        if u >= zero {
            out.push(p);
        }
        if (u < zero && v > zero) || (v < zero && u > zero) {
            let t = u / (u - v);
            out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]);
        }
    }
    out
}
fn base64(s: &str) -> Result<Vec<u8>> {
    need(s.len() % 4 == 0 && s.len() <= 73000, "tile encoding length")?;
    let mut out = Vec::with_capacity(s.len() / 4 * 3);
    let digit = |x| match x {
        b'A'..=b'Z' => Ok(x - b'A'),
        b'a'..=b'z' => Ok(x - b'a' + 26),
        b'0'..=b'9' => Ok(x - b'0' + 52),
        b'+' => Ok(62),
        b'/' => Ok(63),
        _ => Err("invalid tile encoding"),
    };
    for (i, c) in s.as_bytes().chunks_exact(4).enumerate() {
        let a = digit(c[0])?;
        let b = digit(c[1])?;
        out.push((a << 2) | (b >> 4));
        if c[2] == b'=' {
            need(
                c[3] == b'=' && i + 1 == s.len() / 4 && b & 15 == 0,
                "tile padding",
            )?;
            continue;
        }
        let d = digit(c[2])?;
        out.push((b << 4) | (d >> 2));
        if c[3] == b'=' {
            need(i + 1 == s.len() / 4 && d & 3 == 0, "tile padding")?;
            continue;
        }
        out.push((d << 6) | digit(c[3])?);
    }
    Ok(out)
}
#[derive(Clone, Copy)]
struct Cell {
    y: i64,
    water: i64,
    flood: u16,
    kind: u8,
    flags: u8,
}
struct Tile {
    bytes: Vec<u8>,
    origin: [i64; 2],
}
fn le_i64(p: &[u8]) -> i64 {
    i64::from_le_bytes(p.try_into().unwrap())
}
fn le_i32(p: &[u8]) -> i64 {
    i32::from_le_bytes(p.try_into().unwrap()).into()
}
impl Tile {
    fn new(v: &Value) -> Result<Self> {
        need(
            v["format"] == "STRNATD1" && v["sha256"] == NATURE,
            "tile receipt",
        )?;
        let b = base64(str_value(&v["base64"])?)?;
        need(
            format!("{:x}", Sha256::digest(&b)) == NATURE,
            "wrong exact terrain bytes",
        )?;
        need(
            b.len() == (68 + SIDE * SIDE * 32) as usize,
            "tile body count",
        )?;
        need(
            &b[..8] == b"STRNATD1"
                && b[40..44] == [0, 0, 41, 0]
                && b[60..68] == [16, 39, 0, 0, 32, 0, 0, 0],
            "tile header",
        )?;
        let origin = [le_i64(&b[44..52]), le_i64(&b[52..60])];
        need(origin == [-400000, 0], "tile origin")?;
        Ok(Self { bytes: b, origin })
    }
    fn cell(&self, x: i64, z: i64) -> Result<Cell> {
        need(
            (0..SIDE).contains(&x) && (0..SIDE).contains(&z),
            "terrain sample out of tile",
        )?;
        let o = (68 + (z * SIDE + x) * 32) as usize;
        let c = Cell {
            y: le_i32(&self.bytes[o..o + 4]),
            water: le_i32(&self.bytes[o + 4..o + 8]),
            flood: u16::from_le_bytes(self.bytes[o + 16..o + 18].try_into().unwrap()),
            kind: self.bytes[o + 30],
            flags: self.bytes[o + 31],
        };
        need(
            c.y.abs() <= 1_000_000 && c.kind <= 4 && c.flags & 16 == 0 && c.flood <= 1000,
            "malformed terrain cell",
        )?;
        if c.kind == 1 || c.kind == 4 {
            need(
                c.y <= c.water && c.water.abs() <= 1_000_000,
                "malformed water cell",
            )?;
        }
        Ok(c)
    }
    fn indexed(&self, x: i64, z: i64) -> Result<[Cell; 4]> {
        Ok([
            self.cell(x, z)?,
            self.cell(x + 1, z)?,
            self.cell(x, z + 1)?,
            self.cell(x + 1, z + 1)?,
        ])
    }
    fn ground(&self, p: [i64; 2]) -> Result<(i64, bool)> {
        let [x, z] = [p[0] - self.origin[0], p[1] - self.origin[1]];
        let [u, v] = [x.rem_euclid(STEP), z.rem_euclid(STEP)];
        let c = self.indexed(x.div_euclid(STEP), z.div_euclid(STEP))?;
        let (c, weights) = if u + v <= STEP {
            ([c[0], c[1], c[2]], [STEP - u - v, u, v])
        } else {
            ([c[1], c[2], c[3]], [STEP - v, STEP - u, u + v - STEP])
        };
        let mut body = None;
        for p in c {
            if (p.kind == 1 || p.kind == 4) && p.y < p.water {
                need(
                    body.is_none() || body == Some((p.water, p.kind)),
                    "water triangle conflict",
                )?;
                body = Some((p.water, p.kind));
            }
        }
        if let Some((water, k)) = body {
            need(
                c.iter()
                    .all(|c| c.y >= water || (c.water, c.kind) == (water, k)),
                "water body elevation conflict",
            )?;
        }
        let elevation = c.iter().zip(weights).map(|(v, w)| v.y * w).sum::<i64>();
        let wet = body.is_some_and(|(w, _)| elevation < w * STEP)
            || c.iter()
                .any(|c| c.kind == 2 || c.kind == 3 || c.flags & 2 != 0 || c.flood >= 800);
        Ok((elevation.div_euclid(STEP), wet))
    }
    fn support(&self, poly: [[i64; 2]; 4]) -> Result<(Q, Q)> {
        let bounds = |k: usize| {
            let low = poly.iter().map(|t| t[k]).min().unwrap() - self.origin[k];
            let high = poly.iter().map(|t| t[k]).max().unwrap() - self.origin[k];
            (low.div_euclid(STEP), high.div_euclid(STEP))
        };
        let ((x0, x1), (z0, z1)) = (bounds(0), bounds(1));
        need(
            x0 >= 0 && z0 >= 0 && x1 < SIDE - 1 && z1 < SIDE - 1 && x1 - x0 <= 1 && z1 - z0 <= 1,
            "footprint outside bounded tile support",
        )?;
        let shape = poly.map(|p| p.map(Q::i));
        let mut covered = Q::i(0);
        let mut minmax: Option<(Q, Q)> = None;
        for j in z0..=z1 {
            for i in x0..=x1 {
                let [x, z] = [self.origin[0] + i * STEP, self.origin[1] + j * STEP];
                let p = [[x, z], [x + STEP, z], [x, z + STEP], [x + STEP, z + STEP]]
                    .map(|a| a.map(Q::i));
                let cells = self.indexed(i, j)?;
                for indices in [[0, 1, 2], [1, 3, 2]] {
                    let [a, b, c] = indices.map(|k| p[k]);
                    let tri = [a, b, c];
                    let mut overlap = shape.to_vec();
                    for (u, v) in edges(&tri) {
                        overlap = clip(overlap, u, v);
                    }
                    let a2 = area(&overlap);
                    if overlap.len() < 3 || a2 == Q::i(0) {
                        continue;
                    }
                    covered = covered + a2;
                    let cs = indices.map(|k| cells[k]);
                    need(
                        cs.iter()
                            .all(|g| g.kind == 0 && g.flags & 2 == 0 && g.flood < 800),
                        "footprint wet risk",
                    )?;
                    for pp in overlap {
                        let weights = [cross(b, c, pp), cross(c, a, pp), cross(a, b, pp)];
                        need(
                            weights.iter().all(|v| *v >= Q::i(0))
                                && weights[0] + weights[1] + weights[2] == Q::i(STEP * STEP),
                            "clipped triangle weights",
                        )?;
                        let y = weights
                            .into_iter()
                            .zip(cs)
                            .fold(Q::i(0), |acc, (w, g)| acc + w * Q::i(g.y))
                            / Q::i(STEP * STEP);
                        minmax = Some(minmax.map_or((y, y), |(lo, hi)| (lo.min(y), hi.max(y))));
                    }
                }
            }
        }
        need(
            covered == area(&shape) && covered > Q::i(0),
            "incomplete exact support",
        )?;
        minmax.ok_or("no supported footprint")
    }
}
fn str_value(v: &Value) -> Result<&str> {
    v.as_str().ok_or("string expected")
}
fn int(v: &Value) -> Result<i64> {
    v.as_i64()
        .or_else(|| v.as_str()?.parse().ok())
        .filter(|v| v.abs() <= 1_000_000)
        .ok_or("integer bound")
}
fn pair(v: &Value) -> Result<[i64; 2]> {
    let v = v.as_array().ok_or("point expected")?;
    need(v.len() == 2, "point dimension")?;
    Ok([int(&v[0])?, int(&v[1])?])
}
fn len(a: [i64; 2], b: [i64; 2]) -> i64 {
    let x = (a[0] - b[0]).pow(2) + (a[1] - b[1]).pow(2);
    x.isqrt()
}
fn at(a: [i64; 2], b: [i64; 2], t: i64) -> [i64; 2] {
    [0, 1].map(|i| a[i] + ((b[i] - a[i]) * t).div_euclid(1000))
}
struct Mesh {
    verts: Vec<[i64; 3]>,
    faces: Vec<Value>,
    lot: [[i64; 2]; 4],
}
fn local(lot: &[[i64; 2]; 4], [u, v]: [i64; 2]) -> [i64; 2] {
    let w = [
        (1000 - u) * (1000 - v),
        u * (1000 - v),
        u * v,
        (1000 - u) * v,
    ];
    [0, 1].map(|i| {
        lot.iter()
            .zip(w)
            .map(|(p, w)| p[i] * w)
            .sum::<i64>()
            .div_euclid(1_000_000)
    })
}
impl Mesh {
    fn xyz(&self, uv: [i64; 2], y: i64) -> [i64; 3] {
        let [x, z] = local(&self.lot, uv);
        [x, z, y]
    }
    fn quad(&mut self, p: [[i64; 3]; 4], mat: &str) -> Result<()> {
        need(
            (0..p.len()).all(|j| !p[..j].contains(&p[j])),
            "collapsed facade quad",
        )?;
        let i = self.verts.len();
        self.verts.extend(p);
        self.faces
            .extend([json!([i, i + 1, i + 2, mat]), json!([i, i + 2, i + 3, mat])]);
        Ok(())
    }
    fn wall(
        &mut self,
        p: [i64; 2],
        q: [i64; 2],
        span: [i64; 2],
        ys: [i64; 2],
        mat: &str,
    ) -> Result<()> {
        let [l, r] = span;
        let [y0, y1] = ys;
        if l >= r || y0 >= y1 {
            return Ok(());
        }
        let (s, t) = (at(p, q, l), at(p, q, r));
        self.quad(
            [
                self.xyz(s, y0),
                self.xyz(t, y0),
                self.xyz(t, y1),
                self.xyz(s, y1),
            ],
            mat,
        )
    }
}
fn access(tile: &Tile, road: [i64; 2], entry: [i64; 2], sill: i64) -> Result<()> {
    let d = len(road, entry);
    need(d > 0 && d <= 2000, "approach bound")?;
    let n = (d + 49) / 50;
    let mut prior: Option<([i64; 2], i64)> = None;
    for i in 0..=n {
        let p = [0, 1].map(|k| road[k] + ((entry[k] - road[k]) * i).div_euclid(n));
        let (h, wet) = tile.ground(p)?;
        need(!wet, "source approach wet")?;
        if let Some((q, y)) = prior {
            let l = len(p, q).max(1);
            need(
                ((h - y).abs() * 1000 + l - 1) / l <= 250,
                "source approach grade",
            )?;
        }
        prior = Some((p, h));
    }
    need(
        (0..=150).contains(&(sill - prior.unwrap().1)),
        "source approach sill",
    )?;
    Ok(())
}
pub fn generate_exact_fixture(raw: &[u8], which: usize) -> Result<Vec<u8>> {
    need(
        (1..=80_000).contains(&raw.len()) && which < 2,
        "fixture length or selector",
    )?;
    need(
        format!("{:x}", Sha256::digest(raw)) == BODY,
        "wrong exact fixture bytes",
    )?;
    let f: Value = serde_json::from_slice(raw).map_err(|_| "fixture JSON")?;
    need(
        f["schema"] == "STRATA_A00_DEV_SOURCE_FIXTURE_V1"
            && f["planning_context_id"] == CONTEXT
            && f["content_sha256"] == CONTENT
            && f["archive_sha256"]
                == "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
            && f["native_assignments_tsv_sha256"]
                == "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63",
        "source fixture identity",
    )?;
    let source = &f["parcels"][which];
    let s = &source["intake"];
    let row = &source["verified_assignment_row"];
    let id = IDENTITIES[which];
    let purpose = if which == 0 { "housing" } else { "workshop" };
    need(
        s["parcel_id"] == id
            && row[2] == id
            && s["street_id"] == row[3]
            && row[7] == purpose
            && s["organic_purpose"] == purpose
            && int(&row[6])? == int(&s["parcel_birth_epoch"])?
            && int(&row[10])? < int(&row[9])?
            && int(&row[11])? == int(&s["organic_capacity_raw"])?,
        "assignment does not bind visual grammar",
    )?;
    let mut lot = [[0_i64; 2]; 4];
    for (i, p) in lot.iter_mut().enumerate() {
        *p = pair(&s["ordered_corners_xz_cm"][i])?;
    }
    let (width, depth) = (len(lot[0], lot[1]), len(lot[0], lot[3]));
    need(
        (900..=4000).contains(&width.min(depth)) && width.max(depth) <= 4500,
        "fixture geometry outside grammar",
    )?;
    let lot_q = lot.map(|p| p.map(Q::i));
    need(
        (0..4).all(|i| cross(lot_q[i], lot_q[(i + 1) % 4], lot_q[(i + 2) % 4]) > Q::i(0))
            || (0..4).all(|i| cross(lot_q[i], lot_q[(i + 1) % 4], lot_q[(i + 2) % 4]) < Q::i(0)),
        "fixture oriented lot must be convex",
    )?;
    let tile = Tile::new(&f["near_tile"])?;
    let (lo, hi) = tile.support(INSET.map(|uv| local(&lot, uv)))?;
    need(hi - lo <= Q::i(120), "source support exceeds grade bound")?;
    let sill = hi.ceil() + 10;
    access(
        &tile,
        pair(&s["road_attachment_xz_cm"])?,
        pair(&s["entrance_xz_cm"])?,
        sill,
    )?;
    let (levels, height, grammar) = if which == 0 {
        let per_floor = (width * depth / 210000).max(4);
        let count = ((int(&row[11])? + per_floor - 1) / per_floor).clamp(2, 5);
        (count, count * 280, "concrete-panel-walkup")
    } else {
        (1, 520, "concrete-workshop-raised-monitor")
    };
    let mut mesh = Mesh {
        verts: vec![],
        faces: vec![],
        lot,
    };
    for (face, (p, q)) in edges(&INSET).enumerate() {
        for i in 0..10 {
            let (s, t) = (at(p, q, i * 100), at(p, q, (i + 1) * 100));
            let ys = tile.ground(local(&lot, s))?.0;
            let yt = tile.ground(local(&lot, t))?.0;
            mesh.quad(
                [
                    mesh.xyz(s, ys),
                    mesh.xyz(t, yt),
                    mesh.xyz(t, sill),
                    mesh.xyz(s, sill),
                ],
                "concrete-plinth",
            )?;
        }
        for floor in 0..levels {
            let y0 = sill + floor * 280;
            let y1 = y0 + if which == 0 { 280 } else { height };
            let bays = if face % 2 == 0 { 3 } else { 2 };
            for i in 0..bays {
                let (l, r) = (i * 1000 / bays, (i + 1) * 1000 / bays);
                let door = face == 0 && floor == 0 && i == bays / 2;
                let bottom = y0
                    + if door {
                        0
                    } else if which == 0 {
                        85
                    } else {
                        140
                    };
                let top = y0 + if which == 0 { 218 } else { 390 };
                let (a, b) = (l + (r - l) / 5, r - (r - l) / 5);
                for (span, ys) in [
                    ([l, a], [y0, y1]),
                    ([b, r], [y0, y1]),
                    ([a, b], [y0, bottom]),
                    ([a, b], [top, y1]),
                ] {
                    mesh.wall(p, q, span, ys, "weathered-panel")?;
                }
            }
        }
    }
    let top = sill + height;
    mesh.quad(INSET.map(|p| mesh.xyz(p, top + 10)), "flat-dark-roof")?;
    for (p, q) in edges(&INSET) {
        mesh.wall(p, q, [0, 1000], [top, top + 10], "roof-fascia")?;
    }
    if which == 1 {
        for (p, q) in edges(&MONITOR) {
            mesh.wall(
                p,
                q,
                [0, 1000],
                [top + 10, top + 115],
                "workshop-roof-monitor",
            )?;
        }
        mesh.quad(MONITOR.map(|p| mesh.xyz(p, top + 125)), "flat-dark-roof")?;
        for (p, q) in edges(&MONITOR) {
            mesh.wall(p, q, [0, 1000], [top + 115, top + 125], "roof-fascia")?;
        }
    }
    let output = json!({"parcel_id":id,"positions_xzy_cm":mesh.verts,"triangles_with_material":mesh.faces,
        "recipe":{"sill_cm":sill,"levels":levels,"wall_height_cm":height,"grammar":grammar,
            "natural_footprint_extrema_cm":[lo.to_string(),hi.to_string()]}});
    serde_json::to_vec(&output).map_err(|_| "visual result encoding")
}

#[cfg(target_arch = "wasm32")]
mod abi {
    use super::generate_exact_fixture;
    use std::cell::RefCell;
    thread_local! { static INPUT:RefCell<Vec<u8>>=const{RefCell::new(Vec::new())};
    static OUTPUT:RefCell<Vec<u8>>=const{RefCell::new(Vec::new())};}
    #[no_mangle]
    pub extern "C" fn exterior_reserve(n: u32) -> *mut u8 {
        if !(1..=80_000).contains(&n) {
            return std::ptr::null_mut();
        }
        INPUT.with_borrow_mut(|buf| {
            buf.resize(n as usize, 0);
            buf.as_mut_ptr()
        })
    }
    #[no_mangle]
    pub extern "C" fn exterior_generate(which: u32) -> u32 {
        let val = INPUT.with_borrow(|buf| generate_exact_fixture(buf, which as usize));
        OUTPUT.with_borrow_mut(|b| match val {
            Ok(v) => {
                *b = v;
                0
            }
            Err(e) => {
                *b = e.as_bytes().to_vec();
                1
            }
        })
    }
    #[no_mangle]
    pub extern "C" fn exterior_output_ptr() -> *const u8 {
        OUTPUT.with_borrow(|b| b.as_ptr())
    }
    #[no_mangle]
    pub extern "C" fn exterior_output_size() -> u32 {
        OUTPUT.with_borrow(|b| b.len() as u32)
    }
}
