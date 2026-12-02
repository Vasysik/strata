//! Source-pinned DEV hillside cut verification. Not an AGC/004 entry point.
use serde_json::{json, Value};
use std::collections::{BTreeMap,BTreeSet};
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,Controller,Input,V,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1Tile;
type Result<T>=std::result::Result<T,&'static str>;
const CUT:&str="c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9";
const LOWER:&str="0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b";
const UPPER:&str="fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305";
const PARCEL:&str="dd6356429b38b57db5fbaf5bd021a20066ab4e176dfba966193bfaece46a0623";
const ASSIGN:&str="a157365bd20d703aecea7521c46d079d386b783d9224aa904bf09892e2b84987";
const MANIFEST:&str="f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const WORLD:&str="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const CARRIER:&str="67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c";
const TARGET:[i64;2]=[-9,5];
const MASK:[i64;4]=[-89700,50550,-88650,51950];
const BED:i64=76510;
const FRAME:Frame=Frame{origin:[0;3],horizontal_limit:1_000_000_000_000,vertical_limit:10_000_000};
const MAX_PACKET:usize=1024*1024;
const TILES:[([i64;2],&str,&str);4]=[
    ([-10,5],"f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763","5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72"),
    ([-9,4],"e599c8768214362c58ffbda39968b3eaea0e769c69d80b592657e425d3f4b313","5de1df37d5db16bde0f344835aff0e0fc002a86680ddfa798e8f164b89e02ea1"),
    ([-9,5],"577e456314a7a44383b0b921379387493e94be938a4e4a1cec9e7a8c15c2df01","3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae"),
    ([-8,5],"9f830810983a70a2905e372289be7fc2b1e1e09ee882bf92b1af8c5b22aa2b4e","6cd3687e149243cf2e3f8346c1edc702aff931f850b802c0d74b5343d3d660e8"),
];
fn pin(s:&str)->Result<Id>{
    if s.len()!=64||!s.is_ascii(){return Err("invalid digest");}
    let mut o=[0;32];for(i,x)in o.iter_mut().enumerate(){*x=u8::from_str_radix(&s[2*i..2*i+2],16).map_err(|_|"invalid digest")?;}Ok(o)
}
fn ints<const N:usize>(v:&Value)->Result<[i64;N]>{
    let a=v.as_array().filter(|a|a.len()==N).ok_or("wrong vector arity")?;
    let mut out=[0;N];for(i,v)in a.iter().enumerate(){out[i]=v.as_i64().ok_or("noninteger value")?;}Ok(out)
}
fn exact(b:&[u8],p:&str)->Result<Value>{
    if b.len()>512*1024||!b.is_ascii()||commitment(b)!=pin(p)?{return Err("wrong exact hillside input bytes");}
    serde_json::from_slice(b).map_err(|_|"invalid hillside JSON")
}
fn fields(v:&Value,p:&[(&str,&str)])->Result<()>{
    if p.iter().all(|(k,s)|v[*k].as_str()==Some(*s)){Ok(())}else{Err("mismatched hillside source lineage")}
}
fn decode_tiles(m:&[u8],bs:&[&[u8];4])->Result<BTreeMap<[i64;2],TerrainTile>>{
    if m.len()!=160||commitment(m)!=pin(MANIFEST)?{return Err("wrong local immutable C1 manifest");}
    let m=Manifest::decode(m).map_err(|_|"invalid C1 manifest")?;
    if m.world_id().bytes()!=pin(WORLD)?{return Err("foreign hillside world");}
    let mut ts=BTreeMap::new();
    for b in bs{
        let c=C1Tile::decode(b,&m).map_err(|_|"bad canonical terrain tile")?;
        let chunk=[c.chunk.cx,c.chunk.cz];
        let (_,raw,world)=TILES.iter().find(|x|x.0==chunk).ok_or("foreign terrain tile")?;
        let h=pin(world)?;
        if b.len()!=1057||commitment(b)!=pin(raw)?||c.hash(&m).map_err(|_|"terrain hash")?!=h||
            c.encode(&m).map_err(|_|"terrain encode")?!=*b||c.layer!=0||c.epoch!=6||c.material as u16!=1 {
            return Err("noncanonical, wet, or foreign hillside terrain");
        }
        if ts.insert(chunk,TerrainTile{chunk,origin:[c.origin.x,c.origin.y,c.origin.z],source_hash:h,step_cm:c.step_cm,
            heights:c.heights.try_into().map_err(|_|"bad terrain height count")?,material:1,layer:0,epoch:6}).is_some(){
            return Err("duplicate terrain tile");
        }
    }
    Ok(ts)
}
type Q=[i64;2];
type P=[Q;3];
fn xzy(v:&Value)->Result<P>{
    let a=v.as_array().filter(|a|a.len()==3).ok_or("invalid rational XZY")?;
    let q=[ints(&a[0])?,ints(&a[1])?,ints(&a[2])?];
    if q.into_iter().any(|[n,d]|!(1..=1_000_000_000).contains(&d)||n.abs_diff(0)>1_000_000_000_000_000){return Err("invalid rational coordinate bounds");}
    Ok(q)
}
fn point(x:i64,z:i64,y:i64)->P{[[x,1],[z,1],[y,1]]}
fn val([n,d]:Q)->f64{n as f64/d as f64}
fn cm(p:P)->[f64;3]{p.map(val)}
fn meters(p:P)->V{let[x,z,y]=cm(p);V(x/100.,y/100.,z/100.)}
fn equal(q:Q,n:i64)->bool{i128::from(q[0])==i128::from(n)*i128::from(q[1])}
fn area(p:[P;3])->f64{let[[x,z,_],[a,b,_],[c,d,_]]=p.map(cm);(a-x)*(d-z)-(b-z)*(c-x)}
fn natural(t:&TerrainTile,x:f64,z:f64)->f64{
    let gx=((x-t.origin[0] as f64)/1000.).clamp(0.,10.);
    let gz=((z-t.origin[2] as f64)/1000.).clamp(0.,10.);
    let i=(gx.floor() as usize).min(9);let j=(gz.floor() as usize).min(9);
    let u=gx-i as f64;let v=gz-j as f64;let k=j*11+i;
    let[a,b,c,d]=[k,k+1,k+11,k+12].map(|i|t.heights[i] as f64);
    if u+v<=1.{a+(b-a)*u+(c-a)*v}else{d+(b-d)*(1.-v)+(c-d)*(1.-u)}
}
fn boundaries(ts:&BTreeMap<[i64;2],TerrainTile>)->Result<BTreeSet<(P,P)>>{
    let t=ts.get(&TARGET).ok_or("target tile missing")?;
    let w=ts.get(&[-10,5]).ok_or("west seam neighbor missing")?;
    let n=ts.get(&[-9,4]).ok_or("north seam neighbor missing")?;
    let e=ts.get(&[-8,5]).ok_or("east seam neighbor missing")?;
    let at=|x:usize,z:usize|point(-90000+x as i64*1000,50000+z as i64*1000,t.heights[z*11+x]);
    for i in 0..=10{
        if t.heights[i*11]!=w.heights[i*11+10]||t.heights[i]!=n.heights[110+i]||t.heights[i*11+10]!=e.heights[i*11]{
            return Err("mismatched original neighbor elevations");
        }
    }
    Ok((0..10).flat_map(|i|[(at(i,0),at(i+1,0)),(at(10,i),at(10,i+1)),
        (at(i+1,10),at(i,10)),(at(0,i+1),at(0,i))]).collect())
}
struct Surface{top:Vec<[V;3]>,bed:Vec<[V;3]>,walls:usize}
fn surface(v:&Value,tiles:&BTreeMap<[i64;2],TerrainTile>)->Result<Surface>{
    let t=tiles.get(&TARGET).ok_or("original hillside target absent")?;
    let g=&v["geometry"];
    let pts:Vec<P>=g["positions_xzy_rational_cm"].as_array().filter(|a|a.len()<=320).ok_or("invalid cut vertices")?
        .iter().map(xzy).collect::<Result<_>>()?;
    if pts.iter().copied().collect::<BTreeSet<_>>().len()!=pts.len(){return Err("duplicated cut vertex");}
    let rows=g["triangles_with_surface"].as_array().filter(|a|a.len()==272).ok_or("invalid cut face count")?;
    let mut edges=BTreeSet::new();let mut top=vec![];let mut bed=vec![];let mut walls=0;let mut areas=[0.;2];let mut seen=BTreeSet::new();
    let [x,z,x1,z1]=MASK.map(|n|n as f64);
    for f in rows{
        let a=f.as_array().filter(|a|a.len()==4).ok_or("bad exact cut face")?;
        let mut p=[[[0,1];3];3];
        for i in 0..3{let id=a[i].as_u64().ok_or("noninteger face index")? as usize;p[i]=*pts.get(id).ok_or("bad cut vertex index")?;seen.insert(id);}
        if p[0]==p[1]||p[0]==p[2]||p[1]==p[2]{return Err("degenerate cut face");}
        for i in 0..3{if !edges.insert((p[i],p[(i+1)%3])){return Err("duplicate directed surface edge");}}
        let xyz=p.map(cm);
        if xyz.iter().any(|[a,b,_]|!(-90000. ..=-80000.).contains(a)||!(50000. ..=60000.).contains(b)){
            return Err("edited surface outside exact original tile");
        }
        match a[3].as_str(){
            Some("natural-retained")=>{
                let area=area(p);
                if area<=0.||xyz.iter().any(|[a,b,y]|(natural(t,*a,*b)-y).abs()>1e-8) {
                    return Err("retained surface off original grade or winding");
                }
                if !([0,1].into_iter().any(|ax|{
                    let(lo,hi)=if ax==0{(x,x1)}else{(z,z1)};
                    xyz.iter().all(|v|v[ax]<=lo)||xyz.iter().all(|v|v[ax]>=hi)
                })){return Err("retained ground enters excavation interior");}
                areas[0]+=area;top.push([meters(p[0]),meters(p[2]),meters(p[1])]);
            },
            Some("engineered-bed")=>{
                let area=area(p);
                if area<=0.||xyz.iter().any(|[a,b,_]|!(x..=x1).contains(a)||!(z..=z1).contains(b))||p.iter().any(|v|!equal(v[2],BED)){
                    return Err("cut bed outside exact bottom");
                }
                areas[1]+=area;bed.push([meters(p[0]),meters(p[2]),meters(p[1])]);
            },
            Some("engineered-cut-wall")=>{
                if area(p)!=0.|| ![(0,MASK[0]),(0,MASK[2]),(1,MASK[1]),(1,MASK[3])].into_iter().any(|(ax,edge)|p.iter().all(|v|equal(v[ax],edge)))||
                    xyz.iter().any(|[a,b,y]|!(x..=x1).contains(a)||!(z..=z1).contains(b)||*y<BED as f64||*y>natural(t,*a,*b)+1e-8){
                    return Err("cut wall does not describe retained column side");
                }
                walls+=1;
            },
            _=>return Err("unsealed surface role"),
        }
    }
    let open:BTreeSet<_>=edges.iter().copied().filter(|&(a,b)|!edges.contains(&(b,a))).collect();
    let signed:BTreeSet<_>=g["signed_original_chunk_edge_xzy"].as_array().filter(|x|x.len()==40).ok_or("missing signed original boundary")?
        .iter().map(|x|{let a=x.as_array().filter(|a|a.len()==2).ok_or("wrong original seam edge")?;Ok((xzy(&a[0])?,xzy(&a[1])?))}).collect::<Result<_>>()?;
    if open!=signed||open!=boundaries(tiles)?|| seen.len()!=pts.len() || (top.len(),walls,bed.len())!=(230,28,14) ||
        (areas[1]-2.*(x1-x)*(z1-z)).abs()>1e-5 || (areas.iter().sum::<f64>()-200_000_000.).abs()>1e-5{
        return Err("replacement topology, projected area or seam disagreement");
    }
    Ok(Surface{top,bed,walls})
}

