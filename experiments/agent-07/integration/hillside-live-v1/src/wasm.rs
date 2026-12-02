use crate::{HillsideStage,MAX_PACKET};
use std::{cell::RefCell,ptr};
#[derive(Default)]
struct State{packet:Vec<u8>,stage:HillsideStage}
thread_local!{static STATE:RefCell<State>=RefCell::new(State::default());}
#[no_mangle]
pub extern "C" fn a07_hillside_live_reserve(n:u32)->*mut u8{
    STATE.with(|s|{
        let mut s=s.borrow_mut();
        s.packet.clear();
        if n==0||n as usize>MAX_PACKET{return ptr::null_mut();}
        s.packet.resize(n as usize,0);
        s.packet.as_mut_ptr()
    })
}
#[no_mangle]
pub extern "C" fn a07_hillside_live_prepare()->u32{
    STATE.with(|s|{
        let mut s=s.borrow_mut();
        let packet=std::mem::take(&mut s.packet);
        s.stage.prepare(&packet).is_err() as u32
    })
}
fn action(f:impl FnOnce(&mut HillsideStage)->crate::Result<()>)->u32{
    STATE.with(|s|f(&mut s.borrow_mut().stage).is_err() as u32)
}
#[no_mangle]
pub extern "C" fn a07_hillside_live_validate(r:u32)->u32{action(|s|s.validate(r))}
#[no_mangle]
pub extern "C" fn a07_hillside_live_commit(r:u32)->u32{action(|s|s.commit(r))}
#[no_mangle]
pub extern "C" fn a07_hillside_live_abort(r:u32)->u32{action(|s|s.abort(r))}
#[no_mangle]
pub extern "C" fn a07_hillside_live_rollback(r:u32)->u32{action(|s|s.rollback(r))}
#[no_mangle]
pub extern "C" fn a07_hillside_live_seal(r:u32)->u32{action(|s|s.seal(r))}
#[no_mangle]
pub extern "C" fn a07_hillside_live_advance(n:u64,x:f64,z:f64,flags:u32)->u32{action(|s|s.advance(n,x,z,flags))}
#[no_mangle]
pub extern "C" fn a07_hillside_live_read(k:u32)->f64{STATE.with(|s|s.borrow().stage.read(k))}
