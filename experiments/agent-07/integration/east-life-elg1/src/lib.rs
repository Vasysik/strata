//! Fixed snapshot proof on the real east road. Optional ELG1 source inputs only.
use serde_json::{json,Value};
use std::collections::BTreeSet;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,Controller,Input,V,World};
use strata_core::{commitment,Manifest};
use strata_world::records::TerrainTile as C1Terrain;
type R<T>=Result<T,&'static str>;
const FRAME:Frame=Frame{origin:[0;3],horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
const MAX_PACKET:usize=160000;
const MODELS:[(&str,&str,usize);3]=[
 ("continue","d9cce8f26021802365177fdddfb376ded345d85dbefc39ffe0e1c69ab4218b7c",41),
 ("freeze-annex","f2f46abfa33f56f5b5485e58fbd81337f3967257a4bf6a81701f6d21c92fb6fd",33),
 ("retire","d72a7dff15086535feb151c5367e1cc6c6cfe8a59f7aca8967ea474e034ac538",107),
];
const TILES:[(&str,&str);2]=[
 ("2bafc8b2619ab37816da87985645d0d318fe7bc95a7662a78956223a4665389b","011fb0546184052b5a53e621eb20e80237e2f382a24dacf6804f524003aad645"),
 ("c1d038612c153d759684fb6ae9f18fb521c14cb8c583edf5f99b519414020bd9","c8ff6afe57fb90a8ae9de0edeecc2f3b0b8cff7918b1707cbcffca945686e5a2"),
];
fn id(s:&str)->R<Id>{
 if s.len()!=64||!s.bytes().all(|c|c.is_ascii_digit()||(b'a'..=b'f').contains(&c)){return Err("bad hash");}
 let mut v=[0;32];for (i,x) in v.iter_mut().enumerate(){*x=u8::from_str_radix(&s[i*2..i*2+2],16).map_err(|_|"bad hash")?}Ok(v)
}
fn sid(v:&Value)->R<Id>{id(v.as_str().ok_or("hash expected")?)}
fn pair(v:&Value)->R<[i64;2]>{let a=v.as_array().filter(|a|a.len()==2).ok_or("pair expected")?;
 Ok([a[0].as_i64().ok_or("integer")?,a[1].as_i64().ok_or("integer")?])}
fn terrain(manifest:&[u8],raw:[&[u8];2])->R<World>{
 if commitment(manifest)!=id("f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1")?{return Err("wrong local C1 manifest")}
 let m=Manifest::decode(manifest).map_err(|_|"invalid original manifest")?;
 if m.world_id().bytes()!=id("c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f")?{return Err("wrong local world ID")}
 let mut tiles=vec![];
 for (i,(b,p)) in raw.into_iter().zip(TILES).enumerate(){
  if commitment(b)!=id(p.0)?{return Err("wrong source C1 tile");}
  let t=C1Terrain::decode(b,&m).map_err(|_|"bad C1 tile")?;
  if t.hash(&m).map_err(|_|"tile hash")?!=id(p.1)?||t.encode(&m).map_err(|_|"tile encode")?!=b||
    t.chunk.cx!=4+i as i64||t.chunk.cz!=2||t.epoch!=6||t.layer!=0||t.material as u16!=1{return Err("wrong original tile bounds");}
  tiles.push(TerrainTile{chunk:[t.chunk.cx,t.chunk.cz],origin:[t.origin.x,t.origin.y,t.origin.z],source_hash:id(p.1)?,
     step_cm:t.step_cm,heights:t.heights.try_into().map_err(|_|"unexpected tile size")?,material:1,layer:0,epoch:6});
 }
 World::from_verified_successor_terrain(FRAME,&tiles).map_err(|_|"terrain not admitted")
}
fn pos(V(x,y,z):V)->[f64;3]{[x,y,z]}
type Stop = Option<(String,Value,f64,[i64;2])>;
fn admit(manifest:&[u8],tiles:[&[u8];2],data:&[u8])->R<(World,Controller,&'static str,usize,Stop)>{
 let (p,_,count)=*MODELS.iter().find(|q|id(q.1)==Ok(commitment(data))).ok_or("unknown ELG1 model")?;
 let d:Value=serde_json::from_slice(data).map_err(|_|"bad ELG1")?;
 if d["policy"]!=p||d["parcel"]!="08e1e087f1291b219f19a4ab8bb5a46c565dd1c0014b2685f3ce39ffa4447179"||
    d["source_rows"]["L"]["row"][8]!="50000,28750;49000,28750" {return Err("wrong owner/road");}
 let ctx=sid(&d["context"])?;let mut source=BTreeSet::new();let mut prisms=vec![];
 let neg_probe=if p=="freeze-annex"{Some(&d["route_witness"]["old_hall_to_annex"])}
  else if p=="retire"{Some(&d["route_witness"]["front_to_old_hall"])}else{None};
 let mut contact=None;
 for (k,b) in d["world_solids"].as_object().filter(|o|o.len()==count).ok_or("untrusted roster")?{
  let row=&b["solid"]; let corners=row["corners_xz_numerator_cm"].as_array().filter(|a|a.len()==4).ok_or("bad corners")?;
  let c=[pair(&corners[0])?,pair(&corners[1])?,pair(&corners[2])?,pair(&corners[3])?];
  let h=pair(&row["y_range_cm"])?;
  let ss=if b["owner"]["source"]=="ED1/A00"{sid(&d["source_phase_sha256"])?}else if b["owner"]["source"]=="ELG1-explicit-retire"{sid(&d["event"])?}else{return Err("unbound source");};
  if b["owner"]["parcel"]!=d["parcel"]||row["xz_denominator"]!=1000000||row["kind"]!="extruded-quad-xzy"{return Err("unknown coordinate/shape owner");}
  if neg_probe.is_some_and(|v|v["blocked_by"].as_array().is_some_and(|a|a.len()==1&&a[0]==*k)){
   contact=Some((k.clone(),row["role"].clone(),c.into_iter().map(|q|q[0]).max().ok_or("empty")? as f64/1e8,h));
  }
  source.insert(ss);prisms.push(VerifiedRationalVerticalPrism{context:ctx,source_decision:ss,collider:id(k)?,corners_xz_numerator_cm:c,y_range_cm:h,material:2});
 }
 let w=terrain(manifest,tiles)?.with_verified_rational_vertical_prisms(FRAME,ctx,&source,&prisms).map_err(|_|"typed prism admission rejected")?;
 // Fresh run starts at the native street line on untouched terrain, not at/inside an obstruction.
 let anchor=V(500.,748.25+0.12,287.50);
 let c=Controller::spawn_successor_near(&w,anchor).ok_or("natural road spawn failed")?;
 if !c.grounded()||c.contact_material(&w)!=1||(c.position().0-500.).abs()>0.012||(c.position().1-748.25).abs()>0.025{return Err("wrong original road contact");}
 Ok((w,c,p,prisms.len(),contact))
}
fn proof(manifest:&[u8],tiles:[&[u8];2],data:&[u8])->R<Value>{
 let (w,mut c,p,count,contact)=admit(manifest,tiles,data)?;
 let mut reached=vec![];let mut denial=None;let mut travel=0.;let mut max_y=0f64;let mut max_xz=0f64;
 let samples=[("road",500.,748.25),("frontage-mid",492.25512,748.05),("outside-gate",490.85,748.05),("old-hall",484.24,748.05),("annex",475.888,748.05)];
 for (i,(name,x,y)) in samples.iter().enumerate(){
  let mut stall=0;let mut done=false;
  for _ in 0..1200{
   let from=c.position();
   if (from.0-x).abs()<0.042 && (from.1-y).abs()<0.04 && c.grounded(){done=true;reached.push(json!({"name":name,"feet":pos(from),"tick":c.ticks(),"material":c.contact_material(&w)}));break;}
   let input=Input{x:if from.0>x+0.02{-0.57}else if from.0<x-0.02{0.57}else{0.},..Default::default()};
   if !c.tick(&w,input){return Err("invalid controller tick");}
   let q=c.position();let step=(q.0-from.0).hypot(q.2-from.2);let rise=(q.1-from.1).abs();
   if c.recovery_count()!=0||step>0.065||rise>0.321||(q.2-287.50).abs()>0.008||!(470.0..=500.1).contains(&q.0){return Err("movement outside physical budget");}
   travel+=step;max_y=max_y.max(rise);max_xz=max_xz.max(step);
   stall=if step<0.0007&&rise<0.0007{stall+1}else{0};
   if stall>=30{break;}
  }
  if !done{
   let q=c.position();let Some((owner,role,barrier,h))=&contact else{return Err("unexplained stop on completed open model")};
   let separation=q.0-barrier;
   if stall!=30||!c.grounded()||c.contact_material(&w)!=2||!(0.296..=0.305).contains(&separation)||q.1*100.>=h[1] as f64||(q.1+1.6)*100.<=h[0] as f64||
      !(p=="freeze-annex"&&i==4&&role=="stage-one-rear-wall"||p=="retire"&&i==3&&role=="closure-shut-forecourt-gate"){
     return Ok(json!({"status":"FAIL","policy":p,"stopped_at_index":i,"feet":pos(q),"stationary_ticks":stall,"separation_m":separation,"grounded":c.grounded(),"material":c.contact_material(&w),"reached":reached}));
   }
   denial=Some(json!({"owner":owner,"role":role,"feet":pos(q),"separation_m":separation,"stationary_ticks":stall,"grounded":c.grounded(),"tick":c.ticks()}));break;
  }
 }
 if denial.is_none()!=(p=="continue"){return Err("wrong terminal condition");}
 Ok(json!({"status":"PASS","policy":p,"prisms":count,"reached":reached,"denial":denial,"travel_m":travel,
           "last_tick":c.ticks(),"max_y_step_m":max_y,"max_xz_step_m":max_xz,"recoveries":c.recovery_count(),"final_feet":pos(c.position())}))
}
fn fields(bytes:&[u8])->R<[&[u8];4]>{
 if bytes.len()>MAX_PACKET||bytes.get(..4)!=Some(b"ELP1"){return Err("invalid packet");}
 let mut tail=&bytes[4..];let mut fs=vec![];
 for _ in 0..4{let n=u32::from_le_bytes(tail.get(..4).ok_or("missing length")?.try_into().map_err(|_|"field length")?) as usize;
  tail=&tail[4..];fs.push(tail.get(..n).ok_or("short field")?);tail=&tail[n..];}
 if !tail.is_empty(){return Err("trailing bytes");}Ok([fs[0],fs[1],fs[2],fs[3]])
}
#[cfg(target_arch="wasm32")]
mod wasm;
#[cfg(target_arch="wasm32")]
mod live;
pub fn packet(bytes:&[u8])->R<Value>{
 let [m,a,b,d]=fields(bytes)?;proof(m,[a,b],d)
}
