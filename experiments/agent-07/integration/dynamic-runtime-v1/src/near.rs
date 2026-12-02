//! Source-pinned AGC4 near windows with one fixed-state reviewed tower overlay.
use crate::{decode, parse_hex, Result, SourcePin};
use std::collections::{BTreeMap, BTreeSet};
use std::sync::Arc;
use serde_json::Value;
use strata_a07_controller::{
    c1::{Frame, Id, TerrainTile}, successor_prism::VerifiedRationalVerticalPrism,
    Controller, Input, World, V,
};
use strata_core::{commitment, domain_hash, Manifest};
use strata_world::records::TerrainTile as C1Terrain;

pub const MAX_PACKET: usize = 4 * 1024 * 1024;
const CONTEXT: &str = "93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0";
const ARCHIVE: &str = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17";
const ASSIGN: &str = "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63";
const NATURE: &str = "8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const MANIFEST: &str = "f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const SOURCE_WORLD: &str = "c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
fn anchor(entry:u32)->Result<(i64,V)>{
    match entry {
        0=>Ok((-11,V(-1012.5,768.,487.5))),
        1=>Ok((-10,V(-962.5,765.34,453.4044))),
        2=>Ok((-9,V(-885.0912294077713,764.34,439.9087705922287))),
        _=>Err("invalid initial route selection"),
    }
}
const FRAME: Frame = Frame {
    origin: [0;3], horizontal_limit: 1_000_000_000_000, vertical_limit: 10_000_000,
};
const TILES: [([i64;2], &str, &str);8] = [
    ([-11,4], "8ad019eb79786c15db117cb18083199b4ecdb96cb17cd9eeb2c9b10ff2ccfa30", "647e1d87eae5720037585621fa96bdcae1dba7d66a1ef3197e4378ac6061b6ef"),
    ([-11,5], "0547015018d54596b92d6a9f147abc7be2de7eaafdcce3a9f17aacff1efb6b4f", "965db0020d9be4e79e99a69aa7ce7e0433f90eceb4593707c9f660338aa4cd30"),
    ([-10,4], "037fb3f0ad00ead5f912c9fc0f3b40e0121ee18f42475b2152f169675d62014b", "ce32853fbe9c9f26ba1d5a242236dfbc849389e49db7651fb3e5ea3708eef6a8"),
    ([-10,5], "f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763", "5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72"),
    ([-9,4], "e599c8768214362c58ffbda39968b3eaea0e769c69d80b592657e425d3f4b313", "5de1df37d5db16bde0f344835aff0e0fc002a86680ddfa798e8f164b89e02ea1"),
    ([-9,5], "577e456314a7a44383b0b921379387493e94be938a4e4a1cec9e7a8c15c2df01", "3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae"),
    ([-8,4], "594f84fa98b365a8c3e76671748082cf308e9b222fc64cd0dad7828707fcb8e6", "4770d02770628b33a763ae4530556c351b07701d15b00f58f8de10f6973ada8d"),
    ([-8,5], "9f830810983a70a2905e372289be7fc2b1e1e09ee882bf92b1af8c5b22aa2b4e", "6cd3687e149243cf2e3f8346c1edc702aff931f850b802c0d74b5343d3d660e8"),
];
const INDEX: &[u8] = include_bytes!("ensemble-index.json");
const INDEX_SHA: &str = include_str!("ensemble-index.sha256");
const CLUSTER: &str = "76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6";
const BASELINE: &str = "7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119";
const BASELINE_INDEX: &str = "954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da";
const TERRAIN_RECEIPT: &str = "b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896";
const DEN: i64 = 1_000_000;
const MAX_WINDOW_PRISMS: usize = 3_600;

#[derive(Clone, Copy)]
struct Window { west: i64, entry:u32, variant:u32 }

impl Window {
    fn new(west:i64,entry:u32,variant:u32)->Result<Self> {
        if !(-11..=-9).contains(&west) {return Err("unadmitted AGC3 window");}
        anchor(entry)?;
        if !(1..=2).contains(&variant) {return Err("unknown immutable fixed interior variant");}
        Ok(Self{west,entry,variant})
    }
    fn bounds(&self)->[i64;4] {
        // Terrain closure is four tiles, while physical activation is a
        // smaller rectangle. The overlaps are respectively 30m and 20m.
        let east=match self.west {-11=>-97_000,-10=>-88_000,_=>-70_000};
        [self.west*10_000*DEN,40_000*DEN,east*DEN,60_000*DEN]
    }
    fn contains_tile(&self,[x,z]:[i64;2])->bool {
        (self.west..self.west+2).contains(&x) && [4,5].contains(&z)
    }
    fn contains_pose(&self,V(x,_,z):V)->bool {
        let b=self.bounds();
        (b[0] as f64/100_000_000.+0.35..=b[2] as f64/100_000_000.-0.35).contains(&x)
            && (400.35..=599.65).contains(&z)
    }
    fn intersects(&self,b:[i64;4])->bool {
        let a=self.bounds();
        a[0]<=b[2] && b[0]<=a[2] && a[1]<=b[3] && b[1]<=a[3]
    }
}

