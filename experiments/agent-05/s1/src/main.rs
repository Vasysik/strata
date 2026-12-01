//! S1 assembly adapter; uses A01 identity/hash and A07 actual controller.
use std::{collections::{BTreeMap, BTreeSet}, fmt::Write as _, fs, path::Path};
use strata_a02::c1 as render;
use strata_a05_panel::{generate, validate, Bounds, BuildingPlan, Point, SiteFixture, Solid};
use strata_a07_controller::{c1::{self, Collider, Frame, Portal}, Controller, Input, V};
use strata_core::{domain_hash, hex, Hash, Manifest};
use strata_math::Vec3;
use strata_world::{ObjectKey, Stage};

type Cm = [i64; 3];
const ZERO: Hash = [0; 32];

#[derive(Clone, Copy, Debug)]
struct Parcel {
    id: Hash,
    history: Hash,
    road: Hash,
    lo: Cm,
    hi: Cm,
    entry: Cm,
    birth: u32,
    natural_y: i64,
    grade: i32,
}
fn vec3(p: Cm) -> Vec3 { Vec3 { x: p[0], y: p[1], z: p[2] } }
fn parse_hex<const N: usize>(s: &str) -> Result<[u8; N], String> {
    if s.len() != N * 2 || !s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err("invalid lowercase hex".into());
    }
    let mut out = [0; N];
    for (i, v) in out.iter_mut().enumerate() {
        *v = u8::from_str_radix(&s[i*2..i*2+2],16).map_err(|e| e.to_string())?;
    }
    Ok(out)
}
fn local(p: Point, turn: u8) -> Cm {
    let [x,z,y] = p.map(i64::from);
    match turn {
        0 => [x,y,z],
        1 => [z,y,-x],
        2 => [-x,y,-z],
        3 => [-z,y,x],
        _ => unreachable!(),
    }
}
fn box_c1(b: Bounds, turn: u8) -> (Cm,Cm) {
    let a=local(b.min,turn);
    let b=local(b.max,turn);
    (std::array::from_fn(|i|a[i].min(b[i])),std::array::from_fn(|i|a[i].max(b[i])))
}
fn add(a: Cm, b: Cm) -> Result<Cm,String> {
    let mut out=[0;3];
    for i in 0..3 {
        out[i]=a[i].checked_add(b[i]).ok_or("coordinate overflow")?;
    }
    Ok(out)
}
fn place(m: &Manifest, p: Parcel) -> Result<(BuildingPlan,Cm,u8,Cm),String> {
    for v in [p.lo,p.hi,p.entry] { vec3(v).validate(m).map_err(|e|format!("{e:?}"))?; }
    if [p.id,p.history,p.road].contains(&ZERO) || p.birth==0 || p.birth>m.genesis().final_epoch
        || (0..3).any(|i|p.lo[i]>=p.hi[i])
        || p.grade.unsigned_abs()>100
        || p.natural_y.checked_add(i64::from(p.grade))!=Some(p.entry[1])
        || p.lo[1]!=p.entry[1] {
        return Err("invalid parcel/grade/lineage".into());
    }
    let x=(p.lo[0]+p.hi[0]).div_euclid(2);
    let z=(p.lo[2]+p.hi[2]).div_euclid(2);
    let anchor=[x,p.natural_y,z];
    vec3(anchor).validate(m).map_err(|e|format!("{e:?}"))?;
    let width=1400_i64;
    let (origin,turn)=match (p.entry[0],p.entry[2]) {
        (a,b) if a==x && b==p.lo[2] => ([x-width/2,p.entry[1],b+400],0),
        (a,b) if a==p.lo[0] && b==z => ([a+400,p.entry[1],z+width/2],1),
        (a,b) if a==x && b==p.hi[2] => ([x+width/2,p.entry[1],b-400],2),
        (a,b) if a==p.hi[0] && b==z => ([a-400,p.entry[1],z-width/2],3),
        _ => return Err("S1 requires centered entrance on parcel boundary".into()),
    };
    let mut plan=generate(SiteFixture {parcel:101,sections:1,width:width as i32})?;
    // Support the approach above the real natural sample for positive grade.
    // Excavation/terrain grading remains A03/A04-owned, not simulated here.
    if p.grade>15 {
        plan.solids.push(Solid {
            id:"101/approach-foundation".into(),material:"concrete",
            bounds:Bounds {min:[-100,-400,-p.grade],max:[width as i32+100,0,-15]},
        });
    }
    validate(&plan)?;
    for s in &plan.solids {
        let (lo,hi)=box_c1(s.bounds,turn);
        let lo=add(origin,lo)?;
        let hi=add(origin,hi)?;
        vec3(lo).validate(m).map_err(|e|format!("{e:?}"))?;
        vec3(hi).validate(m).map_err(|e|format!("{e:?}"))?;
        if [0,2].into_iter().any(|i|lo[i]<p.lo[i]||hi[i]>p.hi[i]) {
            return Err("building outside historical footprint".into());
        }
    }
    Ok((plan,origin,turn,anchor))
}

