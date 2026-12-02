//! Exact source-pinned local DEV pilot, not a streaming/public protocol.
use crate::{decode, parse_hex, Result, SourcePin};
use std::collections::{BTreeMap, BTreeSet};
use strata_a07_controller::{
    c1::{Frame, Id, TerrainTile}, successor_prism::VerifiedRationalVerticalPrism,
    Controller, Input, World, V,
};
use strata_core::{commitment, Manifest};
use strata_world::records::TerrainTile as C1Terrain;

pub const MAX_PACKET: usize = 2 * 1024 * 1024;
const CONTEXT: &str = "93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0";
const ARCHIVE: &str = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17";
const ASSIGN: &str = "941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63";
const NATURE: &str = "8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7";
const MANIFEST: &str = "f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1";
const SOURCE_WORLD: &str = "c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f";
const SPAWN: [i64; 3] = [-101250,76800,48750];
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
const PARCELS: [(&str,&str);2] = [
    ("c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9",
     "439e2d8af94efede1c7887132dfabdaea9949081a260382e22e11a23724afd7b"),
    ("2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb",
     "cb1086091b364c2631a408b972b55ca63393361e00f16eadab729d26f583231e"),
];

struct Reader<'a>(&'a [u8]);
impl<'a> Reader<'a> {
    fn take(&mut self, n:usize) -> Result<&'a [u8]> {
        if n>self.0.len() { return Err("truncated AGS1"); }
        let (head,rest)=self.0.split_at(n); self.0=rest; Ok(head)
    }
    fn fixed<const N:usize>(&mut self) -> Result<[u8;N]> {
        self.take(N)?.try_into().map_err(|_| "truncated AGS1")
    }
    fn u32(&mut self) -> Result<u32> { Ok(u32::from_le_bytes(self.fixed()?)) }
    fn i64(&mut self) -> Result<i64> { Ok(i64::from_le_bytes(self.fixed()?)) }
    fn blob(&mut self, max:usize) -> Result<&'a [u8]> {
        let n=self.u32()? as usize;
        if n==0 || n>max { return Err("AGS1 input size"); }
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

fn covered(V(x,_,z):V)->bool {
    // All eight source cells are contiguous. Keep a full player margin.
    (-1099.65..=-700.35).contains(&x) && (400.35..=599.65).contains(&z)
}