fn extent(points:impl Iterator<Item=[i64;2]>)->[i64;4] {
    points.fold([i64::MAX,i64::MAX,i64::MIN,i64::MIN],|[a,b,c,d],[x,z]|
        [a.min(x),b.min(z),c.max(x),d.max(z)])
}

struct Pin { parcel:Id, digest:Id, decision:Id, purpose:&'static str, kind:&'static str, count:usize, extent:[i64;4], tiles:BTreeSet<[i64;2]> }

fn pins(w:Window)->Result<Vec<Pin>> {
    if commitment(INDEX)!=parse_hex(INDEX_SHA.trim_end())? {return Err("cluster index hash mismatch");}
    let v:Value=serde_json::from_slice(INDEX).map_err(|_|"invalid bound cluster index")?;
    for (field,expected) in [
        ("schema","STRATA_A07_AGC2_ENSEMBLE_SOURCE_V1"),("ensemble_content_sha256",CLUSTER),
        ("baseline_cluster_content_sha256",BASELINE),("baseline_source_index_sha256",BASELINE_INDEX),
        ("planning_context", CONTEXT),("source_tile_sha256",NATURE),("input_zip_sha256",ARCHIVE),
        ("assignment_sha256",ASSIGN),("terrain_carrier_content_sha256",TERRAIN_RECEIPT),
        ("terrain_source_world_id",SOURCE_WORLD),
    ] {
        if v[field].as_str()!=Some(expected) {return Err("cluster provenance mismatch");}
    }
    let rows=v["parcels"].as_array().filter(|x|x.len()==37).ok_or("invalid cluster closure")?;
    let field=|r:&Value,k:&str| -> Result<Id> {parse_hex(r[k].as_str().ok_or("cluster pin missing")?)};
    let mut previous=None;
    let mut accepted=vec![];
    let mut total=0usize;
    for r in rows {
        let parcel=field(r,"parcel_id")?;
        if previous.is_some_and(|p|p>=parcel) {return Err("cluster parcel order invalid");}
        previous=Some(parcel);
        let b=r["bounds_xz_numerator_cm"].as_array().filter(|a|a.len()==4).ok_or("invalid cluster bounds")?;
        let n=|i:usize|b[i].as_i64().ok_or("invalid cluster bound");
        let extent=[n(0)?,n(1)?,n(2)?,n(3)?];
        if extent[0]>=extent[2] || extent[1]>=extent[3] ||
            extent[0]< -110_000*DEN || extent[2]>-70_000*DEN ||
            extent[1]<40_000*DEN || extent[3]>60_000*DEN
        {return Err("cluster site outside certified terrain");}
        let purpose=match r["purpose"].as_str(){
            Some("housing")=>"housing",Some("workshop")=>"workshop",Some("public")=>"public",
            _=>return Err("invalid cluster purpose"),
        };
        let count=r["solid_count"].as_u64().filter(|&n|(1..=4096).contains(&n))
            .ok_or("invalid cluster count")? as usize;
        total+=count;
        if r["source_nature_tile_sha256"].as_str()!=Some(NATURE){
            return Err("unmatched source nature tile for parcel");
        }
        let (kind,decision)=match r["record_kind"].as_str(){
            Some("building_draft_v1")=>("building_draft_v1",field(r,"decision_id")?),
            Some("civic_access_draft_v1") if r.get("decision_id")==Some(&Value::Null)=>{
                field(r,"prior_building_decision_id")?;
                ("civic_access_draft_v1",field(r,"civic_access_content_sha256")?)
            },
            _=>return Err("unknown ensemble source record"),
        };
        let mut tiles=BTreeSet::new();
        for v in r["required_closed_terrain_chunks"].as_array().ok_or("missing source terrain closure")? {
            let a=v.as_array().filter(|x|x.len()==2).ok_or("bad terrain key")?;
            let k=[a[0].as_i64().ok_or("bad terrain X")?,a[1].as_i64().ok_or("bad terrain Z")?];
            if !TILES.iter().any(|t|t.0==k) || !tiles.insert(k) {
                return Err("unbound source terrain key");
            }
        }
        if tiles.is_empty(){return Err("empty terrain support closure");}
        if w.intersects(extent) {
            accepted.push(Pin{parcel,digest:field(r,"raw_sha256")?,decision,purpose,kind,count,extent,tiles});
        }
    }
    if total!=5881 || accepted.is_empty() || accepted.len()>=37 {
        return Err("unbounded window or wrong cluster site count");
    }
    Ok(accepted)
}

struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, n:usize) -> Result<&'a [u8]> {
        if n>self.0.len() { return Err("truncated AGC3"); }
        let (head,rest)=self.0.split_at(n); self.0=rest; Ok(head)
    }
    fn fixed<const N:usize>(&mut self) -> Result<[u8;N]> {
        self.take(N)?.try_into().map_err(|_| "truncated AGC3")
    }
    fn u32(&mut self) -> Result<u32> { Ok(u32::from_le_bytes(self.fixed()?)) }
    fn i64(&mut self) -> Result<i64> { Ok(i64::from_le_bytes(self.fixed()?)) }
    fn blob(&mut self, max:usize) -> Result<&'a [u8]> {
        let n=self.u32()? as usize;
        if n==0 || n>max { return Err("AGC3 input size"); }
        self.take(n)
    }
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


