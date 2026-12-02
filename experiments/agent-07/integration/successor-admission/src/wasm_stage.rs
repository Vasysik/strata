use crate::pilot_stage::{PilotStage, MAX_PACKET};
use std::cell::RefCell;
use std::ptr;

#[derive(Default)]
struct State {
    bytes: Vec<u8>,
    stage: PilotStage,
}

thread_local! {
    static STATE: RefCell<State> = RefCell::new(State::default());
}

#[no_mangle]
pub extern "C" fn a07_successor_reserve(size:u32)->*mut u8 {
    if size==0 || size as usize>MAX_PACKET {return ptr::null_mut();}
    STATE.with(|s| {
        let mut s=s.borrow_mut();
        s.bytes.clear();
        s.bytes.resize(size as usize,0);
        s.bytes.as_mut_ptr()
    })
}

#[no_mangle]
pub extern "C" fn a07_successor_prepare()->u32 {
    STATE.with(|s| {
        let mut s=s.borrow_mut();
        let data=std::mem::take(&mut s.bytes);
        u32::from(s.stage.prepare(&data).is_err())
    })
}

fn control(f:impl FnOnce(&mut PilotStage)->crate::Result<()>)->u32 {
    STATE.with(|s| u32::from(f(&mut s.borrow_mut().stage).is_err()))
}

#[no_mangle]
pub extern "C" fn a07_successor_validate(revision:u32)->u32 {
    control(|s|s.validate(revision))
}
#[no_mangle]
pub extern "C" fn a07_successor_commit(revision:u32)->u32 {
    control(|s|s.commit(revision))
}
#[no_mangle]
pub extern "C" fn a07_successor_abort(revision:u32)->u32 {
    control(|s|s.abort(revision))
}
#[no_mangle]
pub extern "C" fn a07_successor_rollback(revision:u32)->u32 {
    control(|s|s.rollback(revision))
}
#[no_mangle]
pub extern "C" fn a07_successor_seal(revision:u32)->u32 {
    control(|s|s.seal(revision))
}
#[no_mangle]
pub extern "C" fn a07_successor_advance(elapsed_ns:u64,x:f64,z:f64,flags:u32)->u32 {
    control(|s|s.advance(elapsed_ns,x,z,flags))
}
#[no_mangle]
pub extern "C" fn a07_successor_read(field:u32)->f64 {
    STATE.with(|s|s.borrow().stage.read(field))
}
