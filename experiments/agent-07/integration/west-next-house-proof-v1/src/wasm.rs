use crate::{packet,MAX_PACKET};
use std::cell::RefCell;
use std::ptr;

#[derive(Default)]
struct State{ input:Vec<u8>, output:Vec<u8> }
thread_local!{static STATE:RefCell<State>=RefCell::new(State::default());}

#[no_mangle]
pub extern "C" fn a07_west_next_house_reserve(n:u32)->*mut u8{
    if n==0 || n as usize>MAX_PACKET{return ptr::null_mut();}
    STATE.with(|cell| {
        let mut s=cell.borrow_mut();
        s.output.clear();
        s.input.clear();
        s.input.resize(n as usize,0);
        s.input.as_mut_ptr()
    })
}
#[no_mangle]
pub extern "C" fn a07_west_next_house_verify()->u32{
    STATE.with(|cell| {
        let mut s=cell.borrow_mut();
        let data=std::mem::take(&mut s.input);
        let (r,value)=match packet(&data){
            Ok(v)=>(0,v),
            Err(e)=>(1,serde_json::json!({"status":"REJECTED","reason":e})),
        };
        s.output=serde_json::to_vec(&value).expect("serializable proof");
        r
    })
}
#[no_mangle]
pub extern "C" fn a07_west_next_house_result_len()->u32{
    STATE.with(|s|s.borrow().output.len() as u32)
}
#[no_mangle]
pub extern "C" fn a07_west_next_house_result_ptr()->*const u8{
    STATE.with(|s|s.borrow().output.as_ptr())
}