const SAMPLE_DEN:i128=1_000_000_000;

fn ground(tiles:&BTreeMap<[i64;2],TerrainTile>,p:[i64;2])->Result<i128> {
    for t in tiles.values() {
        let local=[p[0]-t.origin[0]*DEN,p[1]-t.origin[2]*DEN];
        if local.iter().any(|&v|!(0..=10_000*DEN).contains(&v)) {continue;}
        let step=1000*DEN;
        let [ix,iz]=local.map(|v|(v/step).min(9) as usize);
        let x=i128::from(local[0]-ix as i64*step);
        let z=i128::from(local[1]-iz as i64*step);
        let k=iz*11+ix;
        let [a,b,c,d]=[t.heights[k],t.heights[k+1],t.heights[k+11],t.heights[k+12]].map(i128::from);
        return Ok(if x+z<=SAMPLE_DEN {
            a*SAMPLE_DEN+(b-a)*x+(c-a)*z
        }else{
            d*SAMPLE_DEN+(b-d)*(SAMPLE_DEN-z)+(c-d)*(SAMPLE_DEN-x)
        });
    }
    Err("terrain supporting source footprint unavailable")
}

fn check_ground_support(tiles:&BTreeMap<[i64;2],TerrainTile>,p:&VerifiedRationalVerticalPrism)->Result<()> {
    let a=p.corners_xz_numerator_cm;
    let mid=[a.iter().map(|q|q[0]).sum::<i64>().div_euclid(4),a.iter().map(|q|q[1]).sum::<i64>().div_euclid(4)];
    let lo=(i128::from(p.y_range_cm[0])-2)*SAMPLE_DEN;
    let hi=(i128::from(p.y_range_cm[1])+2)*SAMPLE_DEN;
    for q in a.into_iter().chain([mid]){
        let g=ground(tiles,q)?;
        if !(lo..=hi).contains(&g) {return Err("foundation/step prism misses original C1 support");}
    }
    Ok(())
}


const TOWER:&str="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f";
const BASE_TOWER:&str="2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14";
const OVERLAY_LEN:usize=483175;
const OVERLAY_RAW:&str="be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2";
const OVERLAY_CONTENT:&str="de2aed1a39183b589e3aca2d0f380b4bcede97b4c04d793bf845969c855ef11f";
const ENTRY_DOOR:&str="55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce";

fn assert_pin(v:&Value, hash:&str)->Result<()>{
    let bytes=serde_json::to_vec(v).map_err(|_|"interior subrecord canonical serialization")?;
    if commitment(&bytes)!=parse_hex(hash)?{return Err("wrong fixed interior subrecord");}
    Ok(())
}

fn add_interior_part(
    result:&mut Vec<VerifiedRationalVerticalPrism>, batch:&Value, expected:usize, w:Window, tower:&Pin, context:Id,
    source:Id, serial:&mut u32
)->Result<()>{
    let solids=batch["raw_development_collision_solids"].as_array().filter(|a|a.len()==expected)
        .ok_or("incorrect fixed interior prism count")?;
    for s in solids{
        if s["kind"].as_str()!=Some("extruded-quad-xzy") || s["xz_denominator"].as_i64()!=Some(DEN){
            return Err("invalid fixed interior prism encoding");
        }
        let q=s["corners_xz_numerator_cm"].as_array().filter(|q|q.len()==4).ok_or("fixed interior quad missing")?;
        let points=[super::pair(&q[0])?,super::pair(&q[1])?,super::pair(&q[2])?,super::pair(&q[3])?];
        let [x0,z0,x1,z1]=tower.extent;
        if points.into_iter().any(|[x,z]| !(x0..=x1).contains(&x) || !(z0..=z1).contains(&z)
            || !(-100_000_000_000..=-90_000_000_000).contains(&x) || !(40_000_000_000..=50_000_000_000).contains(&z)) {
            return Err("fixed interior prism outside admitted tower and exact carrier");
        }
        let y=super::pair(&s["y_range_cm"])?;
        let mut basis=source.to_vec();
        basis.extend(w.variant.to_le_bytes());
        basis.extend(serial.to_le_bytes());
        *serial+=1;
        if w.intersects(extent(points.into_iter())) {
            result.push(VerifiedRationalVerticalPrism{ context,source_decision:source,
                collider:domain_hash(b"STRATA/a07-agc4-fixed-interior-prism/v1",&basis),
                corners_xz_numerator_cm:points,y_range_cm:y,material:2 });
        }
    }
    Ok(())
}


const PORTAL_SHA:&str="25b70138bb285ab5809badf4933cb622ddfe83d2e808b562a2b93d6fb1347020";
struct DoorProof { leaf_index:usize, alternate:VerifiedRationalVerticalPrism,
    sweep:VerifiedRationalVerticalPrism, walls:[VerifiedRationalVerticalPrism;2], anchor:V }