struct Keys<'a> {
    manifest: &'a Manifest,
    anchor: Cm,
    birth: u32,
    seen: BTreeSet<Hash>,
}
impl Keys<'_> {
    fn make(&mut self, stage: Stage, parent: Hash, label: &str) -> Result<Hash,String> {
        // Candidate stable semantic slot registry: not traversal/mesh index.
        // Requires A00 approval; collisions rejected in this assembly.
        let slot=domain_hash(b"STRATA/a05-slot/C1",label.as_bytes());
        let id=ObjectKey {
            stage,parent,anchor:vec3(self.anchor),birth_epoch:self.birth,
            slot:u64::from_le_bytes(slot[..8].try_into().unwrap()),
        }.id(self.manifest).map_err(|e|format!("{e:?}"))?.bytes();
        if id==ZERO||!self.seen.insert(id) { return Err("duplicate semantic ID".into()); }
        Ok(id)
    }
}
fn role(s: &Solid) -> u16 {
    if s.id.contains("foundation") || s.id.contains("footing") { 6 }
    else if s.id.contains("rail-") || s.id.contains("parapet-") { 5 }
    else if s.id.contains("-step-") || s.id.contains("half-landing") { 3 }
    else if s.id.contains("/floor/9/roof-") { 4 }
    else if s.id.contains("/panel/") { 1 }
    else { 2 }
}
fn material(s: &Solid) -> Result<u16,String> {
    match s.material { "concrete"=>Ok(1), "metal"=>Ok(4), _=>Err("unknown material".into()) }
}
fn point_bytes(out: &mut Vec<u8>,p:Cm) {
    for v in p {out.extend(v.to_le_bytes());}
}
fn aabb_bytes(out:&mut Vec<u8>,a:Cm,b:Cm){point_bytes(out,a);point_bytes(out,b);}
fn count(out:&mut Vec<u8>,n:usize){out.extend((n as u32).to_le_bytes());}
fn union(lo:&mut Cm,hi:&mut Cm,a:Cm,b:Cm) {
    for i in 0..3 {lo[i]=lo[i].min(a[i]);hi[i]=hi[i].max(b[i]);}
}
struct Component {id:Hash,role:u16,material:u16,min:Cm,max:Cm}
struct Room {id:Hash,min:Cm,max:Cm}
struct Output {
    id: Hash,
    origin: Cm,
    source: Hash,
    bytes: Vec<u8>,
    components: Vec<Component>,
    colliders: Vec<Collider>,
    portals: Vec<Portal>,
    route: Vec<Cm>,
}
fn project(m:&Manifest,p:Parcel)->Result<Output,String>{
    let (plan,origin,turn,anchor)=place(m,p)?;
    let mut keys=Keys{manifest:m,anchor,birth:p.birth,seen:BTreeSet::new()};
    let id=keys.make(Stage::Building,p.id,"panel-nine/v1")?;
    let mut components=Vec::new();
    let mut colliders=Vec::new();
    let mut lo=[i64::MAX;3];
    let mut hi=[i64::MIN;3];
    for s in &plan.solids {
        let component=keys.make(Stage::Component,id,&s.id)?;
        let (min,max)=box_c1(s.bounds,turn);
        union(&mut lo,&mut hi,min,max);
        components.push(Component{id:component,role:role(s),material:material(s)?,min,max});
        colliders.push(Collider{id:keys.make(Stage::Collider,component,"aabb")?,component,source_hash:ZERO,origin,shape:0,min,max,vertices:vec![]});
    }
    components.sort_by_key(|c|c.id);
    colliders.sort_by_key(|c|c.id);
    let mut room_ids=BTreeMap::new();
    let mut rooms=Vec::new();
    for r in &plan.rooms {
        let id=keys.make(Stage::Room,id,&r.id)?;
        room_ids.insert(r.id.clone(),id);
        let (min,max)=box_c1(r.bounds,turn);
        rooms.push(Room{id,min,max});
        union(&mut lo,&mut hi,min,max);
    }
    rooms.sort_by_key(|r|r.id);
    let mut portals=Vec::new();
    for e in &plan.portals {
        let from=*room_ids.get(&e.from).unwrap_or(&ZERO);
        let to=*room_ids.get(&e.to).unwrap_or(&ZERO);
        if from==ZERO&&to==ZERO {continue;} // outside-to-approach only
        if from==to{return Err("portal self edge".into());}
        let (kind,min,max)=if let Some(name)=&e.opening {
            let opening=plan.openings.iter().find(|o|o.id==*name).ok_or("opening missing")?;
            let (a,b)=box_c1(opening.bounds,turn);
            (1,a,b)
        } else {
            // Ordered stair or open passage envelope, not an extra collider.
            let stair=plan.nodes[&e.from][2]!=plan.nodes[&e.to][2];
            let mut a=[i64::MAX;3];let mut b=[i64::MIN;3];
            for &q in &e.waypoints {
                let v=local(q,turn);
                union(&mut a,&mut b,[v[0]-30,v[1],v[2]-30],[v[0]+30,v[1]+175,v[2]+30]);
            }
            (if stair {2}else{4},a,b)
        };
        let name=format!("{}->{}",e.from,e.to);
        let mut waypoints=vec![local(plan.nodes[&e.from],turn)];
        waypoints.extend(e.waypoints.iter().map(|&q|local(q,turn)));
        waypoints.push(local(plan.nodes[&e.to],turn));
        portals.push(Portal{id:keys.make(Stage::Portal,id,&name)?,from,to,min,max,kind,blocked:false,waypoints});
    }
    portals.sort_by_key(|p|p.id);
    if components.len()>65536||rooms.len()>4096||portals.len()>8192||portals.iter().any(|p|p.waypoints.len()>128){
        return Err("C1 record count limit".into());
    }
    // A05-owned record projection; hash implementation is A01, not a second core.
    let mut bytes=Vec::new();
    bytes.extend(1u16.to_le_bytes());
    bytes.extend(m.world_id().bytes());
    bytes.extend(id);
    bytes.extend(p.id);
    bytes.extend(p.history);
    point_bytes(&mut bytes,origin);
    aabb_bytes(&mut bytes,lo,hi);
    bytes.extend(1u16.to_le_bytes()); // registered panel-nine only
    bytes.extend(9u16.to_le_bytes());
    count(&mut bytes,components.len());
    for c in &components {
        bytes.extend(c.id);bytes.extend(c.role.to_le_bytes());bytes.extend(c.material.to_le_bytes());
        aabb_bytes(&mut bytes,c.min,c.max);
    }
    count(&mut bytes,rooms.len());
    for r in &rooms{bytes.extend(r.id);aabb_bytes(&mut bytes,r.min,r.max);}
    count(&mut bytes,portals.len());
    for p in &portals{
        bytes.extend(p.id);bytes.extend(p.from);bytes.extend(p.to);
        aabb_bytes(&mut bytes,p.min,p.max);
        bytes.push(p.kind);bytes.push(u8::from(p.blocked));count(&mut bytes,p.waypoints.len());
        for &q in &p.waypoints{point_bytes(&mut bytes,q);}
    }
    if bytes.len()>64*1024*1024{return Err("C1 byte limit".into());}
    let mut record=4u16.to_le_bytes().to_vec();
    record.extend(&bytes);
    let source=domain_hash(b"STRATA/record/C1",&record);
    for c in &mut colliders{c.source_hash=source;}
    let route=plan.route("101/outside","101/section/0/floor/8/landing").ok_or("route missing")?;
    let route=plan.route_points(&route).ok_or("route points missing")?.into_iter().map(|q|local(q,turn)).collect();
    Ok(Output{id,origin,source,bytes,components,colliders,portals,route})
}
fn walk(m:&Manifest,o:&Output,dir:&Path)->Result<(),String>{
    let frame=Frame{origin:o.origin,horizontal_limit:m.genesis().l,vertical_limit:m.genesis().v};
    let world=c1::world(frame,o.origin,o.source,&o.colliders,&o.portals,None).map_err(|e|format!("{e:?}"))?;
    // Only the building solids: real engineered terrain/road approach not yet present.
    let start=frame.local(o.origin,o.route[0]).map_err(|e|format!("{e:?}"))?;
    let mut c=Controller::spawn(&world,start).ok_or("A07 spawn failed")?;
    let mut trace=String::from("tick,target,x_m,y_m,z_m\n");
    let mut reached=0;
    for (i,&q) in o.route.iter().enumerate(){
        let target=frame.local(o.origin,q).map_err(|e|format!("{e:?}"))?;
        let mut ok=false;
        for _ in 0..600 {
            let at=c.position();
            let dx=target.0-at.0;let dz=target.2-at.2;
            if dx.hypot(dz)<0.065&&(at.1-target.1).abs()<0.46 {
                ok=true;break;
            }
            let scale=dx.hypot(dz).max(0.06);
            if !c.tick(&world,Input{x:dx/scale,z:dz/scale,..Input::default()}){break;}
            let V(x,y,z)=c.position();
            writeln!(trace,"{},{i},{x:.5},{y:.5},{z:.5}",c.ticks()).unwrap();
        }
        if !ok{break;}
        reached+=1;
    }
    fs::write(dir.join("a07-trace.csv"),trace).map_err(|e|e.to_string())?;
    let at=c.position();
    if reached!=o.route.len()||(at.1-21.6).abs()>0.05 {
        return Err(format!("A07 physical route failed at {reached}/{}; feet={at:?}",o.route.len()));
    }
    Ok(())
}
fn batches(m:&Manifest,o:&Output,dir:&Path)->Result<(),String>{
    let limits=render::Limits{horizontal:m.genesis().l,vertical:m.genesis().v};
    let mut groups=BTreeMap::<[i64;2],Vec<render::Solid>>::new();
    for c in &o.components{
        let min=add(o.origin,c.min)?;
        let max=add(o.origin,c.max)?;
        for x in min[0].div_euclid(10_000)..=(max[0]-1).div_euclid(10_000){
            for z in min[2].div_euclid(10_000)..=(max[2]-1).div_euclid(10_000){
                let base=[x*10_000,o.origin[1],z*10_000];
                let lo=[min[0].max(base[0])-base[0],min[1]-base[1],min[2].max(base[2])-base[2]];
                let hi=[max[0].min(base[0]+10_000)-base[0],max[1]-base[1],max[2].min(base[2]+10_000)-base[2]];
                groups.entry([x,z]).or_default().push(render::Solid{
                    id:c.id,
                    material:render::MaterialId::try_from(c.material).map_err(|e|format!("{e:?}"))?,
                    min:lo.map(|v| i32::try_from(v).expect("bounded local building")),
                    max:hi.map(|v| i32::try_from(v).expect("bounded local building")),
                });
            }
        }
    }
    let mut catalog=String::from("chunk_x,chunk_z,origin_x,origin_y,origin_z,source_hash,vertices,indices,spans\n");
    for (chunk,solids) in groups {
        let origin=[chunk[0]*10_000,o.origin[1],chunk[1]*10_000];
        // Source components are sorted by ID; clipping preserves that order.
        let batch=render::solids_mesh(chunk,origin,o.source,&solids,limits).map_err(|e|format!("{e:?}"))?;
        let gpu=batch.to_gpu(o.source,limits,o.origin).map_err(|e|format!("{e:?}"))?;
        let mut bytes=Vec::with_capacity(gpu.len()*4);
        for f in gpu{bytes.extend(f.to_le_bytes());}
        fs::write(dir.join(format!("chunk-{}-{}.f32le",chunk[0],chunk[1])),bytes).map_err(|e|e.to_string())?;
        writeln!(catalog,"{},{},{},{},{},{},{},{},{}",chunk[0],chunk[1],origin[0],origin[1],origin[2],hex(&o.source),batch.vertices.len(),batch.indices.len(),batch.spans.len()).unwrap();
    }
    fs::write(dir.join("mesh-batches.csv"),catalog).map_err(|e|e.to_string())?;
    Ok(())
}
fn export(o:&Output,dir:&Path)->Result<(),String>{
    fs::create_dir_all(dir).map_err(|e|e.to_string())?;
    fs::write(dir.join("building.c1"),&o.bytes).map_err(|e|e.to_string())?;
    let mut csv=String::from("component,role,material,min_x,min_y,min_z,max_x,max_y,max_z\n");
    for c in &o.components{
        let [x,y,z]=c.min;let [a,b,d]=c.max;
        writeln!(csv,"{},{},{},{x},{y},{z},{a},{b},{d}",hex(&c.id),c.role,c.material).unwrap();
    }
    fs::write(dir.join("mesh-source.csv"),csv).map_err(|e|e.to_string())?;
    let mut csv=String::from("id,component,source_hash,origin_x,origin_y,origin_z,shape,min_x,min_y,min_z,max_x,max_y,max_z\n");
    for c in &o.colliders{
        let [x,y,z]=c.min;let [a,b,d]=c.max;let [ox,oy,oz]=c.origin;
        writeln!(csv,"{},{},{},{ox},{oy},{oz},{},{x},{y},{z},{a},{b},{d}",hex(&c.id),hex(&c.component),hex(&c.source_hash),c.shape).unwrap();
    }
    fs::write(dir.join("colliders-c1.csv"),csv).map_err(|e|e.to_string())?;
    fs::write(dir.join("metadata.txt"),format!("building={}\nsource_hash={}\norigin={:?}\nterrain=not_integrated\n",hex(&o.id),hex(&o.source),o.origin)).map_err(|e|e.to_string())?;
    Ok(())
}
fn main()->Result<(),String>{
    let args:Vec<_>=std::env::args().skip(1).collect();
    if args.len()!=17{return Err("usage: s1 MANIFEST_HEX WORLD PARCEL HISTORY ROAD LO_X LO_Y LO_Z HI_X HI_Y HI_Z ENTRY_X ENTRY_Y ENTRY_Z BIRTH NATURAL_Y GRADE (output directory from A05_OUT)".into());}
    let m=Manifest::decode(&parse_hex::<160>(&args[0])?).map_err(|e|format!("{e:?}"))?;
    if m.world_id().bytes()!=parse_hex::<32>(&args[1])?{return Err("A04 WorldId mismatch".into());}
    let n=|i:usize|args[i].parse::<i64>().map_err(|e|e.to_string());
    let p=Parcel{id:parse_hex(&args[2])?,history:parse_hex(&args[3])?,road:parse_hex(&args[4])?,
        lo:[n(5)?,n(6)?,n(7)?],hi:[n(8)?,n(9)?,n(10)?],entry:[n(11)?,n(12)?,n(13)?],
        birth:u32::try_from(n(14)?).map_err(|e|e.to_string())?,natural_y:n(15)?,grade:i32::try_from(n(16)?).map_err(|e|e.to_string())?};
    let output=project(&m,p)?;
    let dir=std::env::var("A05_OUT").unwrap_or_else(|_|"out-s1".into());
    export(&output,Path::new(&dir))?;
    batches(&m,&output,Path::new(&dir))?;
    walk(&m,&output,Path::new(&dir))
}
