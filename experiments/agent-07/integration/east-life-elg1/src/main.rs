fn main(){
 let p=std::env::args().nth(1).expect("ELP1 packet");let b=std::fs::read(p).expect("read packet");
 match strata_a07_east_life_elg1::packet(&b){Ok(v)=>{println!("{v}");if v["status"]!="PASS"{std::process::exit(1);}},Err(e)=>{eprintln!("{e}");std::process::exit(1);}}
}