fn rect(bounds:[i64;4])->[[i64;2];4]{
    let [x0,z0,x1,z1]=bounds;[[x0,z0],[x1,z0],[x1,z1],[x0,z1]]
}
fn inside_rect(a:[i64;4],b:[i64;4])->bool{b[0]<=a[0]&&b[1]<=a[1]&&a[2]<=b[2]&&a[3]<=b[3]}
fn door_proof(
    portal:&Value,current:&VerifiedRationalVerticalPrism,other:VerifiedRationalVerticalPrism,leaf_index:usize,variant:u32
)->Result<DoorProof>{
    assert_pin(portal,PORTAL_SHA)?;
    let [hx,hz]=super::pair(&portal["hinge_xz_numerator_cm"])?;
    let [ax,az]=super::pair(&portal["interaction_anchor_xz_numerator_cm"])?;
    let y=super::pair(&portal["y_range_cm"])?;
    let q=portal["conservative_sweep_xz_numerator_cm"].as_array().filter(|q|q.len()==4).ok_or("unsigned shape for authored doorway clearance")?;
    let corners=[super::pair(&q[0])?,super::pair(&q[1])?,super::pair(&q[2])?,super::pair(&q[3])?];
    let b=extent(corners.into_iter());
    let oa=extent(current.corners_xz_numerator_cm.into_iter());
    let ob=extent(other.corners_xz_numerator_cm.into_iter());
    let (open,closed)=if variant==1 {(oa,ob)}else{(ob,oa)};
    if corners.into_iter().collect::<BTreeSet<_>>()!=rect(b).into_iter().collect() ||
        current.y_range_cm!=y||other.y_range_cm!=y||!inside_rect(open,b)||!inside_rect(closed,b)||
        portal["opening_angle_degrees"].as_u64()!=Some(90)||portal["xz_denominator"].as_i64()!=Some(DEN)||
        !(b[0]<hx&&hx<b[2]&&b[1]<hz&&hz<b[3])||open[2]!=hx||open[3]!=hz||closed[1]!=hz||
        current.corners_xz_numerator_cm.into_iter().collect::<BTreeSet<_>>()!=rect(oa).into_iter().collect()||
        other.corners_xz_numerator_cm.into_iter().collect::<BTreeSet<_>>()!=rect(ob).into_iter().collect(){
        return Err("authored doorway is not an admitted quarter-turn pair");
    }
    // In hinge-relative X/Z, each closed point has z>=0 and rotates toward
    // negative X. At every 0..90deg angle any rotated x>0 implies original
    // x>0 and thus rotated z>=0. Full radial extrema and narrow outward/thin
    // edges are bounded below, without admitting the conservative actor
    // envelope's outward/negative-Z corner as actual swept leaf geometry.
    let tx=(closed[0]-hx).abs().max((closed[2]-hx).abs()) as i128;
    let tz=(closed[3]-hz) as i128;
    let r2=tx*tx+tz*tz;
    let inward=(hx-b[0]) as i128;let forward=(b[3]-hz) as i128;
    if r2>inward*inward||r2>forward*forward||tx>(b[2]-hx) as i128||tx>(hz-b[1]) as i128{
        return Err("authored actor envelope does not enclose rigid leaf sweep");
    }
    let make=|bounds:[i64;4],ordinal:u8|{
        let mut sl=current.clone();
        sl.corners_xz_numerator_cm=rect(bounds);
        let mut hash=current.collider.to_vec();hash.push(ordinal);
        sl.collider=domain_hash(b"STRATA/a07-agd5-swing-guard/v1",&hash);sl
    };
    Ok(DoorProof{leaf_index,alternate:other,sweep:make(b,0),
        walls:[make([b[0],b[1],hx,b[3]],1),make([hx,hz,b[2],b[3]],2)],
        anchor:V(ax as f64/100_000_000.,(y[0]-2) as f64/100.,az as f64/100_000_000.)})
}

struct DoorNear { alternate:Arc<World>, actor_guard:Arc<World>, anchor:V }
struct WindowWorld { primary:Arc<World>, base_variant:u32, door:Option<DoorNear> }
impl WindowWorld{
    fn for_variant(&self,v:u32)->&World{
        if v!=self.base_variant { if let Some(d)=&self.door{return &d.alternate;} }
        &self.primary
    }
}

