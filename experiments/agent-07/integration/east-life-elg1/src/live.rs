//! A persistent player, not a route player. No reset-position or scripted motion API.
use super::{admit,fields,Controller,Input,World};
use std::cell::RefCell;
#[derive(Default)]
struct Live { bytes: Vec<u8>, active: Option<(World, Controller)> }
thread_local!{ static LIVE: RefCell<Live> = RefCell::new(Live::default()); }
#[no_mangle] pub extern "C" fn elg_live_reserve(n:u32)->*mut u8 {
    LIVE.with(|s|{let mut s=s.borrow_mut();s.active=None;s.bytes.clear();
        if n==0 || n as usize>super::MAX_PACKET{return std::ptr::null_mut();}
        s.bytes.resize(n as usize,0);s.bytes.as_mut_ptr()})
}
#[no_mangle] pub extern "C" fn elg_live_enter()->u32 {
    LIVE.with(|s|{let mut s=s.borrow_mut();s.active=None;
        let b=std::mem::take(&mut s.bytes);
        let Ok([m,t0,t1,d])=fields(&b) else{return 1};
        let Ok((w,c,_,_,_))=admit(m,[t0,t1],d) else{return 2};
        s.active=Some((w,c));0})
}
#[no_mangle] pub extern "C" fn elg_live_tick(x:f64,z:f64,climb:f64,flags:u32)->u32 {
    if !x.is_finite()||!z.is_finite()||!climb.is_finite()||x*x+z*z>1.00001||climb.abs()>1.0||flags & !15 != 0 {return 1}
    LIVE.with(|s|{let mut s=s.borrow_mut();
        let Some((w,c))=s.active.as_mut() else{return 2};
        let ok=c.tick(w,Input{x,z,climb,sprint:flags&1!=0,crouch:flags&2!=0,jump:flags&4!=0});
        if !ok||c.recovery_count()!=0{s.active=None;return 3}
        let feet=c.position();if !(400.5..599.5).contains(&feet.0)||!(200.5..299.5).contains(&feet.2){s.active=None;return 4} 0})
}
#[no_mangle] pub extern "C" fn elg_live_read(i:u32)->f64 {
    LIVE.with(|s|{let s=s.borrow();let Some((w,c))=s.active.as_ref() else{return f64::NAN};
        let p=c.position();let e=c.eye();match i{0=>p.0,1=>p.1,2=>p.2,3=>e.0,4=>e.1,5=>e.2,
        6=>c.ticks() as f64,7=>c.recovery_count() as f64,8=>c.grounded() as u8 as f64,
        9=>c.contact_material(w) as f64,_=>f64::NAN}})
}
