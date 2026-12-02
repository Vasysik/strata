use std::{env,fs,process::ExitCode};
use strata_a07_successor_admission::{diagnostic_receipt, parse_hex, SourcePin};

fn run() -> Result<(),Box<dyn std::error::Error>> {
    let a=env::args().skip(1).collect::<Vec<_>>();
    if a.len()!=7 {
        return Err("Usage: strata-a07-successor-admission RAW.json CONTEXT ZIP_SHA256 ASSIGNMENTS_SHA256 PARCEL NATURE_SHA256 RAW_SHA256".into());
    }
    let raw=fs::read(&a[0])?;
    let pin=SourcePin{
        context:parse_hex(&a[1])?, archive_sha256:parse_hex(&a[2])?,
        assignments_sha256:parse_hex(&a[3])?, parcel:parse_hex(&a[4])?,
        nature_sha256:parse_hex(&a[5])?, raw_sha256:parse_hex(&a[6])?,
    };
    println!("{}",diagnostic_receipt(&raw,&pin)?);
    Ok(())
}

fn main() -> ExitCode {
    if let Err(e)=run() { eprintln!("FAIL: {e}"); ExitCode::FAILURE } else { ExitCode::SUCCESS }
}