fn append_overlay(bytes:&[u8],context:Id,source:Id,tower:&Pin,w:Window,prisms:&mut Vec<VerifiedRationalVerticalPrism>)->Result<Option<DoorProof>>{
    if bytes.len()!=OVERLAY_LEN || !bytes.is_ascii() || commitment(bytes)!=source {
        return Err("unmatched exact fixed interior overlay");
    }
    let v:Value=serde_json::from_slice(bytes).map_err(|_|"invalid fixed interior JSON")?;
    for (field,pin) in [("schema","STRATA_A05_DEV_HEAVY_APARTMENTS_V1"),("parcel_id",TOWER),
        ("base_raw_sha256",BASE_TOWER),("content_sha256",OVERLAY_CONTENT)] {
        if v[field].as_str()!=Some(pin){return Err("mismatched fixed interior source lineage");}
    }
    let body=v.as_object().ok_or("fixed interior object required")?;
    if super::id(&v["base_decision_id"])?!=tower.decision || v["source_epoch"].as_u64()!=Some(3)
        || v["source_nature_sha256"].as_str()!=Some(NATURE)
        || v["source_assignment_id"].as_str()!=Some("b069d4facdd9d955db9b1dde717963f43908b3c6f8bd05178f86ad81005e46cc") {
        return Err("foreign fixed interior base decision");
    }
    let mut body=body.clone();
    body.remove("content_sha256");
    let canonical=serde_json::to_vec(&body).map_err(|_|"cannot serialize fixed interior commitment")?;
    if domain_hash(b"STRATA/a05-dev-apartment-overlay/v1",&canonical)!=parse_hex(OVERLAY_CONTENT)?{
        return Err("fixed interior content digest");
    }
    let start=prisms.len();
    let static_part=&v["static_overlay"];
    assert_pin(static_part,"d85abd6deebdb063916dd040b8995c8a187d480350199b71dc31bca6e6ef636a")?;
    let mut serial=0;
    add_interior_part(prisms,static_part,322,w,tower,context,source,&mut serial)?;
    let portals=v["portals"].as_array().filter(|a|a.len()==70).ok_or("fixed door roster changed")?;
    let mut seen=BTreeSet::new();
    let mut target=false;
    let mut proof=None;
    for entry in portals {
        let id=entry["door_id"].as_str().ok_or("missing named fixed door")?;
        if !seen.insert(parse_hex(id)?){return Err("duplicate named fixed door");}
        let states=&entry["state_payloads"];
        let chosen=if id==ENTRY_DOOR{
            if entry["name"].as_str()!=Some("00A-entry"){return Err("fixed leaf selector mismatch");}
            target=true;
            assert_pin(&states["open"],"896239596d3d404d61d95b1c69500ca393330b7002329411d3400443ad77bd90")?;
            assert_pin(&states["closed"],"f83e92926b404ef6d3cff3185918df13c9b43f70f5d4ea0f465e8d206262e207")?;
            if w.variant==2 {"closed"} else {"open"}
        }else{"open"};
        let before=prisms.len();
        let ord=serial;
        add_interior_part(prisms,&states[chosen],1,w,tower,context,source,&mut serial)?;
        if id==ENTRY_DOOR{
            assert_pin(entry,PORTAL_SHA)?;
            let mut alternate=vec![];let mut serial=ord;
            let alt=if w.variant==1 {"closed"}else{"open"};
            add_interior_part(&mut alternate,&states[alt],1,Window{variant:3-w.variant,..w},tower,context,source,&mut serial)?;
            if w.west== -10 {
                if alternate.len()!=1||prisms.len()!=before+1 {return Err("incomplete both-variant source door window");}
                proof=Some(door_proof(entry,&prisms[before],alternate.pop().ok_or("missing alternate leaf")?,before,w.variant)?);
            }else if !alternate.is_empty()||prisms.len()!=before{return Err("selectable leaf unexpectedly intersects distal window");}
        }
    }
    if !target || serial!=392 || prisms.len()-start!=match w.west {-11=>48,-10=>392,_=>0} {
        return Err("fixed interior near projection differs from certified membership");
    }
    Ok(proof)
}

