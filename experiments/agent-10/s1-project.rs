//! Read-only browser DTO projection using A01's actual C1 codecs.
use std::{fmt::Write as _,fs};
use strata_core::{hex,Hash,Manifest};
use strata_math::{Aabb,Vec3};
use strata_world::records::{BuildingPlan,Collider,TerrainTile,HistoryGraph,ParcelPlan};
fn read(p:&str,max:u64)->Result<Vec<u8>,String>{
    if fs::metadata(p).map_err(err)?.len()>max{return Err("input limit".into());}
    fs::read(p).map_err(err)
}
fn err(e:impl std::fmt::Debug)->String{format!("{e:?}")}
fn xyz(v:Vec3)->[i64;3]{[v.x,v.y,v.z]}
fn id(v:Hash)->String{format!("\"{}\"",hex(&v))}
fn bounds(b:Aabb)->String{format!(r#""min":{:?},"max":{:?}"#,xyz(b.min),xyz(b.max))}
fn main()->Result<(),String>{
    let a:Vec<_>=std::env::args().skip(1).collect();
    if !(8..=73).contains(&a.len()){return Err("usage: s1-project MANIFEST GENERATOR PARAMS BUILDING COLLIDERS_PACK PARCEL HISTORY TILE...".into());}
    let max=64*1024*1024;
    let m=Manifest::decode(&read(&a[0],160)?).map_err(err)?;
    m.verify_generator(&read(&a[1],max)?).map_err(err)?;
    m.verify_parameters(&read(&a[2],max)?).map_err(err)?;
    let b=BuildingPlan::decode(&read(&a[3],max)?,&m).map_err(err)?;
    let parcel=ParcelPlan::decode(&read(&a[5],max)?,&m).map_err(err)?;
    let graph=HistoryGraph::decode(&read(&a[6],max)?,&m).map_err(err)?;
    // Optional second frozen C1 regional graph supplies cross-region predecessors.
    let (extra,tile_start)=if a.get(7).map(String::as_str)==Some("--history-extra"){
        let path=a.get(8).ok_or("missing extra HistoryGraph")?;
        let g=HistoryGraph::decode(&read(path,max)?,&m).map_err(err)?;
        if g.region==graph.region||g.final_epoch!=graph.final_epoch{return Err("extra HistoryGraph scope mismatch".into());}
        (Some(g),9)
    }else{(None,7)};
    if !(1..=64).contains(&(a.len()-tile_start)){return Err("tile count".into());}
    let source=b.hash(&m).map_err(err)?;
    let world=m.world_id().bytes();
    if b.parcel!=parcel.id||b.history!=parcel.history||b.typology!=1||b.floors!=9||graph.region!=parcel.region||graph.final_epoch!=m.genesis().final_epoch||!graph.events.iter().any(|e|e.id==b.history&&e.parcel==Some(parcel.id)){
        return Err("A04/A05 canonical lineage mismatch".into());
    }
    let mut out=format!(r#"{{"worldId":{},"origin":{:?},"horizontalLimit":{},"verticalLimit":{},"finalEpoch":{},"building":{},"parcel":{},"history":{},"historyGraphHash":{},"plan":{{"worldId":{},"sourceHash":{},"origin":{:?},"bounds":{{{}}},"components":["#,
        id(world),xyz(b.origin),m.genesis().l,m.genesis().v,m.genesis().final_epoch,id(b.id),id(b.parcel),id(b.history),id(graph.hash(&m).map_err(err)?),id(world),id(source),xyz(b.origin),bounds(b.bounds));
    for (i,c) in b.components.iter().enumerate(){if i>0{out.push(',');}write!(out,r#"{{"id":{},"material":{},{}}}"#,id(c.id),c.material as u16,bounds(c.bounds)).map_err(err)?;}
    out.push_str(r#"],"rooms":["#);
    for (i,c) in b.rooms.iter().enumerate(){if i>0{out.push(',');}write!(out,r#"{{"id":{},{}}}"#,id(c.id),bounds(c.bounds)).map_err(err)?;}
    out.push_str(r#"],"portals":["#);
    for (i,p) in b.portals.iter().enumerate(){if i>0{out.push(',');}write!(out,r#"{{"id":{},"from":{},"to":{},{}, "kind":{},"blocked":{},"waypoints":{:?}}}"#,id(p.id),id(p.from),id(p.to),bounds(p.opening),p.kind,p.blocked,p.waypoints.iter().copied().map(xyz).collect::<Vec<_>>()).map_err(err)?;}
    out.push_str(r#"]},"colliders":["#);
    let pack=read(&a[4],max)?;let mut pos=0;let mut count=0;
    while pos<pack.len(){
        let end=pos+4;
        let n=u32::from_le_bytes(pack.get(pos..end).ok_or("truncated pack")?.try_into().map_err(err)?) as usize;
        let tail=end.checked_add(n).ok_or("pack overflow")?;
        let c=Collider::decode(pack.get(end..tail).ok_or("truncated collider")?,&m).map_err(err)?;
        if c.source_hash!=source||c.origin!=b.origin||c.shape!=0||!c.vertices.is_empty(){return Err("A05 collider mismatch".into());}
        if count>0{out.push(',');}count+=1;if count>65536{return Err("collider limit".into());}
        write!(out,r#"{{"id":{},"component":{},"sourceHash":{},"origin":{:?},"shape":0,{},"vertices":[]}}"#,id(c.id),id(c.component),id(c.source_hash),xyz(c.origin),bounds(c.bounds)).map_err(err)?;
        pos=tail;
    }
    if count!=b.components.len(){return Err("component/collider count mismatch".into());}
    out.push_str(r#"],"tiles":["#);
    for (i,p) in a[tile_start..].iter().enumerate(){
        let t=TerrainTile::decode(&read(p,1057)?,&m).map_err(err)?;
        if t.layer!=1||t.epoch!=m.genesis().final_epoch{return Err("A03 engineered tile required".into());}
        if i>0{out.push(',');}
        write!(out,r#"{{"worldId":{},"sourceHash":{},"chunk":[{},{}],"origin":{:?},"epoch":{},"layer":{},"stepCm":{},"material":{},"heights":{:?}}}"#,id(world),id(t.hash(&m).map_err(err)?),t.chunk.cx,t.chunk.cz,xyz(t.origin),t.epoch,t.layer,t.step_cm,t.material as u16,t.heights).map_err(err)?;
    }
    out.push_str(r#"],"canonicalEvents":["#);
    for (i,e) in graph.events.iter().chain(extra.iter().flat_map(|g|g.events.iter())).enumerate(){
        if i>0{out.push(',');}
        let preds=e.predecessors.iter().copied().map(id).collect::<Vec<_>>().join(",");
        write!(out,r#"{{"id":{},"epoch":{},"stage":{},"kind":{},"subject":{},"anchor":{:?},"predecessors":[{}],"cause":{},"parcel":{},"maintenance":{},"abandoned":{}}}"#,id(e.id),e.epoch,e.stage,e.kind,id(e.subject),xyz(e.anchor),preds,e.cause,e.parcel.map(id).unwrap_or_else(||"null".into()),e.maintenance,e.abandoned).map_err(err)?;
    }
    out.push_str("]}");println!("{out}");Ok(())
}
