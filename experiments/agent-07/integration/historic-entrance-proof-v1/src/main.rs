use std::{env,fs,process::ExitCode};
fn run()->Result<bool,Box<dyn std::error::Error>>{
 let a=env::args().skip(1).map(fs::read).collect::<std::io::Result<Vec<_>>>()?;
 if a.len()!=5{return Err("usage: MANIFEST WEST-C1 HOST-C1 ORIGINAL-BASE HISTORIC-OVERLAY".into());}
 let r=strata_a07_historic_entrance_proof_v1::proof(&a[0],[&a[1],&a[2]],&a[3],&a[4])?;
 println!("{}",serde_json::to_string(&r)?);Ok(r["status"]=="PASS")
}
fn main()->ExitCode{match run(){Ok(true)=>ExitCode::SUCCESS,Ok(false)=>ExitCode::FAILURE,Err(e)=>{eprintln!("REJECTED: {e}");ExitCode::FAILURE}}}