fn stage_bytes(raw:&[u8])->Result<(u32,Window,usize,usize,Arc<WindowWorld>)> {
    if raw.len()>MAX_PACKET {return Err("AGD5 packet size");}
    let mut r=Reader(raw);
    let context=parse_hex(CONTEXT)?;
    if r.fixed::<4>()? != *b"AGD5" || r.fixed::<32>()? != context || r.fixed::<32>()? != parse_hex(CLUSTER)? || r.fixed::<32>()? != parse_hex(INDEX_SHA.trim_end())? {
        return Err("wrong local cluster or successor context");
    }
    let rev=r.u32()?;
    let window=Window::new(r.i64()?,r.u32()?,r.u32()?)?;
    let expected=pins(window)?;
    let needed:BTreeSet<_>=TILES.iter().map(|t|t.0).filter(|&k|window.contains_tile(k))
        .chain(expected.iter().flat_map(|p|p.tiles.iter().copied())).collect();
    if !(4..=5).contains(&needed.len()){return Err("unbounded terrain closure");}
    if rev==0 {return Err("invalid successor revision");}
    let manifest_raw=r.blob(160)?;
    if manifest_raw.len()!=160 || commitment(manifest_raw)!=parse_hex(MANIFEST)? {
        return Err("unmatched C1 carrier manifest");
    }
    let manifest=Manifest::decode(manifest_raw).map_err(|_|"C1 manifest decode")?;
    if manifest.world_id().bytes()!=parse_hex(SOURCE_WORLD)? || manifest.genesis().final_epoch!=6 {
        return Err("wrong C1 terrain world or epoch");
    }
    if r.u32()? as usize != needed.len() {return Err("wrong closed set of original tiles");}
    let mut tiles=BTreeMap::new();
    for _ in 0..needed.len() {
        let bytes=r.blob(1057)?;
        if bytes.len()!=1057 {return Err("wrong C1 terrain length");}
        let tile=C1Terrain::decode(bytes,&manifest).map_err(|_|"C1 tile decode")?;
        let key=[tile.chunk.cx,tile.chunk.cz];
        if !needed.contains(&key) {return Err("tile outside requested window closure");}
        let (_,raw_sha,c1_hash)=TILES.iter().find(|p|p.0==key).ok_or("tile outside pilot source window")?;
        let hash=parse_hex(c1_hash)?;
        if commitment(bytes)!=parse_hex(raw_sha)?
            || tile.hash(&manifest).map_err(|_|"C1 tile hash")?!=hash
            || tile.encode(&manifest).map_err(|_| "C1 tile re-encode")? != bytes
            || tile.epoch!=6 || tile.layer!=0 {
            return Err("unmatched original C1 source tile");
        }
        let local=TerrainTile {
            chunk:key, origin:[tile.origin.x,tile.origin.y,tile.origin.z], source_hash:hash,
            step_cm:tile.step_cm, heights:tile.heights.try_into().map_err(|_| "C1 tile heights")?,
            material:tile.material as u16, layer:tile.layer,epoch:tile.epoch,
        };
        if tiles.insert(key,local).is_some() {return Err("duplicated source tile");}
    }
    for (&[x,z],p) in &tiles {
        if let Some(q)=tiles.get(&[x+1,z]) {
            if (0..11).any(|i|p.heights[i*11+10]!=q.heights[i*11]) {
                return Err("C1 east seam mismatch");
            }
        }
        if let Some(q)=tiles.get(&[x,z+1]) {
            if p.heights[110..]!=q.heights[..11] {return Err("C1 south seam mismatch");}
        }
    }
    if r.u32()? as usize != expected.len() {return Err("incomplete or additional parcel closure");}
    let mut seen=BTreeSet::<Id>::new();
    let mut decisions=BTreeSet::new();
    let mut fronts=Vec::new();
    let mut prisms=vec![];
    for _ in 0..expected.len() {
        let bytes=r.blob(512*1024)?;
        let digest=commitment(bytes);
        let row=expected.iter().find(|p|p.digest==digest).ok_or("unmatched exact cluster parcel")?;
        if !seen.insert(row.parcel) {return Err("duplicate cluster parcel");}
        let pin=SourcePin{
            context,archive_sha256:parse_hex(ARCHIVE)?,assignments_sha256:parse_hex(ASSIGN)?,
            parcel:row.parcel,nature_sha256:parse_hex(NATURE)?,raw_sha256:digest,
            decision:row.decision,purpose:row.purpose,kind:row.kind,
        };
        let observed=decode(bytes,&pin)?;
        if !decisions.insert(observed.decision) {return Err("duplicate cluster decision");}
        if observed.solids.len()!=row.count ||
            extent(observed.solids.iter().flat_map(|p|p.corners_xz_numerator_cm))!=row.extent {
            return Err("observed parcel bounds/count disagree with admission index");
        }
        if observed.support_indices.is_empty(){return Err("missing natural support-role source");}
        for &idx in &observed.support_indices {check_ground_support(&tiles,&observed.solids[idx])?;}
        let start=prisms.len();
        prisms.extend(observed.solids.into_iter().filter(|p|
            window.intersects(extent(p.corners_xz_numerator_cm.into_iter()))
        ));
        fronts.push((row.extent,start..prisms.len()));
        if prisms.len()>MAX_WINDOW_PRISMS {return Err("effective near collider limit");}
    }
    let tower_id=parse_hex(TOWER)?;
    let (extra,door_proof)=if let Some(tower)=expected.iter().find(|p|p.parcel==tower_id) {
        if tower.digest!=parse_hex(BASE_TOWER)? || !tower.tiles.contains(&[-10,4]) || !tiles.contains_key(&[-10,4]) {
            return Err("tower overlay lacks matched base or original C1 carrier");
        }
        let from=prisms.len();
        let overlay=r.blob(OVERLAY_LEN)?;
        let source=parse_hex(OVERLAY_RAW)?;
        if !decisions.insert(source){return Err("duplicate overlay projection identity");}
        let proof=append_overlay(overlay,context,source,tower,window,&mut prisms)?;
        fronts.push((tower.extent,from..prisms.len()));
        (prisms.len()-from,proof)
    } else {(0,None)};
    if prisms.len()>MAX_WINDOW_PRISMS {return Err("combined effective near collider limit");}
    if !r.0.is_empty() {return Err("trailing AGD5 data");}
    let count=prisms.len();
    let tiles:Vec<_>=tiles.into_values().collect();
    let world=World::from_verified_successor_terrain(FRAME,&tiles)
        .map_err(|_|"terrain geometry cannot be staged")?
        .with_verified_rational_vertical_prisms(FRAME,context,&decisions,&prisms)
        .map_err(|_|"oriented convex geometry cannot be staged")?;
    for (i,(a,ac)) in fronts.iter().enumerate() {
        let aslice=&prisms[ac.clone()];
        for (j,p) in aslice.iter().enumerate() {
            if aslice[j+1..].iter().any(|q|shares_volume(p,q)) {
                return Err("overlapping same-parcel prisms");
            }
        }
        for (b,bc) in &fronts[i+1..] {
            if a[0]>=b[2] || b[0]>=a[2] || a[1]>=b[3] || b[1]>=a[3] {continue;}
            if aslice.iter().any(|p|prisms[bc.clone()].iter().any(|q|shares_volume(p,q))) {
                return Err("overlapping cross-parcel prisms");
            }
        }
    }
    let door=if let Some(d)=door_proof{
        for (idx,p) in prisms.iter().enumerate(){
            if idx==d.leaf_index {continue;}
            if shares_volume(&d.alternate,p)||d.walls.iter().any(|v|shares_volume(v,p)){
                return Err("exact alternate or constrained quarter-swing hits scene geometry");
            }
        }
        let mut alternate=prisms.clone();
        alternate[d.leaf_index]=d.alternate;
        let alt=World::from_verified_successor_terrain(FRAME,&tiles).map_err(|_|"alternate terrain rejected")?
            .with_verified_rational_vertical_prisms(FRAME,context,&decisions,&alternate)
            .map_err(|_|"alternate leaf rejected")?;
        let actor=World::from_verified_successor_terrain(FRAME,&tiles).map_err(|_|"guard terrain rejected")?
            .with_verified_rational_vertical_prisms(FRAME,context,&decisions,&[d.sweep])
            .map_err(|_|"actor sweep guard rejected")?;
        Some(DoorNear{alternate:Arc::new(alt),actor_guard:Arc::new(actor),anchor:d.anchor})
    }else{None};
    Ok((rev,window,count,extra,Arc::new(WindowWorld{primary:Arc::new(world),base_variant:window.variant,door})))
}