fn stage_bytes(raw:&[u8])->Result<(u32,World)> {
    if raw.len()>MAX_PACKET {return Err("AGS1 packet size");}
    let mut r=Reader(raw);
    let context=parse_hex(CONTEXT)?;
    if r.fixed::<4>()? != *b"AGS1" || r.fixed::<32>()? != context {
        return Err("wrong local pilot or successor context");
    }
    let rev=r.u32()?;
    if rev==0 || [r.i64()?,r.i64()?,r.i64()?] != SPAWN {return Err("revision or anchor mismatch");}
    let manifest_raw=r.blob(160)?;
    if manifest_raw.len()!=160 || commitment(manifest_raw)!=parse_hex(MANIFEST)? {
        return Err("unmatched C1 carrier manifest");
    }
    let manifest=Manifest::decode(manifest_raw).map_err(|_|"C1 manifest decode")?;
    if manifest.world_id().bytes()!=parse_hex(SOURCE_WORLD)? || manifest.genesis().final_epoch!=6 {
        return Err("wrong C1 terrain world or epoch");
    }
    if r.u32()? != 8 {return Err("pilot requires complete eight tiles");}
    let mut tiles=BTreeMap::new();
    for _ in 0..8 {
        let bytes=r.blob(1057)?;
        if bytes.len()!=1057 {return Err("wrong C1 terrain length");}
        let tile=C1Terrain::decode(bytes,&manifest).map_err(|_|"C1 tile decode")?;
        let key=[tile.chunk.cx,tile.chunk.cz];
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
    if r.u32()?!=2 {return Err("pilot requires both exact source parcels");}
    let mut seen=BTreeSet::<Id>::new();
    let mut decisions=BTreeSet::new();
    let mut prisms=vec![];
    for _ in 0..2 {
        let bytes=r.blob(512*1024)?;
        let digest=commitment(bytes);
        let (parcel,_) = PARCELS.iter().find(|(_,sha)|parse_hex(sha).ok()==Some(digest))
            .ok_or("unmatched pilot source parcel")?;
        let parcel=parse_hex(parcel)?;
        if !seen.insert(parcel) {return Err("duplicate pilot source parcel");}
        let pin=SourcePin{
            context,archive_sha256:parse_hex(ARCHIVE)?,assignments_sha256:parse_hex(ASSIGN)?,
            parcel,nature_sha256:parse_hex(NATURE)?,raw_sha256:digest,
        };
        let observed=decode(bytes,&pin)?;
        if !decisions.insert(observed.decision) {return Err("duplicate pilot decision");}
        prisms.extend(observed.solids);
    }
    if !r.0.is_empty() {return Err("trailing AGS1 data");}
    if prisms.iter().flat_map(|p|p.corners_xz_numerator_cm).any(|[x,z]| {
        !(-110_000_000_000..=-70_000_000_000).contains(&x) ||
        !(40_000_000_000..=60_000_000_000).contains(&z)
    }) {return Err("prism outside source terrain coverage");}
    let tiles:Vec<_>=tiles.into_values().collect();
    let world=World::from_verified_successor_terrain(FRAME,&tiles)
        .map_err(|_|"terrain geometry cannot be staged")?
        .with_verified_rational_vertical_prisms(FRAME,context,&decisions,&prisms)
        .map_err(|_|"oriented convex geometry cannot be staged")?;
    for (i,p) in prisms.iter().enumerate() {
        if prisms[i+1..].iter().any(|q|shares_volume(p,q)) {
            return Err("overlapping source prism volumes");
        }
    }
    Ok((rev,world))
}

struct Active { revision:u32, world:World, player:Controller, blocked:bool }

#[derive(Default)]
pub struct PilotStage {
    active:Option<Active>,
    prepared:Option<(u32,World)>,
    rollback:Option<(u32,Option<Active>)>,
    high:u32,
}

impl PilotStage {
    pub fn prepare(&mut self, raw:&[u8])->Result<()> {
        if self.rollback.is_some() {return Err("must seal or roll back previous commit");}
        let (rev,world)=stage_bytes(raw)?;
        if rev<=self.high {return Err("stale successor revision");}
        self.player_for(&world)?;
        self.high=rev;
        self.prepared=Some((rev,world));
        Ok(())
    }

    fn player_for(&self, world:&World)->Result<Controller> {
        if let Some(old)=&self.active {
            if !covered(old.player.position()) || !world.successor_pose_clear(&old.player) ||
                (old.player.grounded() && old.player.contact_material(world)!=old.player.contact_material(&old.world))
            {
                return Err("current player would intersect or lose its supporting material");
            }
            return Ok(old.player.clone());
        }
        let anchor=FRAME.local(SPAWN,[0;3]).map_err(|_|"pilot anchor outside frame")?;
        let p=Controller::spawn_successor_near(world,anchor).ok_or("no bounded source spawn")?;
        if !covered(p.position()) || !p.grounded() {return Err("spawn not supported by source");}
        Ok(p)
    }

    pub fn validate(&self, revision:u32)->Result<()> {
        let (rev,world)=self.prepared.as_ref().ok_or("no prepared successor stage")?;
        if *rev!=revision || self.rollback.is_some() {return Err("successor stage revision mismatch");}
        self.player_for(world)?;
        Ok(())
    }

    pub fn commit(&mut self, revision:u32)->Result<()> {
        self.validate(revision)?;
        let (_,world)=self.prepared.take().ok_or("no prepared successor stage")?;
        let player=self.player_for(&world)?;
        let old=self.active.replace(Active{revision,world,player,blocked:false});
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
        },flags&8==0,|p| { valid &= covered(p.position()); });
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
            7=>u8::from(a.blocked).into(),8=>1.,_=>f64::NAN,
        }
    }
}
