//! Exact single-house 08da historical front/upper route proof; not an AGD stream.
use serde_json::Value;
use std::collections::BTreeMap;
use strata_a07_controller::{c1::{Frame,Id,TerrainTile},World};
use strata_core::{commitment,Manifest};
use strata_world::records::TerrainTile as C1Terrain;
use crate::{parse_hex,Result};

const RAW:&str="e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03";
const CONTENT:&str="d90444c4c2ad0eb25538596d8f3f87623e42b62a31aeeaf459cf5e24a40275bc";
const CARRIER:&str="67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c";
const ARCHIVE:&str="1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17";
const NATURE:&str="8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const WATER:&str="08c8f8573d3cee36028b6fa09117b5237dc079fc35665c690adde27f4cd772a4";
const MANIFEST:&str="f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const WORLD:&str="c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const DRY:[(i64,&str,&str);2]=[
(-10,"037fb3f0ad00ead5f912c9fc0f3b40e0121ee18f42475b2152f169675d62014b","ce32853fbe9c9f26ba1d5a242236dfbc849389e49db7651fb3e5ea3708eef6a8"),
(-9,"e599c8768214362c58ffbda39968b3eaea0e769c69d80b592657e425d3f4b313","5de1df37d5db16bde0f344835aff0e0fc002a86680ddfa798e8f164b89e02ea1"),
];
const CHUNK_DOMAIN:&[u8]=b"STRATA/A03/west-pond-access-dev1\0chunk\0";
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
fn carrier(manifest:&[u8],fields:[&[u8];2])->Result<Vec<TerrainTile>>{
 if manifest.len()!=160||commitment(manifest)!=parse_hex(MANIFEST)?{return Err("foreign carrier manifest");}
 let m=Manifest::decode(manifest).map_err(|_|"bad original C1 manifest")?;
 if m.world_id().bytes()!=parse_hex(WORLD)?{return Err("wrong local DEV terrain identity");}
 let mut ts:Vec<TerrainTile>=vec![];
 for (b,(x,raw,h)) in fields.into_iter().zip(DRY){
  if b.len()!=1057||commitment(b)!=parse_hex(raw)?{return Err("wrong ordered exact C1 terrain bytes");}
  let t=C1Terrain::decode(b,&m).map_err(|_|"bad C1 terrain original")?;
  let hash=parse_hex(h)?;
  if [t.chunk.cx,t.chunk.cz]!=[x,4]||t.hash(&m).map_err(|_|"bad tile hash")?!=hash
    ||t.encode(&m).map_err(|_|"bad C1 roundtrip")?!=b||t.epoch!=6||t.layer!=0||t.material as u16!=1{
    return Err("incorrect original C1 terrain identity or role");
  }
  ts.push(TerrainTile{chunk:[x,5],origin:[t.origin.x,t.origin.y,t.origin.z],source_hash:hash,
    step_cm:t.step_cm,heights:t.heights.try_into().map_err(|_|"unexpected C1 lattice")?,material:1,layer:0,epoch:6});
 }
 if (0..11).any(|i|ts[0].heights[i*11+10]!=ts[1].heights[i*11]){return Err("original bearing seam mismatch");}
 Ok(ts)
}