struct Active {
    revision:u32, window:Window, count:usize, extra:usize, scene:Arc<WindowWorld>,
    player:Controller, blocked:bool, sealed_nonce:u32,
}
impl Active { fn world(&self)->&World {self.scene.for_variant(self.window.variant)} }
struct Candidate {
    revision:u32, window:Window, count:usize, extra:usize, scene:Arc<WindowWorld>, nonce:Option<u32>,
}
#[derive(Default)]
pub struct EnsembleStage {
    active:Option<Active>, prepared:Option<Candidate>, rollback:Option<(u32,Option<Active>)>,
    high:u32, high_nonce:u32, last_door_error:u32,
}
impl EnsembleStage{
    pub fn prepare(&mut self,raw:&[u8])->Result<()>{
        if self.rollback.is_some()||self.prepared.is_some(){return Err("previous AGD5 candidate unsolved");}
        let (revision,window,count,extra,scene)=stage_bytes(raw)?;
        if revision<=self.high{return Err("stale AGD5 revision");}
        let c=Candidate{revision,window,count,extra,scene,nonce:None};
        self.player_for(&c)?;
        self.high=revision;self.prepared=Some(c);Ok(())
    }

    fn eligibility(a:&Active)->u32{
        let Some(d)=&a.scene.door else{return 0;};
        let V(x,y,z)=a.player.position();let V(ax,ay,az)=d.anchor;
        if !a.player.grounded()||(y-ay).abs()>0.18||(x-ax).hypot(z-az)>1.45{return 2;}
        if !a.scene.for_variant(1).successor_pose_clear(&a.player)
            ||!a.scene.for_variant(2).successor_pose_clear(&a.player)
            ||!d.actor_guard.successor_pose_clear(&a.player){return 3;}
        1
    }
    // Return one stable error code as well as keeping it in the diagnostic read;
    // no failed intent mutates accepted world/nonce/revision/collision.
    pub fn door_prepare(&mut self,revision:u32,nonce:u32,desired:u32)->u32{
        let err=self.door_prepare_result(revision,nonce,desired).err().unwrap_or(0);
        self.last_door_error=err;err
    }
    fn door_prepare_result(&mut self,revision:u32,nonce:u32,desired:u32)->std::result::Result<(),u32>{
        if self.prepared.is_some()||self.rollback.is_some(){return Err(1);}
        if revision<=self.high||nonce<=self.high_nonce{return Err(4);}
        let a=self.active.as_ref().ok_or(1u32)?;
        if a.scene.door.is_none(){return Err(1);}
        if !(1..=2).contains(&desired)||desired==a.window.variant{return Err(5);}
        match Self::eligibility(a){1=>(),2=>return Err(2),3=>return Err(3),_=>return Err(1)}
        let c=Candidate{revision,window:Window{variant:desired,..a.window},count:a.count,
            extra:a.extra,scene:Arc::clone(&a.scene),nonce:Some(nonce)};
        self.player_for(&c).map_err(|_|3u32)?;
        self.high=revision;self.high_nonce=nonce;self.prepared=Some(c);Ok(())
    }
    pub fn door_error(&self)->u32{self.last_door_error}

