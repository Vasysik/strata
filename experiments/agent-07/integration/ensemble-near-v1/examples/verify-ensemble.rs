//! Independent native test of exactly the same four original AGC3 packets.
use serde_json::{json,Value};
use std::{env,fs,path::Path,process::ExitCode};
use strata_a07_ensemble_near_v1::near::EnsembleStage;
use strata_core::{commitment,hex};

type R<T>=Result<T,Box<dyn std::error::Error>>;
const NS:u64=16_666_667;

fn pose(s:&EnsembleStage)->[f64;12]{std::array::from_fn(|i|s.read(i as u32))}

fn cold(b:&[u8])->R<EnsembleStage>{
    let mut s=EnsembleStage::default();
    s.prepare(b)?;s.validate(1)?;s.commit(1)?;
    if s.read(8)!=0. {return Err("unsealed native state leaked".into());}
    s.seal(1)?;
    Ok(s)
}

fn route(packet:&[u8],path:&Path,sha:&str,count:usize)->R<Value>{
    let bytes=fs::read(path)?;
    if hex(&commitment(&bytes))!=sha{return Err("wrong actual native route source".into());}
    let v:Value=serde_json::from_slice(&bytes)?;
    let owner=v.get("decision").or_else(||v.get("validation")).ok_or("route owner absent")?;
    let points=owner["proposed_walk_waypoints_xz_numerator_y_cm"].as_array().ok_or("missing route")?;
    if points.len()!=count{return Err("wrong route length".into());}
    let mut s=cold(packet)?;
    let start=pose(&s);
    let mut distance=0.;
    let mut hmax=0.0f64;
    let mut vmax=0.0f64;
    for (j,p) in points.iter().enumerate(){
        let n=|k:usize|p[k].as_i64().map(|n|n as f64).ok_or("invalid route ordinate");
        let target=[n(0)?/1e8,n(2)?/100.,n(1)?/1e8];
        let role=p[3].as_str().ok_or("missing way role")?;
        let mut complete=false;
        let mut stall=0;
        for _ in 0..1000 {
            let prev=pose(&s);
            let d=[target[0]-prev[0],target[2]-prev[2]];
            let len=d[0].hypot(d[1]);
            if len<=0.075 {
                let tol=if role.ends_with("-hall")||role.ends_with("-landing")||role=="flight-exit"{0.045}else{0.33};
                complete=(prev[1]-target[1]).abs()<=tol&&prev[3]==1.;
                break;
            }
            s.advance(NS,0.58*d[0]/len,0.58*d[1]/len,0)?;
            let cur=pose(&s);
            let step=(cur[0]-prev[0]).hypot(cur[2]-prev[2]);
            let vertical=(cur[1]-prev[1]).abs();
            if cur[6]!=0. || cur[7]!=0. || step>0.065 || vertical>0.321 {
                return Err(format!("native source route movement invalid at {j} {role}: {cur:?}").into());
            }
            distance+=step;hmax=hmax.max(step);vmax=vmax.max(vertical);
            stall=if step<0.0007{stall+1}else{0};
            if stall>=30{break;}
        }
        if !complete{return Err(format!("native actual route blocker {j} {role}, feet {:?}, target {target:?}",pose(&s)).into());}
    }
    Ok(json!({"visited":count,"begin":start,"end":pose(&s),"length":distance,"maxHorizontalTick":hmax,"maxVerticalTick":vmax}))
}

fn run()->R<Value>{
    let a:Vec<_>=env::args().skip(1).collect();
    if a.len()!=2{return Err("usage: PACKETS_DIR RAW_PARCELS_DIR".into());}
    let base=Path::new(&a[0]);
    let raw=Path::new(&a[1]);
    let mut s=cold(&fs::read(base.join("west-core.agc3"))?)?;
    let start=pose(&s);
    let d=40.0f64.hypot(10.);
    for _ in 0..280{s.advance(NS,40./d,10./d,0)?;}
    let overlap=pose(&s);
    if !(-999.65..=-970.35).contains(&overlap[0])||overlap[6]!=0.{return Err("no native walk into overlap".into());}
    s.prepare(&fs::read(base.join("middle-core.agc3"))?)?;
    s.validate(2)?;s.commit(2)?;
    if pose(&s)!=overlap{return Err("provisional native position leaked".into());}
    s.seal(2)?;
    let replaced=pose(&s);
    if overlap[..4]!=replaced[..4] || overlap[5..8]!=replaced[5..8] {
        return Err("native hot swap changed physical pose or tick count".into());
    }
    for _ in 0..180{s.advance(NS,40./d,10./d,0)?;}
    let after=pose(&s);
    if (after[0]-replaced[0]).hypot(after[2]-replaced[2])<=2. || after[6]!=0. || after[7]!=0. {
        return Err("native walk did not continue after hot swap".into());
    }
    let heavy=route(&fs::read(base.join("middle-heavy.agc3"))?,
        &raw.join("6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f.json"),
        "2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14",158)?;
    let civic=route(&fs::read(base.join("east-civic.agc3"))?,
        &raw.join("4222fff6559427a60d6bcbad726c880cb27f2edbae7ef89abcd055ca4210a096.json"),
        "4c41938688561ff2e901ccc488a0c14a3f97d4242ccf2a74e937d1be0a706f4e",19)?;
    Ok(json!({"status":"PASS","core":{"start":start,"overlap":overlap,"replaced":replaced,"after":after},"heavy":heavy,"civic":civic}))
}

fn main()->ExitCode{
    match run(){Ok(v)=>{println!("{v}");ExitCode::SUCCESS},Err(e)=>{eprintln!("FAIL: {e}");ExitCode::FAILURE}}
}
