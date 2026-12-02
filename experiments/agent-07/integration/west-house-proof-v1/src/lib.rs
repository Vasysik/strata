//! Exact b481 and 736c fixed source physics; not an AGW stream.
use serde_json::{json,Value};
use std::collections::BTreeSet;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,Controller,Input,V,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1Terrain;
mod raw;
use raw::{decode,parse_hex,SourcePin,Result};
struct Pins{over:&'static str,base:&'static str,parcel:&'static str,decision:&'static str,assign:&'static str,ext:&'static str,open:&'static str,closed:&'static str,x:i64,raw:&'static str,hash:&'static str,size:usize,remove:[&'static str;4],stat:usize,doors:usize,target:&'static str}
const PINS:[Pins;2]=[Pins{over:"6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402",base:"acad7fe785e0b06024b200b4c3613303267b594fc345762cf8afd6088b2b35da",parcel:"b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f",decision:"a539d6ad752be0a2748c199da280cbeabaf61783a8318319950ec5cacaca483b",assign:"5be9587aaa3f72967409637f9b47caff1d24008fd01d2259e944134573193b0e",ext:"aabe65a51d4df18310813ef607b112f1235a8882c82b4955153f601bfc95fc72",open:"31fbb57e8111229cacde512b27f24a955344bca1b6322cfd0fe27f64761de2d3",closed:"5a42165b3df24526213b71b03d6df84847d2b88cd291b15ac3fb5852070263a5",x:-11,raw:"0547015018d54596b92d6a9f147abc7be2de7eaafdcce3a9f17aacff1efb6b4f",hash:"965db0020d9be4e79e99a69aa7ce7e0433f90eceb4593707c9f660338aa4cd30",size:281857,remove:["1f9a0f648dae9359b59b48797e6030befabd8724c74ce23dab8965fe3486fe68", "2cd9e1cc3dca228807ede1f97749680c8d3f192cf80083fbb91ee75a21559f35", "c1f86eb3ea25a078479542d0c02185d6778b820546ce3eedf440d9f01f168ae5", "8f53ff22ae36e115d156567f425a439a640dcfe231e6f62acba1a031a59ae48c"],stat:221,doors:31,target:"01-wc"},
Pins{over:"9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89",base:"b33c86c168dd7d34921499a32d296a2436748dd00379dc435b7a4a7d9e833597",parcel:"736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641",decision:"4a17b8886e6003d6e99f49ab918ec872b2ed77dfdb430ac2d05fd2d648c47ef3",assign:"2baafd1390bdb4d3ca42bcd3d5c0934d58a4c5354e0082d5e45b0e697233798b",ext:"c0c5793b6b3fd1c05269ca7e92be98a0d626f108760c08b43fc451be7692c5f6",open:"b182b0c0617958d8b6ff4107698d5d6e6bfdd3695f8e72afd604e229aad6f74f",closed:"30ba2caea6c4b104294d13cb637cbc939f4fd65efa8e77970c6a84995934fb13",x:-10,raw:"f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763",hash:"5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72",size:307002,remove:["d4cc7437e327aed9e52466087315c09430b317f963f6225ed1be9ea02ac498e3", "70be5771abbd833dbd4b7172f56b29315095dbff799798962f8b421861feed2b", "190147f2015197445a4ea3ee8b70a868fc34996b82e9d0b406860ccc2a1dc9ee", "9804ff01f89528ffda97b70e6d5460f4de49af1056df52a0748a65429695bce7"],stat:239,doors:36,target:"01-pantry"}];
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



fn scene(m:&Model,ts:&[TerrainTile],closed:bool,pin:&Pins)->Result<(World,VerifiedRationalVerticalPrism,usize)>{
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
   let mut leaf=vec![];
   add(m,pin,&states["closed"],1,&mut leaf)?;
   target=leaf.pop();
  }
  let selected=if closed&&id==parse_hex(pin.ext)?{"closed"}else{"open"};
  add(m,pin,&states[selected],1,&mut all)?;
 }
 if all.len()!=205+pin.stat+pin.doors{return Err("structural plus one leaf per threshold roster mismatch");}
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
fn route(s:&Value,pin:&Pins)->Result<Vec<Witness>>{
 let a=s.as_array().filter(|a|a.len()>=2&&a.len()<=50).ok_or("missing exact route")?;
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
 let mut prefix=route(&model.overlay["street_route"],pin)?;
 let stair=route(&model.overlay["stair_paths"][0],pin)?;
 if dist(prefix.last().ok_or("frontage endpoint")?.at,stair[0].at)>1e-8{return Err("street-stair discontinuity");}
 let end=prefix.len();
 prefix.extend(stair.into_iter().skip(1));
 let (open,_,count)=scene(&model,&t,false,pin)?;
 let (closed,leaf,_)=scene(&model,&t,true,pin)?;
 let mut routes=vec![];
 for target in ["01-kitchen",pin.target]{
  let mut path=prefix.clone();
  let room=route(&model.overlay["apartment_routes"][1][target],pin)?;
  if dist(path.last().ok_or("stair endpoint")?.at,room[0].at)>1e-8{return Err("stair-room discontinuity");}
  path.extend(room.into_iter().skip(1));
  routes.push(go(&open,&path,pin)?);
 }
 let closed=go(&closed,&prefix,pin)?;
 let cf=closed["feet"].as_array().and_then(|v|Some(V(v.first()?.as_f64()?,v.get(1)?.as_f64()?,v.get(2)?.as_f64()?)));
 let contact=cf.map(|V(x,_,z)|{
   let (xmin,xmax,zmin,zmax)=leaf.corners_xz_numerator_cm.iter().fold((i64::MAX,i64::MIN,i64::MAX,i64::MIN),|(a,b,c,d),[x,z]|(a.min(*x),b.max(*x),c.min(*z),d.max(*z)));
   (x-x.clamp(xmin as f64/1e8,xmax as f64/1e8)).hypot(z-z.clamp(zmin as f64/1e8,zmax as f64/1e8))
 });
 let grounded_closed=closed["status"]=="FAIL"&&closed["stationary_ticks"]==30&&closed["grounded"]==true
   &&closed["index"].as_u64().is_some_and(|i|(end as u64-3..end as u64).contains(&i))
   &&contact.is_some_and(|d|(0.296..=0.305).contains(&d));
 let paired=closed["reached"].as_array().zip(routes[0]["reached"].as_array()).is_some_and(|(c,o)|o.starts_with(c));
 let pass=routes.iter().all(|v|v["status"]=="PASS")&&grounded_closed&&paired;
 Ok(json!({"status":if pass{"PASS"}else{"FAIL"},"parcel":pin.parcel,"targets":["01-kitchen",pin.target],"open_routes":routes,"closed_front_only":closed,"paired_prefix":paired,
   "closed_leaf_contact_m":contact,"closed_leaf_physical_denial":grounded_closed,"original_retained":model.retained.len(),
   "explicitly_removed_internal_decks":model.removed.len(),"structure_and_door_prisms":count,"scope":"exact bounded original C1 and independent west home; fixed leaves; no dynamic or browser"}))
}
pub fn packet(bytes:&[u8])->Result<Value>{
 if bytes.len()>MAX_PACKET||bytes.get(..4)!=Some(b"WHP1"){return Err("wrong bounded WHP1 input");}
 let mut r=&bytes[4..];
 let mut field=||->Result<&[u8]>{
  let n=u32::from_le_bytes(r.get(..4).ok_or("short WHP1 field")?.try_into().map_err(|_|"invalid WHP1 length")?) as usize;
  let rest=&r[4..];let v=rest.get(..n).ok_or("truncated WHP1 field")?;r=&rest[n..];Ok(v)
 };
 let m=field()?;let tile=field()?;let base=field()?;let overlay=field()?;
 if !r.is_empty(){return Err("trailing WHP1 field");}
 proof(m,tile,base,overlay)
}
#[cfg(target_arch="wasm32")]
mod wasm;
