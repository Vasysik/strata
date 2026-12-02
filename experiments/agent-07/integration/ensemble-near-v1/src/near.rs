//! Source-pinned AGC3 near windows for one development cluster.
use crate::{decode, parse_hex, Result, SourcePin};
use std::collections::{BTreeMap, BTreeSet};
use serde_json::Value;
use strata_a07_controller::{
    c1::{Frame, Id, TerrainTile}, successor_prism::VerifiedRationalVerticalPrism,
    Controller, Input, World, V,
};
use strata_core::{commitment, Manifest};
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
struct Window { west: i64, entry:u32 }

impl Window {
    fn new(west:i64,entry:u32)->Result<Self> {
        if !(-11..=-9).contains(&west) {return Err("unadmitted AGC3 window");}
        anchor(entry)?;
        Ok(Self{west,entry})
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

fn stage_bytes(raw:&[u8])->Result<(u32,Window,usize,World)> {
    if raw.len()>MAX_PACKET {return Err("AGC3 packet size");}
    let mut r=Reader(raw);
    let context=parse_hex(CONTEXT)?;
    if r.fixed::<4>()? != *b"AGC3" || r.fixed::<32>()? != context || r.fixed::<32>()? != parse_hex(CLUSTER)? || r.fixed::<32>()? != parse_hex(INDEX_SHA.trim_end())? {
        return Err("wrong local cluster or successor context");
    }
    let rev=r.u32()?;
    let window=Window::new(r.i64()?,r.u32()?)?;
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
    if !r.0.is_empty() {return Err("trailing AGC3 data");}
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
    Ok((rev,window,count,world))
}

struct Active { revision:u32, window:Window, count:usize, world:World, player:Controller, blocked:bool }

#[derive(Default)]
pub struct EnsembleStage {
    active:Option<Active>,
    prepared:Option<(u32,Window,usize,World)>,
    rollback:Option<(u32,Option<Active>)>,
    high:u32,
}

impl EnsembleStage {
    pub fn prepare(&mut self, raw:&[u8])->Result<()> {
        if self.rollback.is_some() {return Err("must seal or roll back previous commit");}
        let (rev,w,n,world)=stage_bytes(raw)?;
        if rev<=self.high {return Err("stale successor revision");}
        self.player_for(w,&world)?;
        self.high=rev;
        self.prepared=Some((rev,w,n,world));
        Ok(())
    }

    fn player_for(&self, w:Window, world:&World)->Result<Controller> {
        if let Some(old)=&self.active {
            if old.window.entry!=w.entry || !old.window.contains_pose(old.player.position()) || !w.contains_pose(old.player.position()) || !world.successor_pose_clear(&old.player) ||
                (old.player.grounded() && old.player.contact_material(world)!=old.player.contact_material(&old.world))
            {
                return Err("current player would intersect or lose its supporting material");
            }
            return Ok(old.player.clone());
        }
        let (initial,anchor)=anchor(w.entry)?;
        if w.west!=initial {return Err("wrong window for initial spawn selection");}
        let p=Controller::spawn_successor_near(world,anchor).ok_or("no bounded source spawn")?;
        if !w.contains_pose(p.position()) || !p.grounded() || p.contact_material(world)!=1 {return Err("spawn not supported by original terrain");}
        Ok(p)
    }

    pub fn validate(&self, revision:u32)->Result<()> {
        let (rev,w,_,world)=self.prepared.as_ref().ok_or("no prepared successor stage")?;
        if *rev!=revision || self.rollback.is_some() {return Err("successor stage revision mismatch");}
        self.player_for(*w,world)?;
        Ok(())
    }

    pub fn commit(&mut self, revision:u32)->Result<()> {
        self.validate(revision)?;
        let (_,w,count,world)=self.prepared.take().ok_or("no prepared successor stage")?;
        let player=self.player_for(w,&world)?;
        let old=self.active.replace(Active{revision,window:w,count,world,player,blocked:false});
        self.rollback=Some((revision,old));
        Ok(())
    }

    pub fn abort(&mut self,rev:u32)->Result<()> {
        if self.prepared.as_ref().map(|p|p.0)!=Some(rev) {
            return Err("wrong prepared revision");
        }
        self.prepared=None; Ok(())
    }

    pub fn rollback(&mut self,rev:u32)->Result<()> {
        if self.rollback.as_ref().map(|p|p.0)!=Some(rev) {return Err("wrong rollback revision");}
        self.active=self.rollback.take().expect("checked rollback").1;
        Ok(())
    }

    pub fn seal(&mut self,rev:u32)->Result<()> {
        if self.rollback.as_ref().map(|p|p.0)!=Some(rev) {return Err("wrong seal revision");}
        self.rollback=None; Ok(())
    }

    pub fn advance(&mut self,ns:u64,x:f64,z:f64,flags:u32)->Result<()> {
        if self.rollback.is_some() || !x.is_finite() || !z.is_finite() ||
            x.abs()>1. || z.abs()>1. || flags&!15!=0 {
            return Err("unsealed stage or invalid movement input");
        }
        let a=self.active.as_mut().ok_or("no active successor stage")?;
        let mut next=a.player.clone();
        let initial_recoveries=next.recovery_count();
        let mut valid=true;
        let ok=next.advance_observed(&a.world,ns,Input{
            x,z,sprint:flags&1!=0,crouch:flags&2!=0,jump:flags&4!=0,climb:0.,
        },flags&8==0,|p| { valid &= a.window.contains_pose(p.position()); });
        if !ok || !valid || next.recovery_count()!=initial_recoveries {
            a.blocked=true;
        } else {
            a.player=next;
            a.blocked=false;
        }
        Ok(())
    }

    pub fn read(&self,field:u32)->f64 {
        // Nothing provisional becomes observable before paired seal.
        let visible=match &self.rollback {Some((_,old))=>old.as_ref(),None=>self.active.as_ref()};
        let Some(a)=visible else {return if field==8 {0.} else {f64::NAN};};
        let V(x,y,z)=a.player.position();
        match field {
            0=>x,1=>y,2=>z,3=>u8::from(a.player.grounded()).into(),4=>a.revision.into(),
            5=>a.player.ticks() as f64,6=>a.player.recovery_count() as f64,
            7=>u8::from(a.blocked).into(),8=>1.,9=>a.window.west as f64,10=>a.count as f64,11=>a.window.entry.into(),_=>f64::NAN,
        }
    }
}
