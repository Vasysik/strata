//! Exact single-house 08da historical front/upper route proof; not an AGD stream.
use serde_json::Value;
use std::collections::BTreeSet;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},successor_prism::VerifiedRationalVerticalPrism,V,World};
use strata_core::{commitment,domain_hash,Manifest};
use strata_world::records::TerrainTile as C1Terrain;
use crate::raw::{decode,parse_hex,SourcePin,Result};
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
    overlay:Value }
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
 Ok(Model{context:p.context,base_decision:p.decision,overlay_id,retained,overlay:root})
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



const DOOR_SHA:&str="8a8d0813db32dcbdb62e333b61615868a907ddaa4b0b67a648380051a52626ce";
const SCALE:f64=100_000_000.;
const REACH:f64=1.45;
const FLOOR_TOL:f64=0.18;
pub(crate) struct Scene{
    pub(crate) worlds:[World;2],pub(crate) guard:World,
    pub(crate) anchor:V,pub(crate) centers:[V;2], obstacles:Vec<VerifiedRationalVerticalPrism>,
}
impl Scene{
    pub(crate) fn world(&self,variant:u32)->&World{&self.worlds[(variant-1) as usize]}
    pub(crate) fn visible(&self,eye:V,variant:u32)->bool{
        !self.obstacles.iter().any(|p|ray_hits(eye,self.centers[(variant-1) as usize],p))
    }
    pub(crate) fn in_reach(&self,V(x,y,z):V)->bool{
        (y-self.anchor.1).abs()<=FLOOR_TOL&&(x-self.anchor.0).hypot(z-self.anchor.2)<=REACH
    }
}
fn ray_hits(start:V,target:V,p:&VerifiedRationalVerticalPrism)->bool{
    let mut enter=0.0f64;let mut last=1.0f64;
    let mut clip=|a:f64,b:f64|{
        // Segment must remain on the positive side of each inward plane.
        if a<0.&&b<0.{return false;}
        if a<0.{enter=enter.max(a/(a-b));}
        else if b<0.{last=last.min(a/(a-b));}
        enter<=last+1e-10
    };
    let V(x,y,z)=start;let V(x1,y1,z1)=target;
    let [low,high]=p.y_range_cm.map(|v|v as f64/100.);
    if !clip(y-low,y1-low)||!clip(high-y,high-y1){return false;}
    let pts=p.corners_xz_numerator_cm.map(|[x,z]|[x as f64/SCALE,z as f64/SCALE]);
    for i in 0..4{
        let [u,v]=pts[i];let[a,b]=pts[(i+1)%4];let[q,r]=pts[(i+2)%4];
        let side=|x:f64,z:f64|(a-u)*(z-v)-(b-v)*(x-u);
        let winding=side(q,r).signum();
        if winding==0.||!clip(winding*side(x,z),winding*side(x1,z1)){return false;}
    }
    enter<1.-1e-9&&last>=0.
}
fn leaf_center(p:&VerifiedRationalVerticalPrism)->V{
    let sum=p.corners_xz_numerator_cm.iter().fold([0i64;2],|[a,b],[x,z]|[a+x,b+z]);
    V(sum[0] as f64/(4.*SCALE),p.y_range_cm.iter().sum::<i64>() as f64/200.,sum[1] as f64/(4.*SCALE))
}
fn guard(open:&VerifiedRationalVerticalPrism,closed:&VerifiedRationalVerticalPrism)->Result<VerifiedRationalVerticalPrism>{
    let hx=-99_062_840_000i64;let hz=51_198_000_000i64;
    let orig=BTreeSet::from([[hx-2_000_000,hz],[hx+2_000_000,hz],[hx-2_000_000,hz+102_000_000],[hx+2_000_000,hz+102_000_000]]);
    let actual:BTreeSet<_>=closed.corners_xz_numerator_cm.into_iter().collect();
    let rotated=actual.iter().map(|[x,z]|[hx-(z-hz),hz+(x-hx)]).collect::<BTreeSet<_>>();
    if actual!=orig||rotated!=open.corners_xz_numerator_cm.into_iter().collect()
        ||open.y_range_cm!=closed.y_range_cm||closed.y_range_cm!=[76785,76989]{
        return Err("historic front leaf is not one rigid authored quarter-hinge pair");
    }
    // Closed local x ∈ [-2,+2]cm, z ∈ [0,102]cm. Rotating by the authenticated
    // quarter turn keeps max x ≤ 2cm, min z ≥ -2cm, and |x|/|z| under r.
    // Bound r by 102.02cm in exact producer numerator space, not sampling angles.
    let r=102_020_000i64;
    if i128::from(r)*i128::from(r)<2_000_000i128.pow(2)+102_000_000i128.pow(2){
        return Err("historic rigid leaf sweep exceeds outward envelope");
    }
    let mut p=closed.clone();p.collider=domain_hash(b"STRATA/a07-hen3-rigid-swing-guard/v1",&closed.collider);
    p.corners_xz_numerator_cm=[[hx-r,hz-2_000_000],[hx+2_000_000,hz-2_000_000],
        [hx+2_000_000,hz+r],[hx-r,hz+r]];
    Ok(p)
}
pub(crate) fn source_world(manifest:&[u8],ts:[&[u8];2],base:&[u8],overlay:&[u8])->Result<Scene>{
    let tiles=carrier(manifest,ts)?;
    let model=verify(base,overlay)?;
    let mut obstacles=model.retained.clone();
    add(&model,&model.overlay,112,&mut obstacles)?;
    let ds=model.overlay["doors"].as_array().filter(|a|a.len()==16).ok_or("exact front doors roster drift")?;
    let mut seen=BTreeSet::new();let mut endpoints=None;
    for portal in ds{
        let id=ident(&portal["door_id"])?;
        if !seen.insert(id){return Err("duplicate historic fixed identity");}
        let states=&portal["state_payloads"];
        if id!=parse_hex(EXT)?{add(&model,&states["open"],1,&mut obstacles)?;continue;}
        if commitment(&bytes(portal)?)!=parse_hex(DOOR_SHA)?||commitment(&bytes(&states["open"])?)!=parse_hex(OPEN)?
            ||commitment(&bytes(&states["closed"])?)!=parse_hex(CLOSED)?||portal["open_direction_local"].as_i64()!=Some(-1){
            return Err("unmatched exact historical exterior hinge receipt");
        }
        let mut p=vec![];add(&model,&states["open"],1,&mut p)?;add(&model,&states["closed"],1,&mut p)?;
        let o=p.remove(0);let c=p.remove(0);
        let q=portal["interaction_anchor_xzy_numerator_cm"].as_array().filter(|q|q.len()==3).ok_or("missing exact interaction source")?;
        let anchor=V(signed(&q[0])? as f64/SCALE,signed(&q[2])? as f64/100.,signed(&q[1])? as f64/SCALE);
        endpoints=Some((o,c,anchor));
    }
    let (o,c,anchor)=endpoints.ok_or("outward front leaf not found")?;
    if obstacles.len()!=252{return Err("historic colliders count")};
    let swing=guard(&o,&c)?;
    for (i,p) in obstacles.iter().enumerate(){
        if obstacles[i+1..].iter().any(|q|shares_volume(p,q))||shares_volume(p,&o)||shares_volume(p,&c)||shares_volume(p,&swing){
            return Err("exact historic leaf or full continuous swing hits real structure");
        }
    }
    // All possible in-reach eye-to-leaf segments stay over two authenticated
    // C1 10m cells in the same host record. Terrain's planar interpolation
    // stays beneath its six exact corner maxima, lower than even crouched ray.
    let host=&tiles[1];
    let max=[11,12,13,22,23,24].map(|i|host.heights[i]).into_iter().max().ok_or("eye terrain bounds")? as f64/100.;
    if anchor.0-REACH< -1000.||anchor.0+REACH> -980.||anchor.2-REACH<510.||anchor.2+REACH>520.
        || max>=anchor.1-FLOOR_TOL+1.12 || max>=leaf_center(&o).1 || max>=leaf_center(&c).1 {
        return Err("historic terrain may obstruct an admissible interaction ray");
    }
    let make=|p:&[VerifiedRationalVerticalPrism]|World::from_verified_successor_terrain(FRAME,&tiles)
        .map_err(|_|"historic exact natural seams rejected")?
        .with_verified_rational_vertical_prisms(FRAME,model.context,&BTreeSet::from([model.overlay_id,model.base_decision]),p)
        .map_err(|_|"historic oriented source colliders rejected");
    let mut scene=obstacles.clone();scene.push(o.clone());
    let wo=make(&scene)?;
    *scene.last_mut().ok_or("missing final exclusive historic door")?=c.clone();
    let wc=make(&scene)?;
    Ok(Scene{worlds:[wo,wc],guard:make(&[swing])?,anchor,centers:[leaf_center(&o),leaf_center(&c)],obstacles})
}
