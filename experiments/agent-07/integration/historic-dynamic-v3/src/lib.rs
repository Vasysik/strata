//! HEN3 fixed DEV historic entrance stage: exact geometry, shared controller, atomic publication.
mod exact;
mod raw;
use raw::Result;
use exact::{source_world,Scene};
use std::sync::Arc;
use strata_a07_controller::{Controller,Input,V,World};

pub const MAX_PACKET:usize=512*1024;
const INITIAL:V=V(-999.9984,768.05,512.49);

fn inside(V(x,_,z):V)->bool{
    (-1099.65..=-900.35).contains(&x)&&(500.35..=599.65).contains(&z)
}

fn decode(raw:&[u8])->Result<(u32,u32,Arc<Scene>)>{
    if raw.len()>MAX_PACKET||raw.get(..4)!=Some(b"HEN3"){return Err("wrong bounded HEN3 packet");}
    fn u32_at(bytes:&[u8])->Result<u32>{
        Ok(u32::from_le_bytes(bytes.get(..4).ok_or("truncated HEN3 prefix")?.try_into()
            .map_err(|_|"truncated HEN3 u32")?))
    }
    let revision=u32_at(&raw[4..])?;
    if revision==0{return Err("zero HEN3 revision");}
    let variant=u32_at(&raw[8..])?;
    if !(1..=2).contains(&variant){return Err("wrong immutable historical leaf state");}
    let mut remaining=&raw[12..];
    let mut blob=|limit|->Result<&[u8]>{
        let len=u32_at(remaining)? as usize;
        if len==0||len>limit{return Err("invalid HEN3 record size");}
        let tail=&remaining[4..];
        let field=tail.get(..len).ok_or("truncated HEN3 record bytes")?;
        remaining=&tail[len..];Ok(field)
    };
    let m=blob(160)?;
    let ts=[blob(1057)?,blob(1057)?];
    let base=blob(300_000)?;let overlay=blob(141320)?;
    if !remaining.is_empty(){return Err("trailing HEN3 bytes");}
    Ok((revision,variant,Arc::new(source_world(m,ts,base,overlay)?)))
}


