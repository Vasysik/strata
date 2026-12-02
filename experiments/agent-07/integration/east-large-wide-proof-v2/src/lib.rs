//! ELS2 isolated East planned parent; authentic C1 terrain and fixed real geometry only.
use std::collections::BTreeSet;
use serde_json::{json,Value};
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,Controller,Input,V,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1;
type Result<T>=std::result::Result<T,&'static str>;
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
const MAX_PACKET:usize=2*1024*1024;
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



#[derive(Clone)]
struct Witness{p:V,role:String}
fn asv(v:V)->[f64;3]{[v.0,v.1,v.2]}
fn dist(a:V,b:V)->f64{(a.0-b.0).hypot(a.2-b.2)}
fn safe(V(x,_,z):V)->bool{(500.35..=599.65).contains(&x)&&(300.35..=399.65).contains(&z)}
fn route(s:&Value)->Result<Vec<Witness>>{
 s.as_array().filter(|v|(2..=60).contains(&v.len())).ok_or("missing exact East route")?.iter().map(|v|{
  let a=v.as_array().filter(|a|a.len()==4).ok_or("wrong exact XZY witness")?;
  let p=V(i(&a[0])? as f64/100.,i(&a[2])? as f64/100.,i(&a[1])? as f64/100.);
  if !safe(p){return Err("witness outside precise local C1 bounds");}
  Ok(Witness{p,role:a[3].as_str().ok_or("missing East waypoint role")?.into()})
 }).collect()
}
fn observe(w:&World,path:&[Witness],joint:bool)->Result<Value>{
 let start=path[0].p;
 let mut actor=Controller::spawn_successor_near(w,start+V(0.,0.12,0.)).ok_or("actual source-native street spawn unreachable")?;
 let at=actor.position();
 if !actor.grounded()||actor.contact_material(w)!=1||dist(at,start)>0.095||!safe(at) {
  return Err("actor initial feet not supported by original A03 street");
 }
 let mut seen=vec![];let mut length=0.;let mut max_h=0f64;let mut max_y=0f64;
 let mut crossing=None;
 for (j,a) in path.iter().enumerate(){
  let mut done=false;let mut stall=0;
  let radius=0.059; // ordinary unchanged route-driver tolerance
  for _ in 0..1500{
   let p=actor.position();let d=dist(p,a.p);
   if d<=radius&&actor.grounded(){
    let tol=if a.role=="native-street-verge"{0.14}
     else if a.role.contains("landing")||matches!(a.role.as_str(),"kitchen"|"living"){0.045}
     else {0.33};
    if (p.1-a.p.1).abs()<=tol{
     seen.push(json!({"index":j,"role":a.role,"expected":asv(a.p),"feet":asv(p),"tick":actor.ticks(),
       "material":actor.contact_material(w)}));done=true;
    }
    break;
   }
   let speed=0.58;
   let (x,z)=if d<=radius{(0.,0.)}else{(speed*(a.p.0-p.0)/d,speed*(a.p.2-p.2)/d)};
   let ok=actor.tick(w,Input{x,z,..Input::default()});
   let q=actor.position();let h=dist(p,q);let y=(q.1-p.1).abs();
   if !ok||actor.recovery_count()!=0||!safe(q)||h>0.065||y>0.321{
    return Ok(json!({"status":"FAIL","reason":"movement envelope, domain, or recovery","role":a.role,
      "first_missing":j,"feet":asv(q),"expected":asv(a.p),"reached":seen,"tick":actor.ticks()}));
   }
   length+=h;max_h=max_h.max(h);max_y=max_y.max(y);
   if crossing.is_none()&&p.0>=590.25&&q.0<590.25&&(q.1-752.9401).abs()<0.045&&(344.85..=345.70).contains(&q.2){
     crossing=Some(asv(q));
   }
   stall=if h<0.0007&&y<0.0007{stall+1}else{0};
   if stall>=30{break;}
  }
  if !done{return Ok(json!({"status":"FAIL","reason":"actual route stopped before original waypoint","role":a.role,
    "first_missing":j,"feet":asv(actor.position()),"expected":asv(a.p),"reached":seen,"tick":actor.ticks(),
    "grounded":actor.grounded(),"material":actor.contact_material(w),"stationary_ticks":stall}));}
 }
 let end=actor.position();
 let mut seam=Value::Null;
 if joint{
  // Actual standing route ends inside upper B kitchen on west side.
  // A direct eastward request must hit the original structural end panel
  // just before weather joint, rather than a remote fixture or artificial wall.
  if (end.1-752.941).abs()>0.045||(end.2-338.18).abs()>0.06{return Err("wrong verified upper room stance for party wall denial");}
  let mut stop=0;let mut denied=false;let mut max_x=end.0;
  for _ in 0..250{
   let from=actor.position();
   if !actor.tick(w,Input{x:0.58,z:(338.18-from.2)*4.,..Input::default()})||actor.recovery_count()!=0{
    return Err("joint test attempted invalid motion");
   }
   let to=actor.position();max_x=max_x.max(to.0);
   if max_x>=581.75{break;}
   stop=if dist(from,to)<0.0007&&(from.1-to.1).abs()<0.0007{stop+1}else{0};
   if stop>=30{
    denied=actor.grounded()&&(max_x-581.2499).abs()<=0.003&&(to.1-752.9401).abs()<0.045;
    break;
   }
  }
  seam=json!({"blocked_at_actual_bearing_panel":denied,"foot_before":asv(end),"foot_after":asv(actor.position()),
   "tick":actor.ticks(),"stopped_ticks":stop,"nearest_x_m":max_x,"bearing_panel_start_x_m":581.55,
   "gap_spans_x_m":[581.75,582.25]});
 }
 Ok(json!({"status":"PASS","start":asv(at),"end":asv(end),"reached":seen,"ticks":actor.ticks(),
    "distance_m":length,"max_horizontal_tick_m":max_h,"max_vertical_tick_m":max_y,
    "recoveries":actor.recovery_count(),"joint_attempt":seam,"actual_east_c_plane_crossing":crossing}))
}
fn probe(a:&[u8],b:&[u8],reserve:&[u8],raw:&[u8])->Result<Value>{
 let t=tile(a,b)?;
 let x=candidate(reserve,raw)?;
 let house=x["sections"].as_array().ok_or("missing 2 sections")?;
 let (open,shapes,names,_)=build(&t,&x,None)?;
 let w=shapes.iter().zip(&names).filter(|(p,r)|r.as_str()=="west-core:bearing-end-panel"&&p.y_range_cm==[75294,75544])
  .find(|(p,_)|ext(p)[0]==58_155_000_000&&ext(p)[1]<=33_818_000_000&&ext(p)[3]>=33_818_000_000);
 if w.is_none(){return Err("not actual first-floor source bearing panel for joint control");}
 let mut reports=vec![];
 let mut pass=true;
 for (j,s) in house.iter().enumerate(){
  let mut walk=route(&s["street_route"])?;let entrance=walk.len()-2;
  let up=route(&s["vertical_routes"][0])?;
  let unit=route(&s["apartment_routes"][1][if j==0{"B/kitchen"}else{"C/living"}])?;
  let contact_ok=|a:&Witness,b:&Witness|dist(a.p,b.p)<1e-8&&(a.p.1-b.p.1).abs()<1e-8;
  if !contact_ok(walk.last().ok_or("no porch endpoint")?,&up[0])||!contact_ok(up.last().ok_or("no open stair landing")?,&unit[0]){
   return Err("source geometry and authored route are not continuous");
  }
  walk.extend(up.into_iter().skip(1));walk.extend(unit.into_iter().skip(1));
  let yes=observe(&open,&walk,j==0)?;
  let (closed,solids,_,leaf)=build(&t,&x,Some(j))?;
  let no=observe(&closed,&walk[..=entrance],false)?;
  let e=ext(&solids[leaf[j]]);
  let contact=no["feet"][2].as_f64().map(|z|e[1] as f64/1e8-z);
  let (strict_prefix,first_contact_limits)=no["reached"].as_array().zip(yes["reached"].as_array()).map(|(n,y)|{
    let exact=n.iter().zip(y).take_while(|(a,b)|a==b).count();
    if exact==n.len(){return (exact,true);}
    // At the last stoop witness the closed leaf can first constrain the
    // real body before the open run. Only accept divergence at that exact
    // measured physical contact, never at an earlier source point.
    if exact+1!=n.len()||y.len()<=exact{return (exact,false);}
    let a=&n[exact];let b=&y[exact];
    let az=a["feet"][2].as_f64();let bz=b["feet"][2].as_f64();
    (exact,a["expected"]==b["expected"]&&a["tick"]==b["tick"]&&a["role"]=="audited-verge-stoop-tread"
     &&az.zip(bz).is_some_and(|(m,n)|(m-n).abs()<0.01&&m+0.3001-(e[1] as f64/1e8)<1e-7
         &&(m+0.3001-e[1] as f64/1e8).abs()<1e-7))
  }).unwrap_or((0,false));
  let paired=first_contact_limits;
  let blocked=no["status"]=="FAIL"&&no["grounded"]==true&&no["stationary_ticks"]==30&&
    no["first_missing"].as_u64().is_some_and(|i|i<=entrance as u64&&i+3>=entrance as u64)&&
    contact.is_some_and(|d|(0.296..=0.305).contains(&d));
  let gate=yes["status"]=="PASS"&&blocked&&paired&&(j!=0||yes["joint_attempt"]["blocked_at_actual_bearing_panel"]==true);
  pass&=gate;
  let mut offsets=vec![];
  if j==1{
    for off_cm in [-25i64,25]{
      let mut offset=walk.clone();let mut control_count=0;
      for q in &mut offset{
        if q.role=="unit-hall"&&(q.p.2-345.28).abs()<1e-9{
          // Approach lead compensates ordinary +/-5.9cm controller
          // witness radius. The actual transverse target stays +/-25cm.
          let approach_lead=if control_count==0{0.055*(off_cm as f64).signum()}else{0.};
          q.p.2+=off_cm as f64/100.+approach_lead;control_count+=1;
        }
      }
      if control_count!=2{return Err("off-center control did not target both original ends of the actual clear crossing");}
      let x=observe(&open,&offset,false)?;
      let crossing=x["actual_east_c_plane_crossing"][2].as_f64();
      let target=345.28+off_cm as f64/100.;
      let actual=x["status"]=="PASS"&&x["recoveries"]==0
        &&crossing.is_some_and(|z|(z-target).abs()<=0.07&&(z-345.28)*(off_cm as f64).signum()>=0.25);
      pass&=actual;
      offsets.push(json!({"target_offset_cm":off_cm,"physical_pass":actual,
        "crossing_deviation_cm":crossing.map(|z|(z-345.28)*100.),"run":x}));
    }
  }
  reports.push(json!({"status":if gate{"PASS"}else{"FAIL"},"open":yes,"closed_front_only":no,
    "closed_leaf_contact_m":contact,"actual_closed_denial":blocked,"same_prefix_before_contact":paired,"ordinary_offset_controls":offsets,"exact_prefix_count":strict_prefix,"door_id":DOORS[j]}));
 }
 Ok(json!({"status":if pass{"PASS"}else{"FAIL"},"actual_sections":reports,"total_physical_shapes":shapes.len(),
  "common_sill_m":750.24,"first_upper_floor_m":752.94,"no_natural_cut":true,
  "scope":"ordinary route tolerance incl actual intentional off-center controls; two fixed exterior leaf pairs; East proposal only, no browser or occupancy"}))
}
pub fn proof(m:&[u8],t:&[u8],reserve:&[u8],raw:&[u8])->Result<Value>{probe(m,t,reserve,raw)}
pub fn packet(bytes:&[u8])->Result<Value>{
 if bytes.len()>MAX_PACKET||bytes.get(..4)!=Some(b"ELS2"){return Err("wrong East bounded ELS2 request");}
 let mut r=&bytes[4..];
 let mut q=||->Result<&[u8]>{
  let n=u32::from_le_bytes(r.get(..4).ok_or("short ELS2 field")?.try_into().map_err(|_|"bad ELS2 read length")?) as usize;
  let rest=&r[4..];let v=rest.get(..n).ok_or("truncated ELS2 field")?;r=&rest[n..];Ok(v)
 };
 let m=q()?;let t=q()?;let reserve=q()?;let output=q()?;
 if !r.is_empty(){return Err("stray ELS2 bytes");}
 proof(m,t,reserve,output)
}
#[cfg(target_arch="wasm32")]
mod wasm;
