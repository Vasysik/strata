// QA fixture glue: uses A01's actual Manifest constructor, not a second codec.
use std::{env,fs};
use strata_core::{commitment,hex,Genesis,Manifest,LIMIT,VERTICAL_LIMIT};
fn main() {
    let a: Vec<_> = env::args().skip(1).collect();
    assert_eq!(a.len(),3);
    let g=fs::read(&a[0]).unwrap();
    let p=fs::read(&a[1]).unwrap();
    let m=Manifest::new(Genesis{namespace:*b"STRATA-S1-DEV001",
        seed:std::array::from_fn(|i|i as u8),generator:commitment(&g),
        parameters:commitment(&p),l:LIMIT,v:VERTICAL_LIMIT,final_epoch:6,revision:1}).unwrap();
    fs::write(&a[2],m.encode()).unwrap();
    assert_eq!(Manifest::decode(&fs::read(&a[2]).unwrap()).unwrap(),m);
    println!("{}",hex(&m.world_id().bytes()));
}
