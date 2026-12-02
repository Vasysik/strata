//! Exact single-house 08da historical front/upper route proof; not an AGD stream.
use serde_json::{json,Value};
use std::collections::BTreeSet;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,Controller,Input,V,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1Terrain;
mod raw;
use raw::{decode,parse_hex,SourcePin,Result};
const OVER:&str="319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32";
const BASE:&str="0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb";
const PARCEL:&str="08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3";
const DECISION:&str="d7b8d3a8b0d77ae2c39d5a7c2c5087abd2aad6c0a37ad2634627fea229392824";
const ASSIGN:&str="ce482051b7090644beb6b877117a5b616da7e1356c9206d59fe802621a7ecbe0";
const NATURE:&str="8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const EXT:&str="b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675";
const OPEN:&str="c3588918e14111184117cbdd22b27b47e7336cabfa8a4195f248d0e9e32e2c00";
const CLOSED:&str="9973fda9e2f938a7caef18931e493396fe00a7294827eac19f5d9c80f60aa7dc";
const MANIFEST:&str="f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const WORLD:&str="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const TILES:[(i64,&str,&str);2]=[
(-11,"0547015018d54596b92d6a9f147abc7be2de7eaafdcce3a9f17aacff1efb6b4f", "965db0020d9be4e79e99a69aa7ce7e0433f90eceb4593707c9f660338aa4cd30"),
(-10,"f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763", "5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72"),
];
const FRAME:Frame=Frame{origin:[0;3],horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
const MAX_PACKET:usize=512*1024;
const REMOVE:[&str;2]=[
"f4c895677855817e76b22c6a409f9136de3a5a8dd6818ed8456144c9f00336c5",
"d09148118928d5b6ca08fb30a7bff2f79f5741725fa52553fa6fc4f177ebc91a",
];
fn signed(v:&Value)->Result<i64>{v.as_i64().ok_or("source integer required")}
fn pair(v:&Value)->Result<[i64;2]>{
 let a=v.as_array().filter(|p|p.len()==2).ok_or("source pair required")?;
 Ok([signed(&a[0])?,signed(&a[1])?])
}
fn ident(v:&Value)->Result<Id>{parse_hex(v.as_str().ok_or("source identity required")?)}
fn bytes(v:&Value)->Result<Vec<u8>>{serde_json::to_vec(v).map_err(|_|"canonical projected record")}
fn pos(V(x,y,z):V)->[f64;3]{[x,y,z]}
fn dist(a:V,b:V)->f64{(a.0-b.0).hypot(a.2-b.2)}
fn inside(V(x,_,z):V)->bool{(-1099.65..=-900.35).contains(&x)&&(500.35..=599.65).contains(&z)}
fn carrier(manifest:&[u8],fields:[&[u8];2])->Result<Vec<TerrainTile>>{
 if manifest.len()!=160||commitment(manifest)!=parse_hex(MANIFEST)?{return Err("foreign carrier manifest");}
 let m=Manifest::decode(manifest).map_err(|_|"bad original C1 manifest")?;
 if m.world_id().bytes()!=parse_hex(WORLD)?{return Err("wrong local DEV terrain identity");}
 let mut ts:Vec<TerrainTile>=vec![];
 for (b,(x,raw,h)) in fields.into_iter().zip(TILES){
  if b.len()!=1057||commitment(b)!=parse_hex(raw)?{return Err("wrong ordered exact C1 terrain bytes");}
  let t=C1Terrain::decode(b,&m).map_err(|_|"bad C1 terrain original")?;
  let hash=parse_hex(h)?;
  if [t.chunk.cx,t.chunk.cz]!=[x,5]||t.hash(&m).map_err(|_|"bad tile hash")?!=hash
    ||t.encode(&m).map_err(|_|"bad C1 roundtrip")?!=b||t.epoch!=6||t.layer!=0||t.material as u16!=1{
    return Err("incorrect original C1 terrain identity or role");
  }
  ts.push(TerrainTile{chunk:[x,5],origin:[t.origin.x,t.origin.y,t.origin.z],source_hash:hash,
    step_cm:t.step_cm,heights:t.heights.try_into().map_err(|_|"unexpected C1 lattice")?,material:1,layer:0,epoch:6});
 }
 if (0..11).any(|i|ts[0].heights[i*11+10]!=ts[1].heights[i*11]){return Err("original bearing seam mismatch");}
 Ok(ts)
}

struct Model { context:Id,base_decision:Id,overlay_id:Id, retained:Vec<VerifiedRationalVerticalPrism>,
    removed:Vec<VerifiedRationalVerticalPrism>, overlay:Value }
fn verify(base:&[u8],overlay:&[u8])->Result<Model>{
 let overlay_id=parse_hex(OVER)?;
 if overlay.len()!=141320||!overlay.is_ascii()||commitment(overlay)!=overlay_id{return Err("wrong pinned historical house bytes");}
 let root:Value=serde_json::from_slice(overlay).map_err(|_|"bad original historical overlay")?;
 if bytes(&root)?!=overlay {return Err("noncanonical historical house");}
 for (field,value) in [("base_raw_sha256",BASE),("parcel_id",PARCEL),("base_decision_id",DECISION),
                         ("assignment_id",ASSIGN),("source_nature_sha256",NATURE)]{
  if root[field].as_str()!=Some(value){return Err("mismatched exact overlay lineage");}
 }
 if root["floors"].as_u64()!=Some(3)||root["runtime_admitted"]!=false||root["coordinate_denominator_xz"].as_i64()!=Some(1_000_000)||
    root["stair_profile"]["tread_cm"].as_u64()!=Some(32)||root["stair_profile"]["min_width_cm"].as_u64()!=Some(112){
  return Err("foreign developmental shape or stair profile");
 }
 let p=SourcePin{
  context:domain_hash(b"STRATA/a07-hen1-local-source/v1",&overlay_id),
  archive_sha256:parse_hex("1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17")?,
  assignments_sha256:parse_hex("941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63")?,
  parcel:parse_hex(PARCEL)?,nature_sha256:parse_hex(NATURE)?,raw_sha256:parse_hex(BASE)?,decision:parse_hex(DECISION)?,
  purpose:"housing",kind:"building_draft_v1",
 };
 let b=decode(base,&p)?;
 if b.assignment!=parse_hex(ASSIGN)?||b.solids.len()!=127||b.support_indices.is_empty(){return Err("unmatched known bearing shell");}
 let old:Value=serde_json::from_slice(base).map_err(|_|"bad exact shell JSON")?;
 let keep:Vec<Id>=root["removed_collider_record_sha256"].as_array().filter(|r|r.len()==2)
   .ok_or("missing two specific source deck removals")?.iter().map(ident).collect::<Result<_>>()?;
 let expected=REMOVE.map(parse_hex).into_iter().collect::<Result<Vec<_>>>()?;
 if keep!=expected{return Err("unapproved removal roster");}
 let mut retained=vec![];let mut removed=vec![];let mut observed=BTreeSet::new();
 for (src,solid) in old["raw_development_collision_solids"].as_array().ok_or("bad original shell solids")?.iter().zip(b.solids){
  let h=commitment(&bytes(src)?);
  if keep.contains(&h){
   if src["role"].as_str()!=Some("interior-deck-no-stairs")||!observed.insert(h){return Err("not a unique approved internal deck removal");}
   removed.push(solid);
  }else{retained.push(solid);}
 }
 if retained.len()!=125||removed.len()!=2{return Err("retained original deck or removed source bearing parts");}
 Ok(Model{context:p.context,base_decision:p.decision,overlay_id,retained,removed,overlay:root})
}
fn add(model:&Model,b:&Value,expected:usize,out:&mut Vec<VerifiedRationalVerticalPrism>)->Result<()>{
 let rows=b["raw_development_collision_solids"].as_array().filter(|x|x.len()==expected).ok_or("invalid overlay prism roster")?;
 for a in rows{
  if a["kind"].as_str()!=Some("extruded-quad-xzy")||a["xz_denominator"].as_i64()!=Some(1_000_000)||
     a["role"].as_str().is_none(){return Err("wrong exact addition shape");}
  let q=a["corners_xz_numerator_cm"].as_array().filter(|q|q.len()==4).ok_or("bad rational convex quad")?;
  let c=[pair(&q[0])?,pair(&q[1])?,pair(&q[2])?,pair(&q[3])?];
  if c.into_iter().any(|[x,z]|!(-100_000_000_000..=-90_000_000_000).contains(&x)
    ||!(50_000_000_000..=60_000_000_000).contains(&z)){return Err("replacement solid outside exact host floor");}
  let mut id=model.overlay_id.to_vec();id.extend((out.len() as u32).to_le_bytes());
  out.push(VerifiedRationalVerticalPrism{context:model.context,source_decision:model.overlay_id,
    collider:domain_hash(b"STRATA/a07-hen1-exact-prism/v1",&id),corners_xz_numerator_cm:c,
    y_range_cm:pair(&a["y_range_cm"])?,material:2});
 }
 Ok(())
}
fn shares_volume(a:&VerifiedRationalVerticalPrism,b:&VerifiedRationalVerticalPrism)->bool {
    if a.y_range_cm[1] <= b.y_range_cm[0] || b.y_range_cm[1] <= a.y_range_cm[0] {
        return false;
    }
    let pa=a.corners_xz_numerator_cm;
    let pb=b.corners_xz_numerator_cm;
    for ring in [pa,pb] {
        for i in 0..4 {
            let from=ring[i].map(i128::from);
            let to=ring[(i+1)%4].map(i128::from);
            let n=[to[1]-from[1],from[0]-to[0]];
            let range=|points:[[i64;2];4]| {
                let p=points.map(|v| (i128::from(v[0])-from[0])*n[0]+(i128::from(v[1])-from[1])*n[1]);
                (*p.iter().min().expect("quad"),*p.iter().max().expect("quad"))
            };
            let (alo,ahi)=range(pa);
            let (blo,bhi)=range(pb);
            if ahi<=blo || bhi<=alo { return false; }
        }
    }
    true
}



fn scene(m:&Model,ts:&[TerrainTile],closed:bool)->Result<(World,VerifiedRationalVerticalPrism,usize)>{
 let mut all=m.retained.clone();
 add(m,&m.overlay,112,&mut all)?;
 let ds=m.overlay["doors"].as_array().filter(|a|a.len()==16).ok_or("wrong actual door roster")?;
 let mut seen=BTreeSet::new();let mut target=None;
 for p in ds {
  let id=ident(&p["door_id"])?;
  if !seen.insert(id){return Err("duplicate door id");}
  let states=&p["state_payloads"];
  if id==parse_hex(EXT)?{
   if commitment(&bytes(&states["open"])?)!=parse_hex(OPEN)?||commitment(&bytes(&states["closed"])?)!=parse_hex(CLOSED)?{return Err("foreign front door leaf");}
   let mut leaf=vec![];
   add(m,&states["closed"],1,&mut leaf)?;
   target=leaf.pop();
  }
  let selected=if closed&&id==parse_hex(EXT)?{"closed"}else{"open"};
  add(m,&states[selected],1,&mut all)?;
 }
 if all.len()!=253{return Err("structural plus one leaf per threshold roster mismatch");}
 for (i,a) in all.iter().enumerate(){
  if all[i+1..].iter().any(|x|shares_volume(a,x)){return Err("positive-volume accepted source shape overlap");}
 }
 let w=World::from_verified_successor_terrain(FRAME,ts).map_err(|_|"original C1 world rejected")?
   .with_verified_rational_vertical_prisms(FRAME,m.context,&BTreeSet::from([m.overlay_id,m.base_decision]),&all)
   .map_err(|_|"exact architecture prism rejected")?;
 Ok((w,target.ok_or("missing exterior door")?,all.len()))
}
#[derive(Clone)]
struct Witness { at:V,role:String }
fn route(s:&Value)->Result<Vec<Witness>>{
 let a=s.as_array().filter(|a|a.len()>=2&&a.len()<=50).ok_or("missing exact route")?;
 a.iter().map(|v|{
  let q=v.as_array().filter(|a|a.len()==4).ok_or("invalid exact route witness")?;
  let pos=V(signed(&q[0])? as f64/1e8,signed(&q[2])? as f64/100.,signed(&q[1])? as f64/1e8);
  if !inside(pos){return Err("route outside exact C1 coverage");}
  Ok(Witness{at:pos,role:q[3].as_str().ok_or("missing exact route role")?.into()})
 }).collect()
}
fn go(world:&World,route:&[Witness])->Result<Value>{
 let anchor=route[0].at+V(0.,0.12,0.);
 let mut p=Controller::spawn_successor_near(world,anchor).ok_or("no bounded real natural street spawn")?;
 let start=p.position();
 if !inside(start)||!p.grounded()||p.contact_material(world)!=1||dist(start,anchor)>0.09{
  return Err("original source street not physically grounded");
 }
 let mut reached=vec![];let mut total=0.;let mut max_y=0f64;let mut max_xz=0f64;
 for (i,q) in route.iter().enumerate(){
  let mut stall=0;let mut done=false;
  for _ in 0..1500{
   let from=p.position();let d=dist(from,q.at);
   if d<=0.062&&p.grounded(){
    let tol=if q.role=="natural-street-approach"{0.16}
      else if q.role.ends_with("landing")||q.role=="common-vestibule"||q.role=="room-entry"{0.045}else{0.33};
    if (from.1-q.at.1).abs()<=tol {
      reached.push(json!({"index":i,"role":q.role,"target":pos(q.at),"feet":pos(from),"tick":p.ticks(),"material":p.contact_material(world)}));
      done=true;
    }
    break;
   }
   let (x,z)=if d<=0.062{(0.,0.)}else{(0.58*(q.at.0-from.0)/d,0.58*(q.at.2-from.2)/d)};
   let valid=p.tick(world,Input{x,z,..Input::default()});
   let now=p.position();let v=(now.1-from.1).abs();let h=dist(now,from);
   if !valid||!inside(now)||p.recovery_count()!=0||h>0.065||v>0.321{
    return Ok(json!({"status":"FAIL","reason":"controller envelope or recovery","index":i,"role":q.role,
      "tick":p.ticks(),"feet":pos(now),"expected":pos(q.at),"reached":reached}));
   }
   max_y=max_y.max(v);max_xz=max_xz.max(h);total+=h;
   stall=if h<0.0007&&v<0.0007{stall+1}else{0};
   if stall>=30{break;}
  }
  if !done{
   return Ok(json!({"status":"FAIL","reason":"ordinary fixed source movement stops before witness","index":i,
    "role":q.role,"tick":p.ticks(),"feet":pos(p.position()),"expected":pos(q.at),"reached":reached,
    "grounded":p.grounded(),"material":p.contact_material(world),"stationary_ticks":stall}));
  }
 }
 Ok(json!({"status":"PASS","start":pos(start),"end":pos(p.position()),"reached":reached,"ticks":p.ticks(),
    "length_m":total,"maximum_xz_step_m":max_xz,"maximum_y_step_m":max_y,"recoveries":p.recovery_count()}))
}
pub fn proof(m:&[u8],ts:[&[u8];2],base:&[u8],overlay:&[u8])->Result<Value>{
 let t=carrier(m,ts)?;let model=verify(base,overlay)?;
 let mut path=route(&model.overlay["street_route"])?;
 let stair=route(&model.overlay["stair_paths"][0])?;
 let room=route(&model.overlay["apartment_routes"][1]["01-kitchen"])?;
 if (path.len(),stair.len(),room.len())!=(24,24,5)||dist(path.last().ok_or("frontage endpoint")?.at,stair[0].at)>1e-8
   ||dist(stair.last().ok_or("stair endpoint")?.at,room[0].at)>1e-8{
    return Err("source doorway, actual stair and upper occupied threshold not connected");
 }
 path.extend(stair.into_iter().skip(1));path.extend(room.into_iter().skip(1));
 let (open,_,count)=scene(&model,&t,false)?;
 let (closed,leaf,_)=scene(&model,&t,true)?;
 let open=go(&open,&path)?;let closed=go(&closed,&path)?;
 let cf=closed["feet"].as_array().and_then(|v|Some(V(v.first()?.as_f64()?,v.get(1)?.as_f64()?,v.get(2)?.as_f64()?)));
 let contact=cf.map(|V(x,_,z)|{
   let xmin=leaf.corners_xz_numerator_cm.iter().map(|q|q[0]).min().expect("quad") as f64/1e8;
   let z0=leaf.corners_xz_numerator_cm.iter().map(|q|q[1]).min().expect("quad") as f64/1e8;
   let z1=leaf.corners_xz_numerator_cm.iter().map(|q|q[1]).max().expect("quad") as f64/1e8;
   (xmin-x).hypot(z-z.clamp(z0,z1))
 });
 // Stop only in the exterior doorway sequence, never a different obstruction.
 let grounded_closed=closed["status"]=="FAIL"&&closed["stationary_ticks"]==30
   &&closed["grounded"]==true&&matches!(closed["index"].as_u64(),Some(21..=23))
   &&contact.is_some_and(|d|(0.296..=0.305).contains(&d));
 let paired=closed["reached"].as_array().zip(open["reached"].as_array()).is_some_and(|(c,o)|o.starts_with(c));
 let pass=open["status"]=="PASS"&&grounded_closed&&paired;
 Ok(json!({"status":if pass{"PASS"}else{"FAIL"},"open":open,"closed_front_only":closed,"paired_prefix":paired,
   "closed_leaf_contact_m":contact,"closed_leaf_physical_denial":grounded_closed,"original_retained":model.retained.len(),
   "explicitly_removed_internal_decks":model.removed.len(),"structure_and_door_prisms":count,"scope":"exact single historical source; fixed outward front states, no dynamic or browser"}))
}
pub fn packet(bytes:&[u8])->Result<Value>{
 if bytes.len()>MAX_PACKET||bytes.get(..4)!=Some(b"HEN1"){return Err("wrong bounded HEN1 input");}
 let mut r=&bytes[4..];
 let mut field=||->Result<&[u8]>{
  let n=u32::from_le_bytes(r.get(..4).ok_or("short HEN1 field")?.try_into().map_err(|_|"invalid HEN1 length")?) as usize;
  let rest=&r[4..];let v=rest.get(..n).ok_or("truncated HEN1 field")?;r=&rest[n..];Ok(v)
 };
 let m=field()?;let ts=[field()?,field()?];let base=field()?;let overlay=field()?;
 if !r.is_empty(){return Err("trailing HEN1 field");}
 proof(m,ts,base,overlay)
}
#[cfg(target_arch="wasm32")]
mod wasm;
