//! Exact 43bd and 69e4 fixed source physics; not an AGW stream.
use serde_json::{json,Value};
use std::collections::BTreeSet;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,Controller,Input,V,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1Terrain;
#[path = "../../west-house-proof-v1/src/raw.rs"]
mod raw;
use raw::{decode,parse_hex,SourcePin,Result};
struct Pins{over:&'static str,base:&'static str,parcel:&'static str,decision:&'static str,assign:&'static str,ext:&'static str,open:&'static str,closed:&'static str,x:i64,raw:&'static str,hash:&'static str,size:usize,remove:&'static [&'static str],stat:usize,doors:usize,target:&'static str,inner:&'static str,floors:u64,base_count:usize,road:&'static str,road_z:i64,road_y4:i64}
const PINS:[Pins;2]=[Pins{over:"cf9622f9b3c031dac27eafbcbba38295dc633e42564927e66cf66c42a5e806f5",
base:"ee60700d90c92e1f0c3bd0a58203da5876e454c376f160c8909c2ba84b7ba4a1",
parcel:"43bd92c48531ac02e74cfc29d8e302aa25a114a3d18a5abfdf07facebc392e62",
decision:"0438901bb51505e0f99b8b245cea4fdd914b0eb9cfcbbbe6b1a1f3ae44a6edc0",
assign:"894b4ef3876d73e7a7f9bec68a19c649a88416e5f893c591a5220d15df95b6df",
ext:"0a54a333114472eca51af007cd4542a3b629473e92d28aa42352df428d910ad9",
open:"bffa824018fc33163c17081c6ef155965320645d4898ae6a1814d9955f8b8c46",
closed:"562d3355fa581e04cb1e991d4c7239487353a1e48ad241c3d60badbf998bfc14",
x:-10,
raw:"f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763",
hash:"5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72",
size:142496,
remove:&["69b40e93d243a568c890950f68b22771cf6af64713624ef49897a7da4b163430", "1c20d462d0ace804573972abf55440160fd6126ef03325b8684de996604c8896"],
stat:112,
doors:13,
floors:3,
base_count:127,
road:"4305f70318268549107100f4a432c95eac80aa98b93a807131ee4df808636590",
road_z:51250,
road_y4:306967,
target:"01-alcove",
inner:"01-living"},
Pins{over:"84b9e898445bd5bbc275f447b51ffa0de058308606b7ab5d5ab9d673696756a2",
base:"2056abee0129d85087ca5ee0b110bcd67219a17a0577b0f6bacf92b4c55dc4a8",
parcel:"69e4affc1e3686aba5d024f680795b27bf32b9a507d3d94cc279651b42d342bf",
decision:"98f97a59a070667cec5270eb09b4a85463a7e011a7fa61ebfb750d1220cc0dad",
assign:"49dd1d91cc2cbdee5e66e5908e5989e1cf5af278cc462943d770bc8a0716eeb7",
ext:"a7d87ca4ddb6fb315e7367c2f4b379f4e6345ac1996c9d29c468e613037019bb",
open:"488dd9af13550ba60d5c256e09b44f157539ae77127ebe0e4dd2a1928d51db1c",
closed:"5ea33c740e2372ff427c1af555a0aeef55ae38c187541d661b3c07a7446c3dc7",
x:-10,
raw:"f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763",
hash:"5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72",
size:322885,
remove:&["d511dc1bc5773310e74e4bdf872a23bfd796901dc8f9c083aa77f8ee71637cfe", "7c7711cc934974106d9d5dc5973c10eb5656b0bc8caf96893f0ae4b429a48bd2", "641ac08fd323312d29ef3222b89ed5e7e6023e5c9c400e075b6d7de92ab0f67a", "abcc41e6dddcdf58991cb7411b736fe4e8bfbf0f8af720e3fdb9a8c0afb24043"],
stat:263,
doors:31,
floors:5,
base_count:209,
road:"25297acccf1e5da158857bafaaa386fb125876aa4d19f79226eaff36ff7f40dc",
road_z:53750,
road_y4:306959,
target:"01-wet-room",
inner:"01-wet-room"}];
const NATURE:&str="8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const MANIFEST:&str="f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const WORLD:&str="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const FRAME:Frame=Frame{origin:[0;3],horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
const MAX_PACKET:usize=1024*1024;
fn signed(v:&Value)->Result<i64>{v.as_i64().ok_or("source integer required")}
fn pair(v:&Value)->Result<[i64;2]>{
 let a=v.as_array().filter(|p|p.len()==2).ok_or("source pair required")?;
 Ok([signed(&a[0])?,signed(&a[1])?])
}
fn ident(v:&Value)->Result<Id>{parse_hex(v.as_str().ok_or("source identity required")?)}
fn bytes(v:&Value)->Result<Vec<u8>>{serde_json::to_vec(v).map_err(|_|"canonical projected record")}
fn pos(V(x,y,z):V)->[f64;3]{[x,y,z]}
fn dist(a:V,b:V)->f64{(a.0-b.0).hypot(a.2-b.2)}
fn inside(V(x,_,z):V,p:&Pins)->bool{let lo=p.x as f64 *100.;(lo+0.35..=lo+99.65).contains(&x)&&(500.35..=599.65).contains(&z)}
fn carrier(manifest:&[u8],field:&[u8], p:&Pins)->Result<Vec<TerrainTile>>{
 if manifest.len()!=160||commitment(manifest)!=parse_hex(MANIFEST)?{return Err("foreign carrier manifest");}
 let m=Manifest::decode(manifest).map_err(|_|"bad original C1 manifest")?;
 if m.world_id().bytes()!=parse_hex(WORLD)?{return Err("wrong local DEV terrain identity");}
 let mut ts:Vec<TerrainTile>=vec![];
 for (b,(x,raw,h)) in [(field,(p.x,p.raw,p.hash))]{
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
 Ok(ts)
}

struct Model { context:Id,base_decision:Id,overlay_id:Id, retained:Vec<VerifiedRationalVerticalPrism>,
    removed:Vec<VerifiedRationalVerticalPrism>, overlay:Value }
fn verify(base:&[u8],overlay:&[u8],pin:&Pins)->Result<Model>{
 let overlay_id=parse_hex(pin.over)?;
 if overlay.len()!=pin.size||!overlay.is_ascii()||commitment(overlay)!=overlay_id{return Err("wrong pinned historical house bytes");}
 let root:Value=serde_json::from_slice(overlay).map_err(|_|"bad original historical overlay")?;
 if bytes(&root)?!=overlay {return Err("noncanonical historical house");}
 for (field,value) in [("base_raw_sha256",pin.base),("parcel_id",pin.parcel),("base_decision_id",pin.decision),
                         ("assignment_id",pin.assign),("source_nature_sha256",NATURE)]{
  if root[field].as_str()!=Some(value){return Err("mismatched exact overlay lineage");}
 }
 if root["floors"].as_u64()!=Some(pin.floors)||root["source_street_id"]!=pin.road||root["runtime_admitted"]!=false||root["coordinate_denominator_xz"].as_i64()!=Some(1_000_000)||
    root["stair_profile"]["tread_cm"].as_u64()!=Some(32)||root["stair_profile"]["min_width_cm"].as_u64()!=Some(112){
  return Err("foreign developmental shape or stair profile");
 }
 let p=SourcePin{
  context:domain_hash(b"STRATA/a07-hen1-local-source/v1",&overlay_id),
  archive_sha256:parse_hex("1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17")?,
  assignments_sha256:parse_hex("941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63")?,
  parcel:parse_hex(pin.parcel)?,nature_sha256:parse_hex(NATURE)?,raw_sha256:parse_hex(pin.base)?,decision:parse_hex(pin.decision)?,
  purpose:"housing",kind:"building_draft_v1",
 };
 let b=decode(base,&p)?;
 if b.assignment!=parse_hex(pin.assign)?||b.solids.len()!=pin.base_count||b.support_indices.is_empty(){return Err("unmatched known bearing shell");}
 let old:Value=serde_json::from_slice(base).map_err(|_|"bad exact shell JSON")?;
 let keep:Vec<Id>=root["removed_collider_record_sha256"].as_array().filter(|r|r.len()==pin.remove.len())
   .ok_or("missing specific source deck removals")?.iter().map(ident).collect::<Result<_>>()?;
 let expected=pin.remove.iter().map(|s|parse_hex(s)).collect::<Result<Vec<_>>>()?;
 if keep!=expected{return Err("unapproved removal roster");}
 let mut retained=vec![];let mut removed=vec![];let mut observed=BTreeSet::new();
 for (src,solid) in old["raw_development_collision_solids"].as_array().ok_or("bad original shell solids")?.iter().zip(b.solids){
  let h=commitment(&bytes(src)?);
  if keep.contains(&h){
   if src["role"].as_str()!=Some("interior-deck-no-stairs")||!observed.insert(h){return Err("not a unique approved internal deck removal");}
   removed.push(solid);
  }else{retained.push(solid);}
 }
 if retained.len()!=pin.base_count-pin.remove.len()||removed.len()!=pin.remove.len(){return Err("retained original deck or removed source bearing parts");}
 Ok(Model{context:p.context,base_decision:p.decision,overlay_id,retained,removed,overlay:root})
}
fn add(model:&Model,pin:&Pins,b:&Value,expected:usize,out:&mut Vec<VerifiedRationalVerticalPrism>)->Result<()>{
 let rows=b["raw_development_collision_solids"].as_array().filter(|x|x.len()==expected).ok_or("invalid overlay prism roster")?;
 for a in rows{
  if a["kind"].as_str()!=Some("extruded-quad-xzy")||a["xz_denominator"].as_i64()!=Some(1_000_000)||
     a["role"].as_str().is_none(){return Err("wrong exact addition shape");}
  let q=a["corners_xz_numerator_cm"].as_array().filter(|q|q.len()==4).ok_or("bad rational convex quad")?;
  let c=[pair(&q[0])?,pair(&q[1])?,pair(&q[2])?,pair(&q[3])?];
  if c.into_iter().any(|[x,z]|!(pin.x*10_000_000_000..=(pin.x+1)*10_000_000_000).contains(&x)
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



fn scene(m:&Model,ts:&[TerrainTile],closed:Option<&str>,pin:&Pins)->Result<(World,VerifiedRationalVerticalPrism,usize)>{
 let mut all=m.retained.clone();
 add(m,pin,&m.overlay,pin.stat,&mut all)?;
 let ds=m.overlay["doors"].as_array().filter(|a|a.len()==pin.doors).ok_or("wrong actual door roster")?;
 let mut seen=BTreeSet::new();let mut target=None;
 for p in ds {
  let id=ident(&p["door_id"])?;
  if !seen.insert(id){return Err("duplicate door id");}
  let states=&p["state_payloads"];
  if id==parse_hex(pin.ext)?{
   if commitment(&bytes(&states["open"])?)!=parse_hex(pin.open)?||commitment(&bytes(&states["closed"])?)!=parse_hex(pin.closed)?{return Err("foreign front door leaf");}
   if p["name"]!="entry-building"{return Err("unexpected front threshold name");}
  }
  if p["name"]==closed.unwrap_or("entry-building"){
   let mut leaf=vec![];
   add(m,pin,&states["closed"],1,&mut leaf)?;
   target=leaf.pop();
  }
  let selected=if closed.is_some_and(|n|p["name"]==n){"closed"}else{"open"};
  add(m,pin,&states[selected],1,&mut all)?;
 }
 if all.len()!=m.retained.len()+pin.stat+pin.doors{return Err("structural plus one leaf per threshold roster mismatch");}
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
impl PartialEq for Witness{fn eq(&self,other:&Self)->bool{pos(self.at)==pos(other.at)&&self.role==other.role}}
fn route(s:&Value,pin:&Pins)->Result<Vec<Witness>>{
 let a=s.as_array().filter(|a|a.len()>=2&&a.len()<=64).ok_or("missing exact route")?;
 a.iter().map(|v|{
  let q=v.as_array().filter(|a|a.len()==4).ok_or("invalid exact route witness")?;
  let pos=V(signed(&q[0])? as f64/1e8,signed(&q[2])? as f64/100.,signed(&q[1])? as f64/1e8);
  if !inside(pos,pin){return Err("route outside exact C1 coverage");}
  Ok(Witness{at:pos,role:q[3].as_str().ok_or("missing exact route role")?.into()})
 }).collect()
}
fn go(world:&World,route:&[Witness],pin:&Pins)->Result<Value>{
 let anchor=route[0].at+V(0.,0.12,0.);
 let mut p=Controller::spawn_successor_near(world,anchor).ok_or("no bounded real natural street spawn")?;
 let start=p.position();
 if !inside(start,pin)||!p.grounded()||p.contact_material(world)!=1||dist(start,anchor)>0.09{
  return Err("original source street not physically grounded");
 }
 let mut reached=vec![];let mut total=0.;let mut max_y=0f64;let mut max_xz=0f64;
 for (i,q) in route.iter().enumerate(){
  let mut stall=0;let mut done=false;
  for _ in 0..1500{
   let from=p.position();let d=dist(from,q.at);
   if d<=0.062&&p.grounded(){
    let tol=if q.role=="natural-street-approach"{0.16}
      else if q.role.ends_with("landing")||q.role=="common-vestibule"||q.role=="room-entry"||q.role=="sleeping-alcove"{0.045}else{0.33};
    if (from.1-q.at.1).abs()<=tol {
      reached.push(json!({"index":i,"role":q.role,"target":pos(q.at),"feet":pos(from),"tick":p.ticks(),"material":p.contact_material(world)}));
      done=true;
    }
    break;
   }
   let (x,z)=if d<=0.062{(0.,0.)}else{(0.58*(q.at.0-from.0)/d,0.58*(q.at.2-from.2)/d)};
   let valid=p.tick(world,Input{x,z,..Input::default()});
   let now=p.position();let v=(now.1-from.1).abs();let h=dist(now,from);
   if !valid||!inside(now,pin)||p.recovery_count()!=0||h>0.065||v>0.321{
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
pub fn proof(m:&[u8],tile:&[u8],base:&[u8],overlay:&[u8])->Result<Value>{
 let pin=PINS.iter().find(|p|parse_hex(p.over).is_ok_and(|h|commitment(overlay)==h)).ok_or("unknown exact house pin")?;
 let t=carrier(m,tile,pin)?;let model=verify(base,overlay,pin)?;
 // The city's audited true road foot is distinct from the A05 natural samples (centimetre-scale offset).
 let road=Witness{at:V(-975.,pin.road_y4 as f64/400.,pin.road_z as f64/100.),role:"natural-street-approach".into()};
 let source_front=route(&model.overlay["street_route"],pin)?;
 if source_front[0].role!="natural-street-approach"||dist(road.at,source_front[0].at)>0.025{
   return Err("frontage start fails independently sourced City road-foot bound");
 }
 let inputs=model.overlay["source_program_revision"]["qa_paths"].as_array().filter(|v|v.len()==2).ok_or("two exact authored paths required")?;
 let (open,_,count)=scene(&model,&t,None,pin)?;
 let mut routes=vec![];let mut controls=vec![];
 for (input,(named,inner)) in inputs.iter().zip([(pin.target,pin.inner),("01-kitchen","01-kitchen")]){
  if input["target"]!=named||input["interior_closed_name"]!=inner{return Err("foreign program route");}
  let source=route(&input["path"],pin)?;
  if !source.starts_with(&source_front)||!source.iter().any(|w|w.role=="upper-common-landing")||
     (source.last().unwrap().at.1-source_front.last().unwrap().at.1-2.8).abs()>1e-8{
   return Err("incomplete real street/front/stair/upper sequence");
  }
  let mut path=vec![road.clone()];path.extend(source);
  let result=go(&open,&path,pin)?;
  for leaf_name in ["entry-building",inner]{
    let (closed,leaf,c)=scene(&model,&t,Some(leaf_name),pin)?;
    if c!=count{return Err("fixed-leaf roster changed");}
    let blocked=go(&closed,&path,pin)?;
    let index=blocked["index"].as_u64().unwrap_or(u64::MAX) as usize;
    let prefix=blocked["reached"].as_array().zip(result["reached"].as_array()).is_some_and(|(c,o)|!c.is_empty()&&o.starts_with(c));
    let point=blocked["feet"].as_array().and_then(|v|Some(V(v.first()?.as_f64()?,v.get(1)?.as_f64()?,v.get(2)?.as_f64()?)));
    let contact=point.map(|V(x,_,z)|{
       let (xmin,xmax,zmin,zmax)=leaf.corners_xz_numerator_cm.iter().fold((i64::MAX,i64::MIN,i64::MAX,i64::MIN),|(a,b,c,d),[x,z]|(a.min(*x),b.max(*x),c.min(*z),d.max(*z)));
       (x-x.clamp(xmin as f64/1e8,xmax as f64/1e8)).hypot(z-z.clamp(zmin as f64/1e8,zmax as f64/1e8))
    });
    let front=leaf_name=="entry-building";
    // Front must stop before vestibule, inner leaf only after climbing to same upstairs storey.
    let at_expected=if front{(source_front.len()-2..=source_front.len()).contains(&index)}
       else{ point.is_some_and(|p|(p.1-path.last().unwrap().at.1).abs()<0.045)
             && index>=source_front.len()+model.overlay["stair_paths"][0].as_array().ok_or("stairs required")?.len()-1 };
    let vertical_contact=point.is_some_and(|p| p.1<leaf.y_range_cm[1] as f64/100.&&p.1+1.6>leaf.y_range_cm[0] as f64/100.);
    let denial=blocked["status"]=="FAIL"&&blocked["stationary_ticks"]==30&&blocked["grounded"]==true&&prefix&&at_expected
       &&vertical_contact&&contact.is_some_and(|d|(0.296..=0.305).contains(&d));
    controls.push(json!({"target":named,"only_closed_leaf":leaf_name,"closed_leaf_contact_m":contact,"physical_denial":denial,
        "paired_open_prefix":prefix,"stopped_on_correct_storey":at_expected,"receipt":blocked}));
  }
  routes.push(json!({"target":named,"run":result}));
 }
 let pass=routes.iter().all(|v|v["run"]["status"]=="PASS")&&controls.iter().all(|v|v["physical_denial"]==true);
 Ok(json!({"status":if pass{"PASS"}else{"FAIL"},"parcel":pin.parcel,"open_routes":routes,"fixed_controls":controls,
   "original_retained":model.retained.len(),"explicitly_removed_internal_decks":model.removed.len(),"structure_and_door_prisms":count,
   "city_frontage_id":pin.road,"city_road_start_xyz_m":pos(road.at),"host_chunk":[pin.x,5],"upper_storey_rise_cm":280,
   "scope":"original C1 independent fixed house check; not dynamic, browser, or area admission"}))
}
pub fn packet(bytes:&[u8])->Result<Value>{
 if bytes.len()>MAX_PACKET||bytes.get(..4)!=Some(b"NWH1"){return Err("wrong bounded NWH1 input");}
 let mut r=&bytes[4..];
 let mut field=||->Result<&[u8]>{
  let n=u32::from_le_bytes(r.get(..4).ok_or("short NWH1 field")?.try_into().map_err(|_|"invalid NWH1 length")?) as usize;
  let rest=&r[4..];let v=rest.get(..n).ok_or("truncated NWH1 field")?;r=&rest[n..];Ok(v)
 };
 let m=field()?;let tile=field()?;let base=field()?;let overlay=field()?;
 if !r.is_empty(){return Err("trailing NWH1 field");}
 proof(m,tile,base,overlay)
}
#[cfg(target_arch="wasm32")]
mod wasm;
