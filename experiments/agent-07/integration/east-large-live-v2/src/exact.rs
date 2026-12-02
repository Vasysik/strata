//! ELV2 exact isolated East planned parent; authentic C1 terrain and fixed real geometry only.
use std::collections::BTreeSet;
use serde_json::Value;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1;
pub(crate) type Result<T>=std::result::Result<T,&'static str>;
const RAW:&str="2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a";
const PREV:&str="5bf20b20727f7c1dbbd63120b43ce93633d886c5afdcd0a3d1a13d2510aff0b7";
const DATA:&str="e6a1b8e811047a2b3eca593f0796276ebacd4fb2998cddb0041e30f6b1facda7";
const RESERVE:&str="d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83";
const PARENT:&str="3cb4a0f0e1bc12f1bb1b5ace61d90ca47f79601ac62f3825d53ab7e686e52e04";
const PARCEL:&str="99c30bc147afd069baf9d02b769833f6acc78593fc184a30441ef86c9b1f74fa";
const ASSIGN:&str="6caf9e29a7d3516853a29a3829f4b3049462c7539b8a6f3c46ccf37c0812b03c";
const NATURE:&str="9dc157160bf151945e7d7c23ef6b03f69273703adeed61d1e51145b9df9e1e86";
const ZIP:&str="1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17";
const TSV:&str="4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2";
const MANIFEST:&str="f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const WORLD:&str="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const TILE_RAW:&str="1c03da2486e25d12a3b7733ab18381f4d932e18cf5affbf59c960de6ee76c717";
const TILE_ID:&str="3cd3653396ac11806544b5f22121f9c82075b3fceeb74b3a4e98a9c422e763c6";
const DOORS:[&str;2]=["41b843fb72808d1eccae998f23bb26974fc7fb706be4f879585d5562c4e3909f",
 "9e7f09a9a398551d6c67110362a797c12e6d2f0107174d7aad0900e2e41cacf4"];
