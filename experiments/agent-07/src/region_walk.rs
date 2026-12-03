//! RGW1 is a dry-only, local handoff from the trusted A03 worker; not a network or C1 format.
//! Admission and swaps never replace, translate, recover, or reconstruct the existing player.
use super::triangle;
use crate::{Controller, Input, World, RADIUS, SKIN, V};
#[cfg(target_arch = "wasm32")]
use std::cell::RefCell;

const RAW: usize = 68 + 1681 * 32;
#[cfg(target_arch = "wasm32")]
const MAX: usize = 20 + 2 * RAW + 8;
const CTX: [u8; 32] = [
    121, 220, 168, 0, 245, 178, 101, 151, 236, 179, 155, 124, 196, 135, 213, 37, 161, 21, 74, 29,
    102, 44, 183, 152, 133, 110, 140, 176, 232, 183, 193, 125,
];
#[repr(i32)]
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub enum Reject {
    Packet = 1,
    Header,
    Origin,
    Seam,
    Wet,
    Geometry,
    Footprint,
    Support,
    Occupied,
    Input,
}
type R<T> = Result<T, Reject>;
const fn check(v: bool, e: Reject) -> R<()> {
    if v {
        Ok(())
    } else {
        Err(e)
    }
}
fn u16l(p: &[u8], o: usize) -> u16 {
    u16::from_le_bytes(p[o..o + 2].try_into().unwrap())
}
fn i32l(p: &[u8], o: usize) -> i32 {
    i32::from_le_bytes(p[o..o + 4].try_into().unwrap())
}
fn i64l(p: &[u8], o: usize) -> i64 {
    i64::from_le_bytes(p[o..o + 8].try_into().unwrap())
}

