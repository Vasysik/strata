use std::{env,fs,process::ExitCode};
use strata_a07_fixed_interior_proof_v1::proof;
fn run()->Result<bool,Box<dyn std::error::Error>>{
    let a:Vec<_>=env::args().skip(1).collect();
    if a.len()!=4{return Err("usage: MANIFEST.bin TERRAIN.bin RAW-HEAVY.json RAW-OVERLAY.json".into());}
    let result=proof(&fs::read(&a[0])?,&fs::read(&a[1])?,&fs::read(&a[2])?,&fs::read(&a[3])?)?;
    println!("{}",serde_json::to_string(&result)?);
    Ok(result["status"].as_str()==Some("PASS"))
}
fn main()->ExitCode{
    match run(){Ok(true)=>ExitCode::SUCCESS,Ok(false)=>ExitCode::FAILURE,Err(e)=>{eprintln!("REJECTED: {e}");ExitCode::FAILURE}}
}
