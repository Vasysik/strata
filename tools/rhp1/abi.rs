// Safe per-instance retained result, copied by the host before any further call.
thread_local! { static OUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) }; }
#[no_mangle] pub extern "C" fn rhp1_request(x:i32,z:i32,reverse:i32)->i32{
    OUT.with(|b| b.borrow_mut().clear());
    if !(-2500..2500).contains(&x)||!(-2500..2500).contains(&z)||!(0..=1).contains(&reverse){return 1}
    match memory_region(x,z,reverse==1){
        Ok(bytes)=>{OUT.with(|b|*b.borrow_mut()=bytes);0},
        Err(e)=>{OUT.with(|b|*b.borrow_mut()=e.into_bytes());2},
    }
}
#[no_mangle] pub extern "C" fn rhp1_ptr()->*const u8{OUT.with(|b|b.borrow().as_ptr())}
#[no_mangle] pub extern "C" fn rhp1_len()->usize{OUT.with(|b|b.borrow().len())}