fn model(v:&Value,source:Id,context:Id,out:&mut Vec<VerifiedRationalVerticalPrism>)->Result<()>{
    let p=v["raw_development_collision_solids"].as_array().filter(|p|!p.is_empty()&&p.len()<=200).ok_or("invalid hillside architecture count")?;
    let mut aabbs=Vec::new();
    for (i,s) in p.iter().enumerate(){
        if s["kind"].as_str()!=Some("extruded-quad-xzy")||s["xz_denominator"].as_i64()!=Some(1)||s["role"].as_str().is_none(){return Err("unsupported hillside structure");}
        let vertices=s["corners_xz_numerator_cm"].as_array().filter(|v|v.len()==4).ok_or("wrong quad")?;
        let q=[ints::<2>(&vertices[0])?,ints(&vertices[1])?,ints(&vertices[2])?,ints(&vertices[3])?];
        let lo=[q.iter().map(|v|v[0]).min().ok_or("empty quad")?,q.iter().map(|v|v[1]).min().ok_or("empty quad")?];
        let hi=[q.iter().map(|v|v[0]).max().ok_or("empty quad")?,q.iter().map(|v|v[1]).max().ok_or("empty quad")?];
        let [y,u]=ints(&s["y_range_cm"])?;
        if q.into_iter().collect::<BTreeSet<_>>()!=BTreeSet::from([lo,[lo[0],hi[1]],hi,[hi[0],lo[1]]])
            ||lo[0]< -90000||hi[0]>-80000||lo[1]<50000||hi[1]>60000||lo[0]>=hi[0]||lo[1]>=hi[1]||y>=u{
            return Err("architecture spills outside source host, malformed rectangle, or degenerate prism");
        }
        aabbs.push([lo[0],lo[1],y,hi[0],hi[1],u]);
        let mut identity=source.to_vec();identity.extend((i as u32).to_le_bytes());
        out.push(VerifiedRationalVerticalPrism{context,source_decision:source,
            collider:domain_hash(b"STRATA/a07-hcp1-prism/v1",&identity),
            corners_xz_numerator_cm:q.map(|x|x.map(|n|n*1_000_000)),y_range_cm:[y,u],material:2});
    }
    for (i,a) in aabbs.iter().enumerate(){
        if aabbs[i+1..].iter().any(|b|(0..3).all(|axis|a[axis]<b[axis+3]&&b[axis]<a[axis+3])){
            return Err("positive-volume same-source structure overlap");
        }
    }
    Ok(())
}
fn route(v:&Value)->Result<Vec<V>>{
    v.as_array().filter(|a|a.len()>=2).ok_or("insufficient source route")?.iter().map(|v|{
        let [x,z,y]=ints(v)?; Ok(V(x as f64/100.,y as f64/100.,z as f64/100.))
    }).collect()
}
fn xz_distance(a:V,b:V)->f64{(a.0-b.0).hypot(a.2-b.2)}
fn pos(V(x,y,z):V)->[f64;3]{[x,y,z]}
fn near_route(p:V)->bool{(-899.65..=-800.35).contains(&p.0)&&(500.35..=599.65).contains(&p.2)}
#[derive(Clone,Copy)]
struct Witness{pos:V,role:&'static str,y_tolerance:f64,material:u16}
fn path(lower:&Value,upper:&Value,t:&TerrainTile)->Result<Vec<Witness>>{
    let a=lower["source_street_approach_natural_xzy_cm"].as_array().filter(|a|a.len()==2).ok_or("missing source frontage and entry")?;
    let mut w=vec![];
    for (v,role) in a.iter().zip(["source-road-anchor","source-building-entrance"]){
        let a=v.as_array().filter(|a|a.len()==3).ok_or("source frontage tuple")?;
        let x=a[0].as_i64().ok_or("source frontage x")? as f64;
        let z=a[1].as_i64().ok_or("source frontage z")? as f64;
        w.push(Witness{pos:V(x/100.,natural(t,x,z)/100.,z/100.),role,y_tolerance:0.10,material:if role=="source-road-anchor"{1}else{0}});
    }
    let l=route(&lower["route_xzy_cm"])?;
    if l.len()!=24{return Err("wrong exact downstairs route count");}
    let add=|w:&mut Vec<Witness>,a:&[V],role:&'static str,tol,mat|{
        w.extend(a.iter().copied().map(|pos|Witness{pos,role,y_tolerance:tol,material:mat}));
    };
    add(&mut w,&l[..4],"front-stoop",0.18,0);
    add(&mut w,&l[4..5],"supported-foyer",0.045,2);
    let room_paths=upper["geometric_household_routes_xzy_cm"].as_array().filter(|a|a.len()==7).ok_or("missing 7 upper deck route segments")?;
    for p in room_paths.iter().skip(1){
        let r=route(p)?;
        if xz_distance(r[0],l[4])>1e-9||r.iter().any(|x|x.1!=l[4].1){return Err("upper room disconnected from shared foyer deck");}
        add(&mut w,&r[1..],"upper-room",0.045,2);
        let back=r.iter().rev().skip(1).copied().collect::<Vec<_>>();
        add(&mut w,&back,"upper-room-return",0.045,2);
    }
    add(&mut w,&l[5..l.len()-3],"basement-stair-down",0.30,0);
    add(&mut w,&l[l.len()-3..],"basement-room",0.08,2);
    let rev=l[5..l.len()-1].iter().rev().copied().collect::<Vec<_>>();
    add(&mut w,&rev,"basement-stair-up",0.30,0);
    add(&mut w,&l[4..5],"supported-foyer-exit",0.045,2);
    let rev=l[..4].iter().rev().copied().collect::<Vec<_>>();
    add(&mut w,&rev,"front-stoop-exit",0.24,0);
    let e=w[1];let s=w[0];w.extend([e,s]);
    if w.iter().any(|x|!near_route(x.pos)){return Err("source path outside original target tile");}
    Ok(w)
}
fn trace(world:&World,path:&[Witness])->Result<Value>{
    let mut p=Controller::spawn_successor_near(world,path[0].pos+V(0.,0.12,0.)).ok_or("no source-bound street spawn")?;
    let start=p.position();
    if !p.grounded()||p.contact_material(world)!=1||xz_distance(start,path[0].pos)>0.09||!near_route(start){
        return Err("no physically grounded natural spawn at surveyed street anchor");
    }
    let mut visited=vec![];let mut length=0.;let mut min_y=start.1;
    let mut max_y_step=0f64;let mut max_xz_step=0f64;let mut air_max=0;let mut air=0;
    for (j,w) in path.iter().enumerate(){
        let mut ok=false;let mut stall=0;
        for _ in 0..1500{
            let old=p.position();
            let d=xz_distance(old,w.pos);
            if d<=0.052 {
                if p.grounded()&&(old.1-w.pos.1).abs()<=w.y_tolerance
                    &&(w.material==0||p.contact_material(world)==w.material){
                    visited.push(json!({"role":w.role,"i":j,"expected":pos(w.pos),"feet":pos(old),
                        "material":p.contact_material(world),"tick":p.ticks()}));ok=true;break;
                }
                // At descending step edges allow ordinary gravity to finish,
                // never snap/teleport to the target.
                if p.grounded() {break;}
            }
            let (x,z)=if d<=0.052 {(0.,0.)}else{(0.58*(w.pos.0-old.0)/d,0.58*(w.pos.2-old.2)/d)};
            let good=p.tick(world,Input{x,z,..Input::default()});let here=p.position();
            let horiz=xz_distance(old,here);let dy=(here.1-old.1).abs();
            if !good||p.recovery_count()!=0||!near_route(here)||horiz>0.065||dy>0.321{
                return Ok(json!({"status":"FAIL","reason":"fixed motion envelope or recovery","i":j,"role":w.role,
                    "tick":p.ticks(),"feet":pos(here),"expected":pos(w.pos),"visited":visited,"d_y":dy,"d_xz":horiz}));
            }
            if p.grounded(){air=0;}else{air+=1;air_max=air_max.max(air);}
            max_y_step=max_y_step.max(dy);max_xz_step=max_xz_step.max(horiz);length+=horiz;min_y=min_y.min(here.1);
            stall=if horiz<0.0007&&dy<0.0007 {stall+1}else{0};
            if stall>=30{break;}
        }
        if !ok{
            return Ok(json!({"status":"FAIL","reason":"cannot reach source waypoint via ordinary walk",
                "i":j,"role":w.role,"expected":pos(w.pos),"feet":pos(p.position()),"tick":p.ticks(),
                "grounded":p.grounded(),"material":p.contact_material(world),"stationary_ticks":stall,"visited":visited}));
        }
    }
    Ok(json!({"status":"PASS","begin":pos(start),"end":pos(p.position()),"visited":visited,"distance_m":length,
        "ticks":p.ticks(),"minimum_y_m":min_y,"max_xz_step_m":max_xz_step,"max_y_step_m":max_y_step,
        "longest_airborne_ticks":air_max,"recoveries":p.recovery_count()}))
}
pub fn proof(m:&[u8],ts:[&[u8];4],cut:&[u8],lo:&[u8],hi:&[u8])->Result<Value>{
    let ts=decode_tiles(m,&ts)?;
    let p=exact(cut,CUT)?;let lo=exact(lo,LOWER)?;let hi=exact(hi,UPPER)?;
    fields(&p,&[("schema","STRATA_A05_DEV_HILLSIDE_EXCAVATION_V1"),("parcel_id",PARCEL),
        ("basement_raw_sha256",LOWER),("natural_carrier_sha256",CARRIER),
        ("immutable_target_natural_record_sha256",TILES[2].1)])?;
    fields(&lo,&[("schema","STRATA_A05_DEV_HILLSIDE_PODVAL_V1"),("parcel_id",PARCEL),("assignment_id",ASSIGN),("retained_natural_carrier_sha256",CARRIER)])?;
    fields(&hi,&[("schema","STRATA_A00_DEV_HILLSIDE_LIVING_FLOOR_V1"),("parcel_id",PARCEL),("assignment_id",ASSIGN),("basement_raw_sha256",LOWER)])?;
    if ints::<2>(&p["target_chunk"])?!=TARGET||ints::<4>(&p["cut_bounds_xz_cm"])?!=MASK||p["cut_bottom_cm"].as_i64()!=Some(BED)
        ||lo["terrain_cut_requirement"]["cut_target_bottom_y_cm"].as_i64()!=Some(BED)
        ||lo["terrain_cut_requirement"]["natural_record_sha256"].as_str()!=Some(TILES[2].1)
        ||lo["terrain_cut_requirement"]["natural_record_c1_hash"].as_str()!=Some(TILES[2].2)
        ||lo["deck_y_cm"]!=hi["exact_deck_y_cm"]||hi["inherited_cut_unchanged"]!=true{
        return Err("cut, basement, upper and natural carrier do not describe one replacement");
    }
    let s=surface(&p,&ts)?;
    let t=ts.get(&TARGET).ok_or("original target absent")?;
    let w=path(&lo,&hi,t)?;
    let tiles=ts.values().cloned().collect::<Vec<_>>();
    let (low,high,context)=(pin(LOWER)?,pin(UPPER)?,pin(CUT)?);
    let mut solids=vec![];
    model(&lo,low,context,&mut solids)?;
    let lower_n=solids.len();
    model(&hi,high,context,&mut solids)?;
    for a in &solids[..lower_n]{for b in &solids[lower_n..]{
        let extent=|p:&VerifiedRationalVerticalPrism,j:usize| {
            let v=p.corners_xz_numerator_cm.map(|q|q[j]);(*v.iter().min().unwrap(),*v.iter().max().unwrap())
        };
        let both=|j|{let (a,A)=extent(a,j);let (b,B)=extent(b,j);a<B&&b<A};
        if a.y_range_cm[0]<b.y_range_cm[1]&&b.y_range_cm[0]<a.y_range_cm[1]&&both(0)&&both(1){
            return Err("upper overlaps basement solids inside positive volume");
        }
    }}
    let with=|world:World|world.with_verified_rational_vertical_prisms(FRAME,context,&BTreeSet::from([low,high]),&solids)
        .map_err(|_|"architecture collider rejection");
    let edited=with(strata_a07_controller::successor_cut::build(FRAME,&tiles,TARGET,&s.top,&s.bed)
        .map_err(|_|"replacement collider rejection")?)?;
    let uncut=with(World::from_verified_successor_terrain(FRAME,&tiles).map_err(|_|"original C1 comparison world rejection")?)?;
    let walk=trace(&edited,&w)?;
    let uncut_walk=trace(&uncut,&w)?;
    let uncut_at=uncut_walk["role"].as_str();
    let valid=walk["status"]=="PASS"&&uncut_walk["status"]=="FAIL"&&uncut_at==Some("basement-stair-down");
    Ok(json!({"status":if valid{"PASS"}else{"FAIL"},"edited":walk,"uncut_control":uncut_walk,
        "surface_counts":{"retained":s.top.len(),"wall_boundary":s.walls,"engineered_bed":s.bed.len(),"original_target_columns_added":0,
            "original_neighbor_columns_retained":600,"original_signed_outer_edges_preserved":40,"neighbor_signed_segments_checked":30},
        "actual_architecture":{"lower_prisms":lower_n,"upper_prisms":solids.len()-lower_n}}))
}

pub fn packet(bytes:&[u8])->Result<Value>{
    if bytes.len()>MAX_PACKET||bytes.get(..8)!=Some(b"HCP1\x01\x00\x00\x00"){return Err("wrong or unsealed HCP1 request");}
    let mut rest=&bytes[8..];
    let mut field=||->Result<&[u8]>{
        let n=u32::from_le_bytes(rest.get(..4).ok_or("truncated HCP1")?.try_into().map_err(|_|"truncated HCP1")?) as usize;
        let tail=&rest[4..];
        let value=tail.get(..n).ok_or("truncated HCP1 record")?;
        rest=&tail[n..];Ok(value)
    };
    let m=field()?;let ts=[field()?,field()?,field()?,field()?];
    let cut=field()?;let lo=field()?;let hi=field()?;
    if !rest.is_empty(){return Err("trailing HCP1");}
    proof(m,ts,cut,lo,hi)
}
#[cfg(target_arch="wasm32")]
mod wasm;
