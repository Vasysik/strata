use std::{env,fs,process::ExitCode};
fn run()->Result<bool,Box<dyn std::error::Error>>{
    let a=env::args().skip(1).map(fs::read).collect::<std::io::Result<Vec<_>>>()?;
    if a.len()!=8{return Err("usage: MANIFEST TILE-WEST TILE-NORTH TILE-TARGET TILE-EAST CUT LOWER UPPER".into());}
    let r=strata_a07_hillside_cut_proof_v1::proof(&a[0],[&a[1],&a[2],&a[3],&a[4]],&a[5],&a[6],&a[7])?;
    println!("{}",serde_json::to_string(&r)?);
    Ok(r["status"]=="PASS")
}
fn main()->ExitCode{match run(){Ok(true)=>ExitCode::SUCCESS,Ok(false)=>ExitCode::FAILURE,Err(e)=>{eprintln!("REJECTED: {e}");ExitCode::FAILURE}}}
