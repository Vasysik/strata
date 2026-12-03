//! A10 integration policy for the source terrain page. All pixels from the
//! pinned A06 strata_decay::atlas; all moisture from the real A03 query.
//! No historical claims, plan binding, canonical IDs or geometry generation.
use std::{env,fs,path::Path};
use strata_core::{commitment,hex,Manifest};
use strata_a03_c1::{basin,produce_query};
use strata_world::records::TerrainRequest;
use strata_decay::{atlas,Exposure,VISUAL_VERSION};
fn main()->Result<(),Box<dyn std::error::Error>>{
 let a:Vec<_>=env::args().skip(1).collect();
 if a.len()!=9{return Err("usage: terrain-art manifest generator params context city x z out exposure".into());}
 let raw=fs::read(&a[0])?;
 let m=Manifest::decode(&raw).map_err(|e|format!("{e:?}"))?;
 m.verify_generator(&fs::read(&a[1])?).map_err(|e|format!("{e:?}"))?;
 m.verify_parameters(&fs::read(&a[2])?).map_err(|e|format!("{e:?}"))?;
 let context=fs::read(&a[3])?;let city=fs::read(&a[4])?;
 if context.len()!=232||context[..8]!=*b"STRDEV01"||context[8..168]!=raw||context[168..200]!=commitment(&city){return Err("development commitments".into());}
 let x:i64=a[5].parse()?;let z:i64=a[6].parse()?;let exposure:u16=a[8].parse()?;
 let terrain=basin(&m).map_err(|e|format!("{e:?}"))?;
 let q=produce_query(&m,&terrain,TerrainRequest{x,z,epoch:m.genesis().final_epoch,layer:0},None).map_err(|e|format!("{e:?}"))?;
 let record=q.encode(&m).map_err(|e|format!("{e:?}"))?;
 let hash=q.hash(&m).map_err(|e|format!("{e:?}"))?;
 let mut seed_input=b"STRATA/a10-terrain-art/dev-v1\0".to_vec();
 seed_input.extend_from_slice(&m.world_id().bytes());seed_input.extend_from_slice(&hash);
 let seed=u64::from_le_bytes(commitment(&seed_input)[..8].try_into()?);
 // Unknown natural-surface age/maintenance: neutral visual inputs, not history.
 let visual=Exposure{age_years:0,moisture:q.sample.moisture,exposure,maintenance:1000,abandoned:false};
 let art=atlas(seed,[visual;3]).map_err(|e|format!("{e:?}"))?;
 let out=Path::new(&a[7]);fs::create_dir(out)?;
 fs::write(out.join("albedo.rgba"),&art.rgba)?;fs::write(out.join("roughness.r8"),&art.roughness)?;
 fs::write(out.join("source-terrain-query.c1"),&record)?;
 let receipt=format!(r#"{{"scope":"terrain-v1","canonicalWorld":false,"sourceWorld":"{}","sourceCitySha256":"{}","descriptorSha256":"{}","sourceHashes":[],"row":2,"albedo":"terrain/albedo.rgba","roughness":"terrain/roughness.r8","albedoSha256":"{}","roughnessSha256":"{}","querySha256":"{}","terrainSource":"{}","positionCm":[{},{}],"moisture":{},"exposure":{},"visualAge":0,"visualMaintenance":1000,"visualAbandoned":false,"visualVersion":{},"seed":"{}","policy":"A10 integration, exact A06 atlas v3, actual A03 natural query; neutral visual-only unknown history, pending A06/A00 review"}}"#,
 hex(&m.world_id().bytes()),hex(&commitment(&city)),hex(&commitment(&context)),hex(&commitment(&art.rgba)),hex(&commitment(&art.roughness)),hex(&commitment(&record)),hex(&hash),x,z,q.sample.moisture,exposure,VISUAL_VERSION,seed);
 fs::write(out.join("receipt.json"),receipt+"\n")?;
 Ok(())
}
