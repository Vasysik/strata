//! Exact-input local A07 fixed interior route proof; no public/AGS1/AGC2 entry point.
use serde_json::{json, Value};
use std::collections::BTreeSet;
use strata_a07_controller::{
    c1::{Frame, Id, TerrainTile}, successor_prism::VerifiedRationalVerticalPrism,
    Controller, Input, World, V,
};
use strata_core::{commitment, domain_hash, Manifest};
use strata_world::records::TerrainTile as C1Terrain;

type Result<T> = std::result::Result<T, &'static str>;

const HEAVY_RAW: &str = "2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14";
const HEAVY_DECISION: &str = "fca8cd9f87d300d361a97da2d422e81f36077cc35a6eebf414c1537a5ac7c54e";
const PARCEL: &str = "6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f";
const CONTEXT: &str = "93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0";
const NATURE: &str = "8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const MANIFEST: &str = "f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const SOURCE_WORLD: &str = "c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const TILE_RAW: &str = "037fb3f0ad00ead5f912c9fc0f3b40e0121ee18f42475b2152f169675d62014b";
const TILE_ID: &str = "ce32853fbe9c9f26ba1d5a242236dfbc849389e49db7651fb3e5ea3708eef6a8";
const FRAME: Frame=Frame{origin:[0;3],horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
const MAX_PACKET: usize = 1024 * 1024;

fn pin(s:&str)->Result<Id>{
    if s.len()!=64 || !s.is_ascii(){return Err("invalid pin");}
    let mut out=[0;32];
    for (i,b) in out.iter_mut().enumerate(){*b=u8::from_str_radix(&s[i*2..i*2+2],16).map_err(|_|"invalid pin")?;}
    Ok(out)
}

fn tile(manifest_raw:&[u8], raw:&[u8])->Result<TerrainTile>{
    if manifest_raw.len()!=160 || commitment(manifest_raw)!=pin(MANIFEST)? || raw.len()!=1057 || commitment(raw)!=pin(TILE_RAW)? {
        return Err("unmatched exact C1 carrier");
    }
    let m=Manifest::decode(manifest_raw).map_err(|_|"bad C1 manifest")?;
    if m.world_id().bytes()!=pin(SOURCE_WORLD)?{return Err("wrong local terrain WorldId");}
    let v=C1Terrain::decode(raw,&m).map_err(|_|"bad C1 terrain")?;
    let hash=pin(TILE_ID)?;
    if v.chunk.cx != -10 || v.chunk.cz!=4 || v.layer!=0 || v.epoch!=6
        || v.hash(&m).map_err(|_|"bad C1 terrain hash")?!=hash || v.encode(&m).map_err(|_|"cannot re-encode C1 terrain")?!=raw {
        return Err("noncanonical or foreign C1 carrier tile");
    }
    Ok(TerrainTile{chunk:[-10,4],origin:[v.origin.x,v.origin.y,v.origin.z],
        source_hash:hash,step_cm:v.step_cm,heights:v.heights.try_into().map_err(|_|"invalid C1 samples")?,
        material:v.material as u16,layer:v.layer,epoch:v.epoch})
}

fn i(v:&Value)->Result<i64>{v.as_i64().ok_or("integer required")}
fn pair(v:&Value)->Result<[i64;2]>{
    let p=v.as_array().filter(|v|v.len()==2).ok_or("pair required")?;
    Ok([i(&p[0])?,i(&p[1])?])
}
fn xyz(V(x,y,z):V)->[f64;3]{[x,y,z]}
fn horizontal(a:V,b:V)->f64{(a.0-b.0).hypot(a.2-b.2)}
fn covered(V(x,_,z):V)->bool{(-999.65..=-900.35).contains(&x)&&(400.35..=499.65).contains(&z)}

struct Route {
    waypoints: Vec<(V,String)>,
    prisms: Vec<VerifiedRationalVerticalPrism>,
    roles:Vec<String>,
    context:Id,
    source:Id,
}

fn civ(raw:&[u8])->Result<Route>{
    if raw.len()>512*1024 || commitment(raw)!=pin(HEAVY_RAW)? || !raw.is_ascii(){return Err("unmatched exact heavy slab bytes");}
    let p:Value=serde_json::from_slice(raw).map_err(|_|"invalid heavy JSON")?;
    if p["parcel_id"].as_str()!=Some(PARCEL) || p.get("a05_admission")!=Some(&Value::Null)
        || p.get("a07_admission")!=Some(&Value::Null) || p["draw_double_sided"].as_bool()!=Some(true) {
        return Err("unverified producer scope or parcel");
    }
    let mut decision=p["decision"].as_object().ok_or("missing native allocation decision")?.clone();
    for (field,expected) in [("parcel_id",PARCEL),("purpose","housing"),("source_nature_sha256",NATURE),
        ("grammar","late-stepped-heavy-panel-slab"),("decision_id",HEAVY_DECISION)] {
        if decision.get(field).and_then(Value::as_str)!=Some(expected) {return Err("heavy decision lineage mismatch");}
    }
    if decision.get("levels").and_then(Value::as_u64)!=Some(8) ||
        decision.get("no_fill_cut").and_then(Value::as_bool)!=Some(true) ||
        !decision.get("internal_stairs_rise_run_cm").and_then(Value::as_array).is_some_and(|a|
            a.len()==7 && a.iter().all(|f| f.as_array().is_some_and(|q|q.len()==19))) {
        return Err("expected exact eight levels and seven 19-step flights");
    }
    let source=pin(HEAVY_DECISION)?;
    let context=pin(CONTEXT)?;
    decision.remove("decision_id");
    if domain_hash(b"STRATA/a00-dev-stepped-heavy-housing/v1",&serde_json::to_vec(&decision).map_err(|_|"bad canonical heavy decision")?)!=source {
        return Err("heavy decision body mismatch");
    }
    let a=p["raw_development_collision_solids"].as_array().filter(|a|a.len()==303).ok_or("missing 303 raw prisms")?;
    let mut prisms=vec![];
    let mut roles=vec![];
    for (j,v) in a.iter().enumerate(){
        if v["kind"].as_str()!=Some("extruded-quad-xzy") || v["xz_denominator"].as_i64()!=Some(1_000_000){
            return Err("invalid rational prism type");
        }
        let q=v["corners_xz_numerator_cm"].as_array().filter(|x|x.len()==4).ok_or("quad required")?;
        let corners=[pair(&q[0])?,pair(&q[1])?,pair(&q[2])?,pair(&q[3])?];
        if corners.into_iter().any(|[x,z]|x< -100_000_000_000 || x> -90_000_000_000 || !(40_000_000_000..=50_000_000_000).contains(&z)){
            return Err("heavy slab prism outside verified source tile");
        }
        let mut digest_input=source.to_vec();
        digest_input.extend((j as u32).to_le_bytes());
        prisms.push(VerifiedRationalVerticalPrism{context,source_decision:source,
            collider:domain_hash(b"STRATA/a07-heavy-proof-prism/v1",&digest_input),
            corners_xz_numerator_cm:corners,y_range_cm:pair(&v["y_range_cm"])?,material:2});
        roles.push(v["role"].as_str().ok_or("missing honest prism role")?.to_owned());
    }
    let a=p["decision"]["proposed_walk_waypoints_xz_numerator_y_cm"].as_array()
        .filter(|a|a.len()==158).ok_or("missing 158 source waypoints")?;
    let mut waypoints=vec![];
    for v in a {
        let q=v.as_array().filter(|x|x.len()==4).ok_or("invalid waypoint")?;
        let p=V(i(&q[0])? as f64/100_000_000.,i(&q[2])? as f64/100.,i(&q[1])? as f64/100_000_000.);
        if !covered(p){return Err("waypoint outside covered tile");}
        waypoints.push((p,q[3].as_str().ok_or("missing waypoint role")?.to_owned()));
    }
    if waypoints.first().map(|x|x.1.as_str())!=Some("surveyed-street-edge") ||
        waypoints.last().map(|x|x.1.as_str())!=Some("shared-turn-landing"){return Err("not an end-to-end heavy slab route");}
    Ok(Route{waypoints,prisms,roles,context,source})
}

fn nearby(route:&Route,V(x,y,z):V)->Vec<Value>{
    let mut found=Vec::new();
    for (i,s) in route.prisms.iter().enumerate(){
        let xs=s.corners_xz_numerator_cm.map(|p|p[0] as f64/100_000_000.);
        let zs=s.corners_xz_numerator_cm.map(|p|p[1] as f64/100_000_000.);
        let lo=[xs.iter().copied().fold(f64::INFINITY,f64::min),zs.iter().copied().fold(f64::INFINITY,f64::min)];
        let hi=[xs.iter().copied().fold(f64::NEG_INFINITY,f64::max),zs.iter().copied().fold(f64::NEG_INFINITY,f64::max)];
        let [lo_y,hi_y]=s.y_range_cm.map(|v|v as f64/100.);
        if x>=lo[0]-0.45 && x<=hi[0]+0.45 && z>=lo[1]-0.45 && z<=hi[1]+0.45 && y+1.85>=lo_y && y-0.35<=hi_y {
            found.push(json!({"role":route.roles[i],"lo_xz_m":lo,"hi_xz_m":hi,"y_cm":s.y_range_cm}));
        }
    }
    found
}

fn trace(world:&World, route:&Route)->Result<Value>{
    let toe=route.waypoints[0].0;
    let q=route.waypoints[1].0;
    let len=horizontal(toe,q);
    if len<0.05 {return Err("invalid first tread direction");}
    let anchor=V(toe.0-(q.0-toe.0)*0.65/len,toe.1+0.12,toe.2-(q.2-toe.2)*0.65/len);
    let mut player=Controller::spawn_successor_near(world,anchor).ok_or("unreachable bounded real street spawn")?;
    let start=player.position();
    if !covered(start) || !player.grounded() || player.contact_material(world)!=1 ||
        horizontal(start,toe)<0.48 || horizontal(start,anchor)>0.105 {
        return Err("initial feet not on real ground before frontage");
    }
    let mut reached=vec![];
    let mut path_len=0.;
    let mut max_step=0f64;
    let mut max_vertical=0f64;
    for (j,(target,role)) in route.waypoints.iter().enumerate(){
        let mut stall=0;
        let mut complete=false;
        for _ in 0..1000 {
            let from=player.position();
            let dist=horizontal(from,*target);
            if dist<=0.075 {
                let tolerance=if role.ends_with("-landing") || role=="flight-exit" {0.045}else{0.33};
                if (from.1-target.1).abs()<=tolerance && player.grounded() {
                    reached.push(json!({"index":j,"role":role,"expected_m":xyz(*target),
                        "feet_m":xyz(from),"tick":player.ticks(),"material":player.contact_material(world)}));
                    complete=true;
                }
                break;
            }
            let scale=0.58;
            let good=player.tick(world,Input{x:scale*(target.0-from.0)/dist,z:scale*(target.2-from.2)/dist,..Input::default()});
            let now=player.position();
            let step=horizontal(now,from);
            let vertical=(now.1-from.1).abs();
            if !good || player.recovery_count()!=0 || !covered(now) || step>0.065 || vertical>0.321 {
                return Ok(json!({"status":"FAIL","reason":"controller movement envelope or recovery",
                    "reached":reached,"first_blocked_index":j,"role":role,"target_m":xyz(*target),
                    "feet_m":xyz(now),"tick":player.ticks(),"nearby_prisms":nearby(route,now),
                    "sample_horizontal_m":step,"sample_vertical_m":vertical}));
            }
            path_len+=step;
            max_step=max_step.max(step);
            max_vertical=max_vertical.max(vertical);
            stall=if step<0.0007{stall+1}else{0};
            if stall>=30{break;}
        }
        if !complete {
            let now=player.position();
            return Ok(json!({"status":"FAIL","reason":"waypoint unreachable at natural support, or existing collision blocks",
                "reached":reached,"first_blocked_index":j,"role":role,"target_m":xyz(*target),
                "feet_m":xyz(now),"tick":player.ticks(),"material":player.contact_material(world),
                "grounded":player.grounded(),"remaining_horizontal_m":horizontal(now,*target),
                "stationary_ticks":stall,"nearby_prisms":nearby(route,now)}));
        }
    }
    let end=player.position();
    Ok(json!({"status":"PASS","begin_m":xyz(start),"end_m":xyz(end),"reached":reached,
        "max_horizontal_tick_m":max_step,"max_vertical_tick_m":max_vertical,
        "actual_path_length_m":path_len,"ticks":player.ticks(),"recoveries":player.recovery_count(),
        "route":"real ground through entrance and seven floors of alternating supported stairs, no teleport/jump/crouch/fallback"}))
}


const OVERLAY: &str = "be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2";
const DOOR: &str = "55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce";
const STATIC: &str = "d85abd6deebdb063916dd040b8995c8a187d480350199b71dc31bca6e6ef636a";
const OPEN: &str = "896239596d3d404d61d95b1c69500ca393330b7002329411d3400443ad77bd90";
const CLOSED: &str = "f83e92926b404ef6d3cff3185918df13c9b43f70f5d4ea0f465e8d206262e207";

fn serialized_pin(v:&Value, expected:&str)->Result<()>{
    if commitment(&serde_json::to_vec(v).map_err(|_|"noncanonical interior subrecord")?)!=pin(expected)? {
        return Err("interior part digest mismatch");
    }
    Ok(())
}
fn add_parts(route:&mut Route, part:&Value, source:Id, name:&str)->Result<std::ops::Range<usize>>{
    let a=part["raw_development_collision_solids"].as_array().ok_or("missing typed interior prisms")?;
    let start=route.prisms.len();
    for v in a{
        if v["kind"].as_str()!=Some("extruded-quad-xzy") || i(&v["xz_denominator"])?!=1_000_000 {
            return Err("wrong interior prism type");
        }
        let q=v["corners_xz_numerator_cm"].as_array().filter(|x|x.len()==4).ok_or("interior quad required")?;
        let corners=[pair(&q[0])?,pair(&q[1])?,pair(&q[2])?,pair(&q[3])?];
        if corners.into_iter().any(|[x,z]|!(-100_000_000_000..=-90_000_000_000).contains(&x)
            || !(40_000_000_000..=50_000_000_000).contains(&z)){return Err("interior outside exact tile");}
        let mut digest_input=source.to_vec();
        digest_input.extend((route.prisms.len() as u32).to_le_bytes());
        route.prisms.push(VerifiedRationalVerticalPrism{context:route.context,source_decision:source,
            collider:domain_hash(b"STRATA/a07-fixed-interior-prism/v1",&digest_input),
            corners_xz_numerator_cm:corners,y_range_cm:pair(&v["y_range_cm"])?,material:2});
        route.roles.push(format!("{name}:{}",v["role"].as_str().ok_or("missing actual interior prism role")?));
        if route.prisms.len()>1000{return Err("fixed interior prism budget");}
    }
    Ok(start..route.prisms.len())
}
fn layer(route:&mut Route, p:&Value, source:Id, close:bool)->Result<std::ops::Range<usize>>{
    let static_part=&p["static_overlay"];
    serialized_pin(static_part,STATIC)?;
    add_parts(route,static_part,source,"static")?;
    let portals=p["portals"].as_array().filter(|a|a.len()==70).ok_or("expected 70 exact named doors")?;
    let mut found=None;
    let mut ids=BTreeSet::new();
    for portal in portals{
        let id=portal["door_id"].as_str().ok_or("door identifier missing")?;
        let name=portal["name"].as_str().ok_or("door name missing")?;
        if !ids.insert(pin(id)?){return Err("duplicate stable door");}
        let state=&portal["state_payloads"];
        let chosen=if id==DOOR{
            if name!="00A-entry"{return Err("wrong target door");}
            serialized_pin(&state["open"],OPEN)?;
            serialized_pin(&state["closed"],CLOSED)?;
            if close { "closed" } else { "open" }
        }else{"open"};
        let added=add_parts(route,&state[chosen],source,name)?;
        if added.len()!=1{return Err("exactly one leaf per state");}
        if id==DOOR{found=Some(added);}
    }
    found.ok_or("named leaf absent")
}
fn points(v:&Value, label:&str)->Result<Vec<(V,String)>>{
    v.as_array().filter(|a|a.len()>=2).ok_or("missing covered interior route")?.iter().map(|v|{
        let q=v.as_array().filter(|a|a.len()==3).ok_or("wrong route format")?;
        let point=V(i(&q[0])? as f64/100_000_000.,i(&q[2])? as f64/100.,i(&q[1])? as f64/100_000_000.);
        if !covered(point){return Err("interior waypoint outside exact tile");}
        Ok((point,format!("{label}-landing")))
    }).collect()
}
fn leaf_clearance(prism:&VerifiedRationalVerticalPrism,V(x,_,z):V)->f64{
    let p=prism.corners_xz_numerator_cm.map(|q|q.map(|v|v as f64/100_000_000.));
    let mut best=f64::INFINITY;
    for j in 0..4{
        let [a,b]=p[j];let [c,d]=p[(j+1)%4];let dx=c-a;let dz=d-b;
        let t=(((x-a)*dx+(z-b)*dz)/(dx*dx+dz*dz)).clamp(0.,1.);
        best=best.min((x-a-t*dx).hypot(z-b-t*dz));
    }
    best
}
fn world(t:TerrainTile, route:&Route, source:Id)->Result<World>{
    World::from_verified_successor_terrain(FRAME,&[t])
        .map_err(|_|"cannot prepare exact natural tile")?
        .with_verified_rational_vertical_prisms(FRAME,route.context,&BTreeSet::from([route.source,source]),&route.prisms)
        .map_err(|_|"cannot prepare actual base plus interior/leaf rational prisms")
}
pub fn proof(manifest:&[u8], terrain:&[u8], raw:&[u8], overlay:&[u8])->Result<Value>{
    let overlay_source=pin(OVERLAY)?;
    if overlay.len()!=483175 || !overlay.is_ascii() || commitment(overlay)!=overlay_source {
        return Err("wrong canonical authored interior bytes");
    }
    let p:Value=serde_json::from_slice(overlay).map_err(|_|"invalid interior JSON")?;
    if p["schema"].as_str()!=Some("STRATA_A05_DEV_HEAVY_APARTMENTS_V1")
        ||p["parcel_id"].as_str()!=Some(PARCEL)||p["base_raw_sha256"].as_str()!=Some(HEAVY_RAW){
        return Err("interior context or base drift");
    }
    let mut open_route=civ(raw)?;
    let _=layer(&mut open_route,&p,overlay_source,false)?;
    let stairs=trace(&world(tile(manifest,terrain)?,&open_route,overlay_source)?,&open_route)?;
    let ground=open_route.waypoints.iter().position(|q|q.1=="ground-landing").ok_or("missing real base landing")?;
    open_route.waypoints.truncate(ground+1);
    let a=p["apartments"].as_array().filter(|a|a.len()==14).ok_or("expected exact apartment set")?;
    let a=a.iter().find(|a|a["apartment_id"].as_str()==Some("00A")&&a["floor"].as_i64()==Some(0)).ok_or("missing exact apartment 00A")?;
    let entry=points(&a["entry_waypoints"],"00A-entry")?;
    let kitchen=points(&a["room_waypoints"]["00A-kitchen"],"00A-kitchen")?;
    let washroom=points(&a["room_waypoints"]["00A-washroom"],"00A-washroom")?;
    open_route.waypoints.extend(entry);
    open_route.waypoints.extend(kitchen.iter().cloned());
    open_route.waypoints.extend(kitchen.into_iter().rev().skip(1));
    open_route.waypoints.extend(washroom);
    let opened=trace(&world(tile(manifest,terrain)?,&open_route,overlay_source)?,&open_route)?;
    let mut closed_route=civ(raw)?;
    let closed_idx=layer(&mut closed_route,&p,overlay_source,true)?.start;
    closed_route.waypoints=open_route.waypoints.clone();
    let closed=trace(&world(tile(manifest,terrain)?,&closed_route,overlay_source)?,&closed_route)?;
    let f=closed["feet_m"].as_array().and_then(|v|Some(V(v.first()?.as_f64()?,v.get(1)?.as_f64()?,v.get(2)?.as_f64()?)));
    let dist=f.map(|v|leaf_clearance(&closed_route.prisms[closed_idx],v));
    let prefix=closed["reached"].as_array().zip(opened["reached"].as_array()).is_some_and(|(c,o)|o.starts_with(c));
    let contact=closed["status"]=="FAIL" && closed["stationary_ticks"]==30
        && closed["role"]=="00A-entry-landing" && closed["grounded"]==true && prefix
        && dist.is_some_and(|v|(0.275..=0.34).contains(&v));
    let pass=opened["status"]=="PASS"&&stairs["status"]=="PASS"&&contact;
    Ok(json!({"status":if pass{"PASS"}else{"FAIL"},"scope":"single exact source tile/tower independent fixed state; no browser or dynamic doors",
        "overlay_raw_sha256":OVERLAY,"entry_door_id":DOOR,"prisms":open_route.prisms.len(),
        "stair_control":stairs,"all_open":opened,"closed_entry":closed,
        "paired_prefix":prefix,"closed_leaf_clearance_m":dist,"closed_leaf_contact":contact}))
}

pub fn packet(bytes:&[u8])->Result<Value>{
    if bytes.len()>MAX_PACKET || bytes.get(..4)!=Some(b"AIP1"){return Err("wrong isolated proof request");}
    let mut rest=&bytes[4..];
    let mut field=||->Result<&[u8]>{
        let n=u32::from_le_bytes(rest.get(..4).ok_or("truncated AIP1")?.try_into().map_err(|_|"truncated AIP1")?) as usize;
        let tail=&rest[4..];
        let value=tail.get(..n).ok_or("truncated AIP1 record")?;
        rest=&tail[n..];
        Ok(value)
    };
    let a=field()?;
    let b=field()?;
    let c=field()?;
    let d=field()?;
    if !rest.is_empty(){return Err("trailing AIP1");}
    proof(a,b,c,d)
}

#[cfg(target_arch="wasm32")]
mod wasm;