    fn player_for(&self,c:&Candidate)->Result<Controller>{
        let world=c.scene.for_variant(c.window.variant);
        let w=c.window;
        if let Some(old)=&self.active{
            if old.window.entry!=w.entry||!old.window.contains_pose(old.player.position())
                ||!w.contains_pose(old.player.position())||!world.successor_pose_clear(&old.player)
                ||(old.player.grounded()&&old.player.contact_material(world)!=old.player.contact_material(old.world())){
                return Err("AGD5 candidate would intersect player or change physical support");
            }
            if c.nonce.is_some(){
                if !Arc::ptr_eq(&old.scene,&c.scene)||old.window.variant==w.variant||Self::eligibility(old)!=1{
                    return Err("door sweep lost live pose clearance before publication");
                }
            }else if old.window.variant!=w.variant{return Err("near stream cannot change accepted door variant");}
            return Ok(old.player.clone());
        }
        if c.nonce.is_some(){return Err("door intent has no original active body");}
        let (initial,anchor)=anchor(w.entry)?;
        if w.west!=initial{return Err("wrong window for initial spawn selection");}
        let p=Controller::spawn_successor_near(world,anchor).ok_or("no bounded source spawn")?;
        if !w.contains_pose(p.position())||!p.grounded()||p.contact_material(world)!=1{return Err("spawn not supported by original terrain");}
        Ok(p)
    }
    pub fn validate(&self,revision:u32)->Result<()>{
        let c=self.prepared.as_ref().ok_or("no prepared AGD5 candidate")?;
        if c.revision!=revision||self.rollback.is_some(){return Err("wrong AGD5 candidate revision");}
        self.player_for(c)?;Ok(())
    }
    pub fn commit(&mut self,revision:u32)->Result<()>{
        self.validate(revision)?;
        let c=self.prepared.take().ok_or("no prepared AGD5 candidate")?;
        let player=self.player_for(&c)?;
        let inherited=self.active.as_ref();
        let sealed_nonce=c.nonce.or_else(||inherited.map(|a|a.sealed_nonce)).unwrap_or(0);
        let blocked=inherited.is_some_and(|a|a.blocked);
        let old=self.active.replace(Active{revision,window:c.window,count:c.count,extra:c.extra,
            scene:c.scene,player,blocked,sealed_nonce});
        self.rollback=Some((revision,old));Ok(())
    }
    pub fn abort(&mut self,revision:u32)->Result<()>{
        if self.prepared.as_ref().map(|c|c.revision)!=Some(revision){return Err("wrong AGD5 abort revision");}
        self.prepared=None;Ok(())
    }
    pub fn rollback(&mut self,revision:u32)->Result<()>{
        if self.rollback.as_ref().map(|p|p.0)!=Some(revision){return Err("wrong AGD5 rollback revision");}
        self.active=self.rollback.take().ok_or("no AGD5 rollback state")?.1;Ok(())
    }
    pub fn seal(&mut self,revision:u32)->Result<()>{
        if self.rollback.as_ref().map(|p|p.0)!=Some(revision){return Err("wrong AGD5 seal revision");}
        self.rollback=None;Ok(())
    }
    pub fn advance(&mut self,ns:u64,x:f64,z:f64,flags:u32)->Result<()>{
        if self.rollback.is_some()||self.prepared.as_ref().is_some_and(|c|c.nonce.is_some())
            ||!x.is_finite()||!z.is_finite()||x.abs()>1.||z.abs()>1.||flags&!15!=0||
            // Existing game frames are <=250 ms; reject pathological caller-supplied elapsed values.
            ns>250_000_000{
            return Err("paused dynamic/paired stage or invalid fixed-step input");
        }
        let a=self.active.as_mut().ok_or("no active AGD5 stage")?;
        let mut next=a.player.clone();let recovered=next.recovery_count();
        let mut acceptable=true;
        let ok=next.advance_observed(a.world(),ns,Input{
            x,z,sprint:flags&1!=0,crouch:flags&2!=0,jump:flags&4!=0,climb:0.,
        },flags&8==0,|p|{acceptable&=a.window.contains_pose(p.position());});
        if !ok||!acceptable||next.recovery_count()!=recovered{a.blocked=true;}
        else{a.player=next;a.blocked=false;}
        Ok(())
    }
    pub fn read(&self,field:u32)->f64{
        let visible=match &self.rollback{Some((_,old))=>old.as_ref(),None=>self.active.as_ref()};
        let Some(a)=visible else{return if matches!(field,8|12|13|14|15|16|17){0.}else{f64::NAN};};
        let V(x,y,z)=a.player.position();
        match field{
            0=>x,1=>y,2=>z,3=>u8::from(a.player.grounded()).into(),4=>a.revision.into(),
            5=>a.player.ticks() as f64,6=>a.player.recovery_count() as f64,7=>u8::from(a.blocked).into(),
            8=>1.,9=>a.window.west as f64,10=>a.count as f64,11=>a.window.entry.into(),
            12=>if a.extra==0{0.}else{a.window.variant.into()},13=>a.extra as f64,14=>a.sealed_nonce.into(),
            15=>u8::from(a.scene.door.is_some()).into(),16=>a.window.variant.into(),
            17=>if self.rollback.is_some()||self.prepared.is_some(){0.}else{Self::eligibility(a).into()},
            _=>f64::NAN,
        }
    }
}