fn hash_bound(object:&Value,domain:&[u8])->Result<Id>{
 let mut o=object.as_object().ok_or("not source object")?.clone();
 let expected=parse_hex(o.remove("content_sha256").as_ref().and_then(Value::as_str).ok_or("no exact object digest")?)?;
 let mut b=domain.to_vec();b.extend(serde_json::to_vec(&o).map_err(|_|"source digest serialization")?);
 if commitment(&b)!=expected{return Err("mixed source record commitment mismatch");}
 Ok(expected)
}
fn str_num(v:&Value)->Result<i128>{
 v.as_str().ok_or("missing rational water numerator")?.parse().map_err(|_|"bad rational water numerator")
}
fn corners(o:&Value)->Result<[[i64;5];4]>{
 let raw=o["source_corner_records32_hex_NW_NE_SW_SE"].as_array().filter(|v|v.len()==4).ok_or("missing original source terrain corners")?;
 let claims=o["original_coarse_wet_height_water_flood_kind_flags"].as_array().filter(|v|v.len()==4).ok_or("missing original source mixed masks")?;
 let mut corner=[[0;5];4];
 for (i,source) in raw.iter().enumerate(){
  let s=source.as_str().filter(|s|s.len()==64&&s.is_ascii()).ok_or("bad retained source corner")?;
  let mut b=[0u8;32];
  for (j,x) in b.iter_mut().enumerate(){*x=u8::from_str_radix(&s[j*2..j*2+2],16).map_err(|_|"bad original corner encoding")?;}
  let got=[i32::from_le_bytes(b[..4].try_into().map_err(|_|"bad source Y")?) as i64,
    i32::from_le_bytes(b[4..8].try_into().map_err(|_|"bad source water level")?) as i64,
    u16::from_le_bytes(b[16..18].try_into().map_err(|_|"bad source flood index")?) as i64,b[30] as i64,b[31] as i64];
  if claims[i].as_array().filter(|a|a.len()==5).is_none_or(|v|v.iter().zip(got).any(|(q,n)|q.as_i64()!=Some(n)))
    ||got[0].abs()>1_000_000||!(0..=4).contains(&got[3])||got[4]&16!=0||got[2]>1000||
    ((got[3]==1||got[3]==4)&&(got[1]<got[0]||got[1].abs()>1_000_000)){
    return Err("original wet/mixed claims disagree with source corner bytes");
  }
  corner[i]=got;
 }
 if !corner.iter().any(|v|v[3]!=0||v[1]!=i32::MIN as i64){return Err("pretends mixed cell is dry C1");}
 Ok(corner)
}
fn mixed(o:&Value,key:[i64;2])->Result<(TerrainTile,usize,bool)>{
 if pair(&o["chunk_xz"])?!=key{return Err("wrong ordered mixed block");}
 let h=hash_bound(o,CHUNK_DOMAIN)?;
 let [a,b,c,d]=corners(o)?.map(|p|p[0]);
 let y=o["surface_y_cm_row_major"].as_array().filter(|x|x.len()==121).ok_or("mixed shape not exact old spacing")?;
 let mut heights=[0;121];
 for j in 0..11{for i in 0..11{
  let x=i as i64;let z=j as i64;
  let y0=if x+z<=10{a*(10-x-z)+b*x+c*z}else{b*(10-z)+c*(10-x)+d*(x+z-10)};
  let n=y0.div_euclid(10);
  if y[j*11+i].as_i64()!=Some(n){return Err("source mixed samples do not match original A03 plane");}
  heights[j*11+i]=n;
 }}
 let water=&o["water"];
 if water["collision_admitted"]!=false||water["channel_surface_generated"]!=false
  ||pair(&water["chunk_xz"])?!=key||water["owned_channel_centerlines_xzy_width_flow_kind_flags"].as_array().is_none_or(|a|!a.is_empty()){
  return Err("unexpected water collision or channel claim");
 }
 if water["source_nature_sha256"].as_str()!=Some(NATURE)||water["source_water_sha256"].as_str()!=Some(WATER){return Err("wrong original water source");}
 let coords=water["standing_water_vertices_rational_cm"].as_array().filter(|a|(3..=5).contains(&a.len())).ok_or("wrong pond vertices roster")?;
 let mut north=false;
 for p in coords{
  let a=p.as_array().filter(|a|a.len()==4).ok_or("bad water vertex")?;
  let x=str_num(&a[0])?;let z=str_num(&a[1])?;let d=signed(&a[2])? as i128;
  let [kx,kz]=key.map(|n|n as i128*10_000);
  if !(1..=100_000).contains(&d)||a[3].as_i64()!=Some(75598)||x<kx*d||x>(kx+10_000)*d
    ||z<kz*d||z>(kz+10_000)*d||z*149>4_515_000*d{
    return Err("actual water lies outside source tile, original height or authenticated north shore");
  }
  north|=z*149==4_515_000*d;
 }
 let n=water["standing_water_triangles"].as_array().filter(|a|(1..=3).contains(&a.len())).ok_or("wrong standing water index")?;
 for tri in n{
  let p=tri.as_array().filter(|a|a.len()==4).ok_or("wrong water index row")?;
  let ix=[signed(&p[0])?,signed(&p[1])?,signed(&p[2])?];
  if ix.iter().any(|i|*i<0||*i>=coords.len() as i64)||ix[0]==ix[1]||ix[0]==ix[2]||ix[1]==ix[2]||p[3].as_i64()!=Some(4){
    return Err("bad authentic standing water topology");
  }
 }
 // Never synthesize a canonical C1 record for these mixed cells. This is
 // only the shared A07 natural triangle adapter, with distinct material 3.
 Ok((TerrainTile{chunk:key,origin:[key[0]*10_000,0,key[1]*10_000],source_hash:h,step_cm:1_000,
    heights,material:3,layer:0,epoch:6},n.len(),north))
}
pub(crate) fn source_world(m:&[u8],ts:[&[u8];2],raw:&[u8])->Result<World>{
 let dry=carrier(m,ts)?;
 if raw.len()!=22128||!raw.is_ascii()||commitment(raw)!=parse_hex(RAW)?{return Err("unmatched exact A03 pond packet");}
 let v:Value=serde_json::from_slice(raw).map_err(|_|"invalid A03 source JSON")?;
 if hash_bound(&v,b"STRATA/A03/west-pond-access-dev1\0")?!=parse_hex(CONTENT)?||
    v["schema"].as_str()!=Some("STRATA_DEV_WEST_POND_ACCESS_V1")||v["archive_sha256"].as_str()!=Some(ARCHIVE)
    ||v["existing_dry_C1_carrier_sha256"].as_str()!=Some(CARRIER)||v["source_nature_sha256"].as_str()!=Some(NATURE)
    ||v["source_water_sha256"].as_str()!=Some(WATER)||v["pool_north_shore_z_cm"].as_str()!=Some("4515000/149")||
    !v["pool_extent_open_at_source_south_boundary"].as_bool().unwrap_or(false)||
    pair(&v["southern_source_region_missing"])?!=[-1,-1]||v["admitted_to_game"]!=false{
    return Err("wrong native A03 source/water lineage or unknown south nature");
 }
 let legs=v["authored_route_from_tower_street"]["directed_street_legs"].as_array().filter(|r|r.len()==13).ok_or("wrong actual route")?;
 if pair(&legs[12][0])?!=[-92500,40000]||pair(&legs[12][1])?!=[-90000,40000]||
   legs[12][2].as_str()!=Some("5dcd2bc00e2f81ad4db4b4ae68e10666fabadfc7e0984734115f07cf381fe24e")||
   v["natural_approach"]["plan_length_cm"].as_i64()!=Some(8500)||v["natural_approach"]["width_cm"].as_i64()!=Some(200){
   return Err("mismatched final actual street strip or natural approach");
 }
 let rows=v["mixed_chunks"].as_array().filter(|a|a.len()==8).ok_or("incomplete mixed set")?;
 let mut all=BTreeMap::new();let mut faces=0;let mut north=false;
 for (j,o) in rows.iter().enumerate(){
  let key=[-10+j as i64/4,j as i64%4];
  let (t,n,tip)=mixed(o,key)?;
  faces+=n;north|=tip;all.insert(key,t);
 }
 if faces!=21||!north{return Err("incomplete source mixed water faces");}
 let d=v["dry_seam_witnesses"].as_array().filter(|a|a.len()==2).ok_or("two original exact dry side vectors required")?;
 for i in 0..2{
  let t=&dry[i];let [x,_,_]=t.origin;
  let mixed=[x/10_000,3];
  let a=all.get(&mixed).ok_or("missing last mixed tile")?;
  let r=&d[i];
  if pair(&r["dry_chunk_xz"])?!=t.chunk||pair(&r["mixed_chunk_xz"])?!=mixed
    ||r["original_dry_C1_raw_sha256"].as_str()!=Some(DRY[i].1)||r["original_dry_C1_record_hash"].as_str()!=Some(DRY[i].2)
    ||a.heights[110..]!=t.heights[..11]
    ||r["exact_shared_heights_cm"].as_array().filter(|a|a.len()==11).is_none_or(|a|a.iter().zip(t.heights).any(|(v,n)|v.as_i64()!=Some(n))){
   return Err("both original dry C1 vectors must be exact");
  }
 }
 for t in dry{all.insert(t.chunk,t);}
 for (&[x,z],t) in &all{
  if let Some(e)=all.get(&[x+1,z]){
   if (0..11).any(|i|t.heights[i*11+10]!=e.heights[i*11]){return Err("mixed east seam mismatch");}
  }
  if let Some(s)=all.get(&[x,z+1]){
   if t.heights[110..]!=s.heights[..11]{return Err("mixed north seam mismatch");}
  }
 }
 // No water facets are ever handed to World, only unchanged terrain triangles.
 World::from_verified_successor_terrain(FRAME,&all.into_values().collect::<Vec<_>>()).map_err(|_|"unmodified natural triangles rejected")
}
