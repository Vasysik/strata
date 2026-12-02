use std::{env,fs,process::ExitCode};
fn run()->Result<bool,Box<dyn std::error::Error>>{
 let a=env::args().skip(1).map(fs::read).collect::<std::io::Result<Vec<_>>>()?;
 if a.len()!=4{return Err("usage: MANIFEST EAST-C1 RESERVE TWO-SECTION".into());}
 let v=strata_a07_east_large_wide_proof_v2::proof(&a[0],&a[1],&a[2],&a[3])?;
 println!("{}",serde_json::to_string(&v)?);Ok(v["status"]=="PASS")
}
fn main()->ExitCode{match run(){Ok(true)=>ExitCode::SUCCESS,Ok(false)=>ExitCode::FAILURE,Err(e)=>{eprintln!("REJECTED: {e}");ExitCode::FAILURE}}}
