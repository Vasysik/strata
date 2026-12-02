//! A10 read-only projection of actual A01 decoded DEV plans for exploration/QA.
//! The renderer and physics independently admit the original bytes, not this DTO.
use std::{fmt::Write as _,fs};
use strata_core::{hex,Hash};
use strata_math::{Aabb,Vec3};
use strata_world::records::development::{DevelopmentContext,DevelopmentPlan};
fn err(e:impl std::fmt::Debug)->String{format!("{e:?}")}
fn read(p:&str,max:u64)->Result<Vec<u8>,String>{if fs::metadata(p).map_err(err)?.len()>max{return Err("input limit".into());}fs::read(p).map_err(err)}
fn xyz(v:Vec3)->[i64;3]{[v.x,v.y,v.z]}
fn id(v:Hash)->String{format!("\"{}\"",hex(&v))}
fn bounds(b:Aabb)->String{format!(r#""min":{:?},"max":{:?}"#,xyz(b.min),xyz(b.max))}
fn main()->Result<(),String>{
 let a:Vec<_>=std::env::args().skip(1).collect();
 if a.len()!=5{return Err("usage: city-project CONTEXT CITY GRAMMAR PLAN BRIEF".into());}
 let ctx=DevelopmentContext::decode(&read(&a[0],232)?).map_err(err)?;
 ctx.verify_inputs(&read(&a[1],64<<20)?,&read(&a[2],2<<20)?).map_err(err)?;
 let raw=read(&a[3],8<<20)?;
 let dev=DevelopmentPlan::decode(&raw,&ctx).map_err(err)?;
 dev.verify_brief(&read(&a[4],2<<20)?).map_err(err)?;
 if dev.encode(&ctx).map_err(err)?!=raw{return Err("roundtrip".into());}
 let hash=dev.hash(&ctx).map_err(err)?;
 let p=dev.plan;
 let mut out=format!(r#"{{"contextId":{},"sourceHash":{},"building":{},"parcel":{},"construction":{},"sourceBuilding":{},"stateEvent":{},"origin":{:?},"bounds":{{{}}},"floors":{},"components":{},"rooms":["#,
 id(ctx.manifest().world_id().bytes()),id(hash),id(p.id),id(p.parcel),id(p.history),id(dev.source_building),id(dev.state_event),xyz(p.origin),bounds(p.bounds),p.floors,p.components.len());
 for (i,c) in p.rooms.iter().enumerate(){if i>0{out.push(',');}write!(out,r#"{{"id":{},{}}}"#,id(c.id),bounds(c.bounds)).map_err(err)?;}
 out.push_str(r#"],"portals":["#);
 for (i,v) in p.portals.iter().enumerate(){if i>0{out.push(',');}write!(out,r#"{{"id":{},"from":{},"to":{},"kind":{},"blocked":{},"waypoints":{:?}}}"#,id(v.id),id(v.from),id(v.to),v.kind,v.blocked,v.waypoints.iter().copied().map(xyz).collect::<Vec<_>>()).map_err(err)?;}
 out.push_str("]}");println!("{out}");Ok(())
}