struct Active{revision:u32,variant:u32,scene:Arc<Scene>,player:Controller,blocked:bool,nonce:u32}
impl Active{fn world(&self)->&World{self.scene.world(self.variant)}}
struct Candidate{revision:u32,variant:u32,scene:Arc<Scene>,nonce:Option<u32>}
#[derive(Default)]
pub struct HistoricStage{
 active:Option<Active>,prepared:Option<Candidate>,rollback:Option<(u32,Option<Active>)>,
 high:u32,high_nonce:u32,error:u32,
}
impl HistoricStage{
 fn eligible(a:&Active)->u32{
  let p=a.player.position();
  if !a.player.grounded()||!a.scene.in_reach(p){return 2;}
  if !a.scene.world(1).successor_pose_clear(&a.player)||!a.scene.world(2).successor_pose_clear(&a.player)
    ||!a.scene.guard.successor_pose_clear(&a.player){return 3;}
  let eye=p+V(0.,if a.player.crouched(){1.12}else{1.63},0.);
  if !a.scene.visible(eye,a.variant){return 6;}
  1
 }
 pub fn prepare(&mut self,raw:&[u8])->Result<()>{
  if self.prepared.is_some()||self.rollback.is_some(){return Err("unresolved historical stage");}
  let (revision,variant,scene)=decode(raw)?;
  if revision<=self.high{return Err("stale historical revision");}
  let c=Candidate{revision,variant,scene,nonce:None};
  self.player_for(&c)?;
  self.high=revision;self.prepared=Some(c);Ok(())
 }
 pub fn door_prepare(&mut self,revision:u32,nonce:u32,variant:u32)->u32{
  let v=self.door_prepare_result(revision,nonce,variant).err().unwrap_or(0);
  self.error=v;v
 }
 pub fn door_error(&self)->u32{self.error}
 fn door_prepare_result(&mut self,revision:u32,nonce:u32,variant:u32)->std::result::Result<(),u32>{
  if self.prepared.is_some()||self.rollback.is_some(){return Err(1);}
  if revision<=self.high||nonce<=self.high_nonce{return Err(4);}
  let a=self.active.as_ref().ok_or(1u32)?;
  if !(1..=2).contains(&variant)||variant==a.variant{return Err(5);}
  match Self::eligible(a){1=>(),v=>return Err(v)}
  let c=Candidate{revision,variant,scene:Arc::clone(&a.scene),nonce:Some(nonce)};
  self.player_for(&c).map_err(|_|3u32)?;
  self.high=revision;self.high_nonce=nonce;self.prepared=Some(c);Ok(())
 }
 fn player_for(&self,c:&Candidate)->Result<Controller>{
  let world=c.scene.world(c.variant);
  if let Some(a)=&self.active{
   if !inside(a.player.position())||!world.successor_pose_clear(&a.player)
      ||(a.player.grounded()&&a.player.contact_material(world)!=a.player.contact_material(a.world())){
    return Err("sealed historic body must keep exact support and clearance");
   }
   if c.nonce.is_some(){
    if c.variant==a.variant||!Arc::ptr_eq(&c.scene,&a.scene)||Self::eligible(a)!=1{
     return Err("historical operator lost real swept clearance");
    }
   }else if c.variant!=a.variant{return Err("near packet cannot change sealed historic leaf");}
   return Ok(a.player.clone());
  }
  if c.nonce.is_some(){return Err("no source-supported historic player");}
  let p=Controller::spawn_successor_near(world,INITIAL).ok_or("no real bounded historic spawn")?;
  let V(x,y,z)=p.position();
  if !inside(p.position())||!p.grounded()||p.contact_material(world)!=1
    ||(x-INITIAL.0).hypot(z-INITIAL.2)>0.09||(y-INITIAL.1).abs()>0.35 {
   return Err("initial body not on original street");
  }
  Ok(p)
 }
 pub fn validate(&self,rev:u32)->Result<()>{
  let c=self.prepared.as_ref().ok_or("no historical candidate")?;
  if c.revision!=rev||self.rollback.is_some(){return Err("invalid historical candidate revision");}
  self.player_for(c)?;Ok(())
 }
 pub fn commit(&mut self,revision:u32)->Result<()>{
  self.validate(revision)?;
  let c=self.prepared.take().ok_or("no historical candidate")?;
  let player=self.player_for(&c)?;
  let nonce=c.nonce.or_else(||self.active.as_ref().map(|a|a.nonce)).unwrap_or(0);
  let blocked=self.active.as_ref().is_some_and(|a|a.blocked);
  let old=self.active.replace(Active{revision,variant:c.variant,scene:c.scene,player,blocked,nonce});
  self.rollback=Some((revision,old));Ok(())
 }
 pub fn abort(&mut self,rev:u32)->Result<()>{
  if self.prepared.as_ref().map(|x|x.revision)!=Some(rev){return Err("invalid historical abort");}
  self.prepared=None;Ok(())
 }
 pub fn rollback(&mut self,rev:u32)->Result<()>{
  if self.rollback.as_ref().map(|x|x.0)!=Some(rev){return Err("invalid historical rollback");}
  self.active=self.rollback.take().ok_or("no historical rollback")?.1;Ok(())
 }
 pub fn seal(&mut self,rev:u32)->Result<()>{
  if self.rollback.as_ref().map(|x|x.0)!=Some(rev){return Err("invalid historical seal");}
  self.rollback=None;Ok(())
 }
 pub fn advance(&mut self,ns:u64,x:f64,z:f64,flags:u32)->Result<()>{
  if self.rollback.is_some()||self.prepared.as_ref().is_some_and(|c|c.nonce.is_some())||
    !x.is_finite()||!z.is_finite()||x.abs()>1.||z.abs()>1.||flags&!15!=0||ns>250_000_000{
    return Err("paused, unsealed, or invalid historical input");
  }
  let a=self.active.as_mut().ok_or("no active historical body")?;
  let mut p=a.player.clone();let recovered=p.recovery_count();
  let mut safe=true;
  let ok=p.advance_observed(a.world(),ns,Input{x,z,sprint:flags&1!=0,crouch:flags&2!=0,
      jump:flags&4!=0,climb:0.},flags&8==0,|p|safe&=inside(p.position()));
  if !ok||!safe||p.recovery_count()!=recovered{a.blocked=true;}
  else{a.player=p;a.blocked=false;}
  Ok(())
 }
 pub fn read(&self,k:u32)->f64{
  let visible=match &self.rollback{Some((_,old))=>old.as_ref(),None=>self.active.as_ref()};
  let Some(a)=visible else{return if matches!(k,8|12|17|18) {0.}else{f64::NAN};};
  let V(x,y,z)=a.player.position();let V(cx,cy,cz)=a.scene.centers[(a.variant-1) as usize];
  match k{
   0=>x,1=>y,2=>z,3=>u8::from(a.player.grounded()).into(),4=>a.revision.into(),
   5=>a.player.ticks() as f64,6=>a.player.recovery_count() as f64,7=>u8::from(a.blocked).into(),
   8=>1.,9=>-10.,10=>253.,11=>5.,12=>a.variant.into(),13=>2.,14=>125.,15=>16.,
   16=>a.player.contact_material(a.world()).into(),17=>a.nonce.into(),
   18=>if self.prepared.is_some()||self.rollback.is_some(){0.}else{Self::eligible(a).into()},
   19=>cx,20=>cy,21=>cz,22=>u8::from(a.player.crouched()).into(),_=>f64::NAN,
  }
 }
}
#[cfg(target_arch="wasm32")]
mod wasm;
