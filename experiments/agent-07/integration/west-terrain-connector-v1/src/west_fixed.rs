use std::collections::BTreeSet;
use serde_json::Value;
use strata_a07_controller::{c1::Id,successor_prism::VerifiedRationalVerticalPrism};
use strata_core::{commitment,domain_hash};
use crate::{decode,parse_hex,Result,SourcePin};
const NATURE:&str="8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
struct Pins{over:&'static str,base:&'static str,parcel:&'static str,decision:&'static str,assign:&'static str,ext:&'static str,open:&'static str,closed:&'static str,x:i64,size:usize,remove:[&'static str;4],stat:usize,doors:usize}
const PINS:[Pins;2]=[Pins{over:"6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402",base:"acad7fe785e0b06024b200b4c3613303267b594fc345762cf8afd6088b2b35da",parcel:"b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f",decision:"a539d6ad752be0a2748c199da280cbeabaf61783a8318319950ec5cacaca483b",assign:"5be9587aaa3f72967409637f9b47caff1d24008fd01d2259e944134573193b0e",ext:"aabe65a51d4df18310813ef607b112f1235a8882c82b4955153f601bfc95fc72",open:"31fbb57e8111229cacde512b27f24a955344bca1b6322cfd0fe27f64761de2d3",closed:"5a42165b3df24526213b71b03d6df84847d2b88cd291b15ac3fb5852070263a5",x:-11,size:281857,remove:["1f9a0f648dae9359b59b48797e6030befabd8724c74ce23dab8965fe3486fe68", "2cd9e1cc3dca228807ede1f97749680c8d3f192cf80083fbb91ee75a21559f35", "c1f86eb3ea25a078479542d0c02185d6778b820546ce3eedf440d9f01f168ae5", "8f53ff22ae36e115d156567f425a439a640dcfe231e6f62acba1a031a59ae48c"],stat:221,doors:31},
Pins{over:"9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89",base:"b33c86c168dd7d34921499a32d296a2436748dd00379dc435b7a4a7d9e833597",parcel:"736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641",decision:"4a17b8886e6003d6e99f49ab918ec872b2ed77dfdb430ac2d05fd2d648c47ef3",assign:"2baafd1390bdb4d3ca42bcd3d5c0934d58a4c5354e0082d5e45b0e697233798b",ext:"c0c5793b6b3fd1c05269ca7e92be98a0d626f108760c08b43fc451be7692c5f6",open:"b182b0c0617958d8b6ff4107698d5d6e6bfdd3695f8e72afd604e229aad6f74f",closed:"30ba2caea6c4b104294d13cb637cbc939f4fd65efa8e77970c6a84995934fb13",x:-10,size:307002,remove:["d4cc7437e327aed9e52466087315c09430b317f963f6225ed1be9ea02ac498e3", "70be5771abbd833dbd4b7172f56b29315095dbff799798962f8b421861feed2b", "190147f2015197445a4ea3ee8b70a868fc34996b82e9d0b406860ccc2a1dc9ee", "9804ff01f89528ffda97b70e6d5460f4de49af1056df52a0748a65429695bce7"],stat:239,doors:36}];
fn signed(v:&Value)->Result<i64>{v.as_i64().ok_or("source integer required")}
fn pair(v:&Value)->Result<[i64;2]>{
 let a=v.as_array().filter(|p|p.len()==2).ok_or("source pair required")?;
 Ok([signed(&a[0])?,signed(&a[1])?])
}
fn ident(v:&Value)->Result<Id>{parse_hex(v.as_str().ok_or("source identity required")?)}
fn bytes(v:&Value)->Result<Vec<u8>>{serde_json::to_vec(v).map_err(|_|"canonical projected record")}
struct Model { context:Id,base_decision:Id,overlay_id:Id, retained:Vec<VerifiedRationalVerticalPrism>,
    overlay:Value }
fn verify(base:&[u8],overlay:&[u8],pin:&Pins)->Result<Model>{
 let overlay_id=parse_hex(pin.over)?;
 if overlay.len()!=pin.size||!overlay.is_ascii()||commitment(overlay)!=overlay_id{return Err("wrong pinned historical house bytes");}
 let root:Value=serde_json::from_slice(overlay).map_err(|_|"bad original historical overlay")?;
 if bytes(&root)?!=overlay {return Err("noncanonical historical house");}
 for (field,value) in [("base_raw_sha256",pin.base),("parcel_id",pin.parcel),("base_decision_id",pin.decision),
                         ("assignment_id",pin.assign),("source_nature_sha256",NATURE)]{
  if root[field].as_str()!=Some(value){return Err("mismatched exact overlay lineage");}
 }
 if root["floors"].as_u64()!=Some(5)||root["runtime_admitted"]!=false||root["coordinate_denominator_xz"].as_i64()!=Some(1_000_000)||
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
 if b.assignment!=parse_hex(pin.assign)?||b.solids.len()!=209||b.support_indices.is_empty(){return Err("unmatched known bearing shell");}
 let old:Value=serde_json::from_slice(base).map_err(|_|"bad exact shell JSON")?;
 let keep:Vec<Id>=root["removed_collider_record_sha256"].as_array().filter(|r|r.len()==4)
   .ok_or("missing four specific source deck removals")?.iter().map(ident).collect::<Result<_>>()?;
 let expected=pin.remove.map(parse_hex).into_iter().collect::<Result<Vec<_>>>()?;
 if keep!=expected{return Err("unapproved removal roster");}
 let mut retained=vec![];let mut removed=vec![];let mut observed=BTreeSet::new();
 for (src,solid) in old["raw_development_collision_solids"].as_array().ok_or("bad original shell solids")?.iter().zip(b.solids){
  let h=commitment(&bytes(src)?);
  if keep.contains(&h){
   if src["role"].as_str()!=Some("interior-deck-no-stairs")||!observed.insert(h){return Err("not a unique approved internal deck removal");}
   removed.push(solid);
  }else{retained.push(solid);}
 }
 if retained.len()!=205||removed.len()!=4{return Err("retained original deck or removed source bearing parts");}
 Ok(Model{context:p.context,base_decision:p.decision,overlay_id,retained,overlay:root})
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
pub(crate) fn project(base:&[u8],overlay:&[u8],context:Id,parcel:Id)->Result<Vec<VerifiedRationalVerticalPrism>>{
 let pin=PINS.iter().find(|p|parse_hex(p.parcel)==Ok(parcel)).ok_or("unknown fixed west instance")?;
 let mut model=verify(base,overlay,pin)?;
 model.context=context;
 for r in &mut model.retained {r.context=context;}
 let mut out=std::mem::take(&mut model.retained);
 add(&model,pin,&model.overlay,pin.stat,&mut out)?;
 let ds=model.overlay["doors"].as_array().filter(|a|a.len()==pin.doors).ok_or("wrong exact fixed west door roster")?;
 let mut seen=BTreeSet::new();let mut front=false;
 for door in ds{
  let id=ident(&door["door_id"])?;
  if !seen.insert(id){return Err("duplicate fixed west door identity");}
  let st=&door["state_payloads"];
  if id==parse_hex(pin.ext)?{
   if commitment(&bytes(&st["open"])?)!=parse_hex(pin.open)?||commitment(&bytes(&st["closed"])?)!=parse_hex(pin.closed)?{return Err("wrong fixed west exterior leaf");}
   front=true;
  }
  add(&model,pin,&st["open"],1,&mut out)?;
 }
 if !front||out.len()!=205+pin.stat+pin.doors{return Err("wrong fixed west physical roster");}
 Ok(out)
}
pub(crate) fn source(parcel:Id)->Option<(usize,[i64;4],[i64;2])>{
 let p=PINS.iter().find(|p|parse_hex(p.parcel)==Ok(parcel))?;
 let bounds=if p.x == -11 {B481} else {H736};
 Some((p.size,bounds,[p.x,5]))
}
const B481:[i64;4]=[-104351320000, 50456000000, -103425680000, 52043000000];
const H736:[i64;4]=[-96495640000, 55456000000, -95423360000, 57043000000];