#[derive(Clone)]
struct Window {
    axis: usize,
    half: i32,
    cells: Vec<[V; 4]>,
}
impl Window {
    fn parse(b: &[u8]) -> R<Self> {
        check(b.len() >= 20, Reject::Packet)?;
        let home = &b[..4] == b"RGH1";
        check(home || &b[..4] == b"RGW1", Reject::Packet)?;
        let np = if home {1} else {2};
        let axis = b[4] as usize;
        let row = b[5] as usize;
        let h = b[6] as usize;
        check(
            axis < 2
                && (8..=31).contains(&row)
                && (1..=4).contains(&h)
                && b[7] == 0
                && i32l(b, 16) == RAW as i32
                && b.len() == 20 + np * (RAW + h),
            Reject::Packet,
        )?;
        let rx = i64::from(i32l(b, 8));
        let rz = i64::from(i32l(b, 12));
        // Only this receipt has independent, already proven negative-side water clearance
        // including possible positive-side geometry on the otherwise-unloaded page.
        if home {check((rx,rz,axis,row,h) == (3,4,0,9,3), Reject::Header)?;}
        let p: Vec<_> = (0..np).map(|i| &b[20+i*RAW..20+(i+1)*RAW]).collect();
        for (i, s) in p.iter().enumerate() {
            let x = rx + if axis == 0 { i as i64 } else { 0 };
            let z = rz + if axis == 1 { i as i64 } else { 0 };
            check(
                (-2474993..=2474992).contains(&x) && (-2474993..=2474992).contains(&z),
                Reject::Origin,
            )?;
            check(
                &s[..8] == b"STRNATD1"
                    && s[8..40] == CTX
                    && s[40..44] == [0, 0, 41, 0]
                    && i32l(s, 60) == 10000
                    && s[64..68] == [32, 0, 0, 0],
                Reject::Header,
            )?;
            check(
                i64l(s, 44) == x * 400000 && i64l(s, 52) == z * 400000,
                Reject::Origin,
            )?;
        }
        let rec = |page: usize, i: usize| &p[page][68 + 32 * i..100 + 32 * i];
        for i in 0..if home {0} else {41} {
            let (a, b) = if axis == 0 {
                (i * 41 + 40, i * 41)
            } else {
                (40 * 41 + i, i)
            };
            check(rec(0, a) == rec(1, b), Reject::Seam)?;
        }
        let mut cells = Vec::new();
        for j in 0..np * h {
            let n = j as i32 - h as i32;
            let side = usize::from(n >= 0);
            let lon = if side == 0 { 40 + n } else { n } as usize;
            let (cx, cz) = if axis == 0 { (lon, row) } else { (row, lon) };
            check(b[20 + np * RAW + j] == 1, Reject::Wet)?; // worker's conservative actual water triangles + channels veto
            let mut corners = [V::default(); 4];
            for (k, v) in corners.iter_mut().enumerate() {
                let dx = k % 2;
                let dz = k / 2;
                let r = rec(side, (cz + dz) * 41 + cx + dx);
                check(
                    i32l(r, 4) == i32::MIN && u16l(r, 22) == 0 && r[30] == 0 && r[31] == 0,
                    Reject::Wet,
                )?;
                let (x, z) = if axis == 0 {
                    (n + dx as i32, dz as i32)
                } else {
                    (dx as i32, n + dz as i32)
                };
                *v = V(
                    f64::from(x) * 100.,
                    f64::from(i32l(r, 0)) / 100.,
                    f64::from(z) * 100.,
                );
                check(v.valid(), Reject::Geometry)?;
            }
            cells.push(corners);
        }
        Ok(Self {
            axis,
            half: h as i32,
            cells,
        })
    }
    fn bounds(&self, stage: u8) -> R<(f64, f64)> {
        check(stage == 0 || self.cells.len() == 2*self.half as usize, Reject::Packet)?;
        let d = f64::from(self.half) * 100.;
        match stage {
            0 => Ok((-d, 0.)),
            1 => Ok((-d, d)),
            2 => Ok((0., d)),
            _ => Err(Reject::Input),
        }
    }
    fn along(&self, p: V) -> (f64, f64) {
        if self.axis == 0 {
            (p.0, p.2)
        } else {
            (p.2, p.0)
        }
    }
    fn supports(&self, stage: u8, p: V) -> bool {
        let Ok((lo, hi)) = self.bounds(stage) else {
            return false;
        };
        let (long, trans) = self.along(p);
        let rad = RADIUS + SKIN;
        long >= lo + rad && long <= hi - rad && trans >= rad && trans <= 100. - rad
    }
    fn build(&self, stage: u8) -> R<World> {
        let (lo, hi) = self.bounds(stage)?;
        let mut solids = Vec::new();
        for (j, p) in self.cells.iter().enumerate() {
            let n = (j as i32 - self.half) * 100;
            if f64::from(n) < lo || f64::from(n) >= hi {
                continue;
            }
            // Original 100 m A03 face positions and diagonals, not 10 m C1 resampling.
            let bottom = p.iter().map(|v| v.1).fold(f64::INFINITY, f64::min) - 50.;
            for [a, b, c] in [[0, 2, 1], [1, 2, 3]] {
                let mut s = triangle(p[a], p[b], p[c], bottom);
                s.material = 1;
                solids.push(s);
            }
        }
        Ok(World::new(solids, vec![]))
    }
    fn initial(&self) -> V {
        let p = self.cells[0];
        let (u, v) = if self.axis == 0 {
            (0.1, 0.5)
        } else {
            (0.5, 0.1)
        };
        p[0] + (p[1] - p[0]) * u + (p[2] - p[0]) * v
    }
}
pub struct Walker {
    w: Window,
    world: World,
    actor: Controller,
    stage: u8,
    home: Option<Vec<u8>>,
}
impl Walker {
    pub fn from_verified_packet(packet: &[u8]) -> R<Self> {
        let w = Window::parse(packet)?;
        let world = w.build(0)?;
        let actor = Controller::spawn_near(&world, w.initial()).ok_or(Reject::Support)?;
        check(
            w.supports(0, actor.position()) && actor.contact_material(&world) == 1,
            Reject::Support,
        )?;
        Ok(Self {
            w,
            world,
            actor,
            stage: 0,
            home: (&packet[..4] == b"RGH1").then(||packet.to_vec()),
        })
    }
    pub fn attach(&mut self, full:&[u8])->R<()>{
        let h=self.home.as_ref().ok_or(Reject::Occupied)?;
        let w=Window::parse(full)?;
        check(&full[..4]==b"RGW1" && self.stage==0 && h[4..20+RAW]==full[4..20+RAW],Reject::Header)?;
        check(h[20+RAW..]==full[20+2*RAW..20+2*RAW+w.half as usize],Reject::Wet)?;
        let staged=w.build(1)?;
        check(w.supports(1,self.actor.position())
          && staged.free(self.actor.position(),self.actor.height)
          && self.actor.contact_material(&staged)==1,Reject::Support)?;
        self.world=staged;self.w=w;self.home=None;self.stage=1;Ok(())
    }
    pub fn switch(&mut self, stage: u8) -> R<()> {
        self.w.bounds(stage)?;
        check(
            self.w.supports(stage, self.actor.position()),
            Reject::Footprint,
        )?;
        let staged = self.w.build(stage)?;
        check(
            staged.free(self.actor.position(), self.actor.height)
                && self.actor.contact_material(&staged) == 1,
            Reject::Support,
        )?;
        self.world = staged;
        self.stage = stage;
        Ok(()) // not even a mutable borrow of actor
    }
    pub fn walk(&mut self, x: f64, z: f64) -> R<()> {
        check(
            [x, z].iter().all(|v| v.is_finite() && v.abs() <= 1.),
            Reject::Input,
        )?;
        let mut c = self.actor.clone();
        check(
            c.tick(
                &self.world,
                Input {
                    x,
                    z,
                    ..Input::default()
                },
            ),
            Reject::Support,
        )?;
        check(self.w.supports(self.stage, c.position()), Reject::Footprint)?;
        check(
            c.grounded()
                && c.recovery_count() == self.actor.recovery_count()
                && c.contact_material(&self.world) == 1,
            Reject::Support,
        )?;
        self.actor = c;
        Ok(())
    }
    pub fn sample(&self) -> [f64; 8] {
        let p = self.actor.position();
        [
            p.0,
            p.1,
            p.2,
            self.actor.ticks() as f64,
            self.actor.recovery_count() as f64,
            u8::from(self.actor.grounded()) as f64,
            self.actor.contact_material(&self.world) as f64,
            self.stage as f64,
        ]
    }
}
#[cfg(target_arch = "wasm32")]
thread_local! {static BUF:RefCell<Vec<u8>>=const{RefCell::new(Vec::new())};static LIVE:RefCell<Option<Walker>>=const{RefCell::new(None)};}
#[cfg(target_arch = "wasm32")]
#[no_mangle]
pub extern "C" fn rgw_buffer(len: usize) -> *mut u8 {
    if !(20..=MAX).contains(&len) {
        return core::ptr::null_mut();
    }
    BUF.with(|b| {
        let mut b = b.borrow_mut();
        b.resize(len, 0);
        b.as_mut_ptr()
    })
}
#[cfg(target_arch = "wasm32")]
fn rc(r: R<()>) -> i32 {
    r.map_or_else(|e| e as i32, |()| 0)
}
#[cfg(target_arch = "wasm32")]
#[no_mangle]
pub extern "C" fn rgw_open() -> i32 {
    rc(LIVE.with(|s| {
        let mut s = s.borrow_mut();
        check(s.is_none(), Reject::Occupied)?;
        *s = Some(BUF.with(|b| Walker::from_verified_packet(&b.borrow()))?);
        Ok(())
    }))
}
#[cfg(target_arch = "wasm32")]
#[no_mangle]
pub extern "C" fn rgw_switch(stage: u32) -> i32 {
    rc(LIVE.with(|s| {
        s.borrow_mut()
            .as_mut()
            .ok_or(Reject::Packet)?
            .switch(u8::try_from(stage).map_err(|_| Reject::Input)?)
    }))
}
#[cfg(target_arch = "wasm32")]
#[no_mangle]
pub extern "C" fn rgw_walk(x: f64, z: f64) -> i32 {
    rc(LIVE.with(|s| s.borrow_mut().as_mut().ok_or(Reject::Packet)?.walk(x, z)))
}
#[cfg(target_arch = "wasm32")]
#[no_mangle]
pub extern "C" fn rgw_sample(i: usize) -> f64 {
    LIVE.with(|s| {
        s.borrow()
            .as_ref()
            .and_then(|w| w.sample().get(i).copied())
            .unwrap_or(f64::NAN)
    })
}

#[cfg(target_arch="wasm32")]
#[no_mangle]
pub extern "C" fn rgx_attach()->i32 {
 rc(LIVE.with(|s| BUF.with(|b| s.borrow_mut().as_mut().ok_or(Reject::Packet)?.attach(&b.borrow()))))
}
#[cfg(target_arch="wasm32")]
#[no_mangle]
pub extern "C" fn rgx_eye(i:usize)->f64{
 LIVE.with(|s| s.borrow().as_ref().and_then(|w|{let v=w.actor.eye();[v.0,v.1,v.2].get(i).copied()}).unwrap_or(f64::NAN))
}