const FRAME:Frame=Frame{origin:[0;3],horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
fn id(s:&str)->Result<Id>{
 if s.len()!=64||!s.is_ascii(){return Err("bad ELS2 digest");}
 let mut out=[0;32];for(i,b)in out.iter_mut().enumerate(){*b=u8::from_str_radix(&s[2*i..2*i+2],16).map_err(|_|"bad ELS2 hex")?;}Ok(out)
}
fn hash(b:&[u8],pin:&str)->Result<()>{
 if commitment(b)==id(pin)?{Ok(())}else{Err("wrong exact East original byte digest")}
}
fn i(v:&Value)->Result<i64>{v.as_i64().ok_or("source coordinate not exact integer")}
fn pair(v:&Value)->Result<[i64;2]>{
 let a=v.as_array().filter(|a|a.len()==2).ok_or("source coordinate pair required")?;
 Ok([i(&a[0])?,i(&a[1])?])
}
fn field(v:&Value,values:&[(&str,&str)])->Result<()>{
 if values.iter().all(|(k,x)|v[*k].as_str()==Some(*x)){Ok(())}else{Err("unmatched actual East source lineage")}
}
fn tile(m:&[u8],t:&[u8])->Result<TerrainTile>{
 if m.len()!=160||t.len()!=1057{return Err("wrong C1 original representation size");}
 hash(m,MANIFEST)?;hash(t,TILE_RAW)?;
 let m=Manifest::decode(m).map_err(|_|"bad East source C1 manifest")?;
 if m.world_id().bytes()!=id(WORLD)?{return Err("foreign East source C1 world");}
 let c=C1::decode(t,&m).map_err(|_|"East source C1 tile decode")?;
 let s=id(TILE_ID)?;
 if c.chunk.cx!=5||c.chunk.cz!=3||c.epoch!=6||c.layer!=0||c.material as u16!=1
  ||c.hash(&m).map_err(|_|"East C1 hash")?!=s||c.encode(&m).map_err(|_|"East C1 canonical roundtrip")?!=t{
  return Err("foreign tide, geometry, or epoch in East original C1");
 }
 Ok(TerrainTile{chunk:[5,3],origin:[c.origin.x,c.origin.y,c.origin.z],source_hash:s,step_cm:c.step_cm,
  heights:c.heights.try_into().map_err(|_|"East C1 height count")?,material:1,layer:0,epoch:6})
}
fn candidate(base:&[u8],raw:&[u8])->Result<Value>{
 hash(base,RESERVE)?;hash(raw,RAW)?;
 if raw.len()!=1436688||!raw.is_ascii()||base.len()!=2857{return Err("unmatched exact source representation");}
 let b:Value=serde_json::from_slice(base).map_err(|_|"invalid exact east reserve")?;
 field(&b,&[("input_archive_sha256",ZIP),("assignments_sha256",TSV),("nature_tile_sha256",NATURE)])?;
 field(&b["selected_parent"],&[("parent_reserve_id",PARENT),("host_parcel_id",PARCEL),("host_assignment_id",ASSIGN)])?;
 if b["selected_parent"]["merge_applied"]!=false||b["selected_parent"]["capacity_reallocated"].as_u64()!=Some(0){return Err("actual parent authorization drift");}
 let v:Value=serde_json::from_slice(raw).map_err(|_|"bad actual two-section room source")?;
 field(&v,&[("schema","STRATA_A05_DEV_TWO_SECTION_PARENT_V1"),("parent_reserve_raw_sha256",RESERVE),
  ("source_raw_sha256",ZIP),("source_native_east_assignment_sha256",TSV),("original_parcel_id",PARCEL),
  ("original_assignment_id",ASSIGN),("parent_reserve_id",PARENT),("content_sha256",DATA)])?;
 let mut content=v.as_object().ok_or("candidate object invalid")?.clone();
 content.remove("content_sha256");
 if domain_hash(b"STRATA/a05-two-section-parent/v1",&serde_json::to_vec(&content).map_err(|_|"candidate canonical digest")?)!=id(DATA)?
  ||v["inhabitable_join"]!=false||v["proposed_not_applied"]!=true||v["runtime_admitted"]!=false||v["occupancy_asserted"]!=false
  ||v["section_count"].as_u64()!=Some(2)||v["shared_sill_y_cm"].as_i64()!=Some(75024)||v["roof_y_cm"].as_i64()!=Some(76374)
  ||v["original_assignment_raw_capacity"].as_i64()!=Some(108)||v["site_phase_source_epoch"].as_i64()!=Some(3){
   return Err("candidate historical intent/sill/section authority mismatch");
 }
 let revision=&v["playability_revision"];
 if revision["parent_raw_sha256"].as_str()!=Some(PREV)||revision["held_open_pose_change_count"].as_u64()!=Some(10)
 ||revision["minimum_geometric_side_margin_cm"].as_u64()!=Some(25)||revision["unmodified_base_geometry_and_external_leaves"]!=true
 ||revision["slab_or_structure_mutation"]!=false||revision["runtime_admitted"]!=false{
   return Err("unmatched exact authored wider hold-open revision");
 }
 let w=revision["collision_witnesses"].as_array().filter(|a|a.len()==10).ok_or("missing 10 exact wider passage witnesses")?;
 for (j,q) in w.iter().enumerate(){
   if q["section"].as_u64()!=Some((j/5) as u64)||q["floor"].as_u64()!=Some((j%5) as u64)
    ||q["new_clear_cm"].as_u64()!=Some(145)||q["old_clear_cm"].as_u64()!=Some(63)
    ||q["centerline_world_z_cm"].as_u64()!=Some(34528)||q["closed_pose_unchanged"]!=true{
      return Err("authored wider gap did not preserve source closed identity");
   }
 }
 Ok(v)
}
fn add(a:&Value,label:&str,context:Id,source:Id,prisms:&mut Vec<VerifiedRationalVerticalPrism>,roles:&mut Vec<String>)->Result<std::ops::Range<usize>>{
 let range=prisms.len();
 for q in a.as_array().filter(|a|!a.is_empty()&&a.len()<=600).ok_or("unbounded structural packet")?{
  if q["kind"].as_str()!=Some("extruded-quad-xzy")||q["xz_denominator"].as_i64()!=Some(1){return Err("unexpected East exact source shape");}
  let v=q["corners_xz_numerator_cm"].as_array().filter(|v|v.len()==4).ok_or("East exact structural quad missing")?;
  let c=[pair(&v[0])?,pair(&v[1])?,pair(&v[2])?,pair(&v[3])?];
  if c.into_iter().any(|[x,z]|!(50_000..=60_000).contains(&x)||!(30_000..=40_000).contains(&z)){
   return Err("new building geometry spills outside verified A03 tile");
  }
  let y=pair(&q["y_range_cm"])?;
  if y[0]>=y[1]||!(74_000..=77_000).contains(&y[0])||!(74_000..=77_000).contains(&y[1]){return Err("East section height bounds");}
  let mut key=source.to_vec();key.extend((prisms.len() as u32).to_le_bytes());
  prisms.push(VerifiedRationalVerticalPrism{context,source_decision:source,
    collider:domain_hash(b"STRATA/a07-els2-exact-reserve-prism/v1",&key),
    corners_xz_numerator_cm:c.map(|p|p.map(|n|n*1_000_000)),y_range_cm:y,material:2});
  roles.push(format!("{label}:{}",q["role"].as_str().ok_or("missing source prism role")?));
 }
 Ok(range..prisms.len())
}
fn ext(p:&VerifiedRationalVerticalPrism)->[i64;4]{
 p.corners_xz_numerator_cm.into_iter().fold([i64::MAX,i64::MAX,i64::MIN,i64::MIN],
  |[a,b,c,d],[x,z]|[a.min(x),b.min(z),c.max(x),d.max(z)])
}
fn build(t:&TerrainTile,v:&Value,closed:Option<usize>)->Result<(World,Vec<VerifiedRationalVerticalPrism>,Vec<String>,[usize;2])>{
 let sections=v["sections"].as_array().filter(|s|s.len()==2).ok_or("missing actual two sections")?;
 let context=id(RESERVE)?;let mut decisions=BTreeSet::new();
 let mut solids=vec![];let mut roles=vec![];let mut leaves=[0;2];let mut doors=BTreeSet::new();
 for (j,s) in sections.iter().enumerate(){
  field(s,&[("source_terrain_sha256",NATURE),("parcel_id",PARCEL),("assignment_id",ASSIGN)])?;
  if s["floor_count"].as_i64()!=Some(5)||s["vertical_pitch_cm"].as_i64()!=Some(270)
   ||s["stairs"]["width_cm"].as_i64()!=Some(112)||s["existing_geometry_replaced"]!=false{
    return Err("unmatched exact staged East section geometry");
  }
  let source=domain_hash(b"STRATA/a07-els2-section/v1",&[j as u8]);decisions.insert(source);
  let set=add(&s["raw_development_collision_solids"],if j==0{"west-core"}else{"east-core"},context,source,&mut solids,&mut roles)?;
  if set.len()!=581-j{return Err("wrong East section structural prism count");}
  let ds=s["doors"].as_array().filter(|a|a.len()==71).ok_or("wrong exact selected East door roster")?;
  for (i,door) in ds.iter().enumerate(){
   let door_id=id(door["door_id"].as_str().ok_or("missing exact East door identity")?)?;
   if !doors.insert(door_id){return Err("duplicate East door identity");}
   if i==0{
    field(door,&[("name","exterior"),("door_id",DOORS[j])])?;
    leaves[j]=solids.len();
   }
   let state=if i==0&&closed==Some(j){"closed"}else{"open"};
   if add(&door["state_payloads"][state]["raw_development_collision_solids"],if i==0{"exterior"}else{"interior-door"},
      context,source,&mut solids,&mut roles)?.len()!=1{return Err("expected exactly one state per authentic leaf");}
  }
 }
 let shared=id(DATA)?;decisions.insert(shared);
 let joint=add(&v["joint_geometry"]["raw_development_collision_solids"],"joint",context,shared,&mut solids,&mut roles)?;
 if joint.len()!=4||solids.len()!=1307{return Err("wrong sealed joint/whole structure roster");}
 for n in joint{
  let a=ext(&solids[n]);
  if a[0]!=58_175_000_000||a[2]!=58_225_000_000{return Err("wrong exact two-section joint width");}
 }
 let bs=solids.iter().map(ext).collect::<Vec<_>>();
 for (i,p) in solids.iter().enumerate(){
  let a=bs[i];
  for (j,q) in solids.iter().enumerate().skip(i+1){
   let b=bs[j];
   if a[0]<b[2]&&b[0]<a[2]&&a[1]<b[3]&&b[1]<a[3]&&shares_volume(p,q){
    return Err("positive volume overlap in actual East structure or selected leaves");
   }
  }
 }
 let world=World::from_verified_successor_terrain(FRAME,&[t.clone()]).map_err(|_|"actual uncut East source terrain rejected")?
  .with_verified_rational_vertical_prisms(FRAME,context,&decisions,&solids)
  .map_err(|_|"East true source solid rejected")?;
 Ok((world,solids,roles,leaves))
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




pub(crate) fn source_world(m:&[u8],t:&[u8],reserve:&[u8],raw:&[u8],variant:u32)->Result<World>{
 let source=tile(m,t)?;let model=candidate(reserve,raw)?;
 let closed=match variant{0=>None,1=>Some(0),2=>Some(1),_=>return Err("invalid immutable ELV2 selection")};
 Ok(build(&source,&model,closed)?.0)
}
