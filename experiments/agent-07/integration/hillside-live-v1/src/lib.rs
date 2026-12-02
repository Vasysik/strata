//! HCL1 fixed DEV hillside stage: exact geometry, shared controller, atomic publication.
mod exact;
use exact::{Result, pin, source_world, TILES};
use strata_core::commitment;
use strata_a07_controller::{Controller,Input,V,World};

pub const MAX_PACKET:usize=256*1024;
const INITIAL:V=V(-875.0,768.395,512.5);

fn inside(V(x,_,z):V)->bool{
    (-899.65..=-800.35).contains(&x)&&(500.35..=599.65).contains(&z)
}

fn decode(raw:&[u8])->Result<(u32,World)>{
    if raw.len()>MAX_PACKET||raw.get(..4)!=Some(b"HCL1"){return Err("wrong bounded HCL1 packet");}
    fn u32_at(bytes:&[u8])->Result<u32>{
        Ok(u32::from_le_bytes(bytes.get(..4).ok_or("truncated HCL1 prefix")?.try_into()
            .map_err(|_|"truncated HCL1 u32")?))
    }
    let revision=u32_at(&raw[4..])?;
    if revision==0{return Err("zero HCL1 revision");}
    let mut remaining=&raw[8..];
    let mut blob=|limit|->Result<&[u8]>{
        let len=u32_at(remaining)? as usize;
        if len==0||len>limit{return Err("invalid HCL1 record size");}
        let tail=&remaining[4..];
        let field=tail.get(..len).ok_or("truncated HCL1 record bytes")?;
        remaining=&tail[len..];Ok(field)
    };
    let m=blob(160)?;
    let ts=[blob(1057)?,blob(1057)?,blob(1057)?,blob(1057)?];
    for (record,(_,digest,_)) in ts.iter().zip(TILES){
        if commitment(record)!=pin(digest)?{return Err("wrong ordered HCL1 original C1 record");}
    }
    let cut=blob(19665)?;let lower=blob(27031)?;let upper=blob(56350)?;
    if !remaining.is_empty(){return Err("trailing HCL1 bytes");}
    Ok((revision,source_world(m,ts,cut,lower,upper)?))
}

struct Active {revision:u32,world:World,player:Controller,blocked:bool}
#[derive(Default)]
pub struct HillsideStage{
    active:Option<Active>,
    prepared:Option<(u32,World)>,
    rollback:Option<(u32,Option<Active>)>,
    high:u32,
}
impl HillsideStage{
    fn player_for(&self,world:&World)->Result<Controller>{
        if let Some(old)=&self.active{
            if !inside(old.player.position())||!world.successor_pose_clear(&old.player)
                || (old.player.grounded()&&old.player.contact_material(world)!=old.player.contact_material(&old.world)){
                return Err("active HCL1 pose would collide or lose actual support");
            }
            return Ok(old.player.clone());
        }
        let player=Controller::spawn_successor_near(world,INITIAL).ok_or("no actual bounded HCL1 street spawn")?;
        let V(x,y,z)=player.position();
        if !inside(player.position())||!player.grounded()||player.contact_material(world)!=1||
            (x-INITIAL.0).hypot(z-INITIAL.2)>0.09||(y-INITIAL.1).abs()>0.35{
            return Err("HCL1 spawn not grounded at original natural street");
        }
        Ok(player)
    }
    pub fn prepare(&mut self,bytes:&[u8])->Result<()>{
        if self.rollback.is_some(){return Err("previous publication must seal or roll back");}
        let (revision,world)=decode(bytes)?;
        if revision<=self.high{return Err("stale HCL1 revision");}
        self.player_for(&world)?;
        self.high=revision;
        self.prepared=Some((revision,world));
        Ok(())
    }
    pub fn validate(&self,r:u32)->Result<()>{
        let (rev,world)=self.prepared.as_ref().ok_or("no prepared HCL1 stage")?;
        if *rev!=r||self.rollback.is_some(){return Err("wrong HCL1 validation revision");}
        self.player_for(world)?;
        Ok(())
    }
    pub fn commit(&mut self,revision:u32)->Result<()>{
        self.validate(revision)?;
        let (_,world)=self.prepared.take().ok_or("no prepared HCL1 stage")?;
        let player=self.player_for(&world)?;
        let blocked=self.active.as_ref().is_some_and(|a|a.blocked);
        let old=self.active.replace(Active{revision,world,player,blocked});
        self.rollback=Some((revision,old));
        Ok(())
    }
    pub fn abort(&mut self,revision:u32)->Result<()>{
        if self.prepared.as_ref().map(|x|x.0)!=Some(revision){return Err("wrong HCL1 abort revision");}
        self.prepared=None;Ok(())
    }
    pub fn rollback(&mut self,revision:u32)->Result<()>{
        if self.rollback.as_ref().map(|x|x.0)!=Some(revision){return Err("wrong HCL1 rollback revision");}
        self.active=self.rollback.take().ok_or("HCL1 no rollback")?.1;Ok(())
    }
    pub fn seal(&mut self,revision:u32)->Result<()>{
        if self.rollback.as_ref().map(|x|x.0)!=Some(revision){return Err("wrong HCL1 seal revision");}
        self.rollback=None;Ok(())
    }
    pub fn advance(&mut self,ns:u64,x:f64,z:f64,flags:u32)->Result<()>{
        if self.rollback.is_some()||!x.is_finite()||!z.is_finite()||x.abs()>1.||z.abs()>1.||flags&!15!=0{
            return Err("unsealed HCL1 stage or invalid input");
        }
        let a=self.active.as_mut().ok_or("no active HCL1 stage")?;
        let mut next=a.player.clone();
        let recoveries=next.recovery_count();
        let mut safe=true;
        let ok=next.advance_observed(&a.world,ns,Input{
            x,z,sprint:flags&1!=0,crouch:flags&2!=0,jump:flags&4!=0,climb:0.,
        },flags&8==0,|p|{safe&=inside(p.position());});
        if !ok||!safe||next.recovery_count()!=recoveries{a.blocked=true;}
        else{a.player=next;a.blocked=false;}
        Ok(())
    }
    pub fn read(&self,k:u32)->f64{
        let visible=match &self.rollback{Some((_,old))=>old.as_ref(),None=>self.active.as_ref()};
        let Some(a)=visible else{return if k==8||k==12 {0.}else{f64::NAN};};
        let V(x,y,z)=a.player.position();
        match k{
            0=>x,1=>y,2=>z,3=>u8::from(a.player.grounded()).into(),4=>a.revision.into(),
            5=>a.player.ticks() as f64,6=>a.player.recovery_count() as f64,
            7=>u8::from(a.blocked).into(),8=>1.,9=>-9.,10=>94.,11=>5.,12=>1.,13=>230.,
            14=>28.,15=>14.,16=>0.,17=>a.player.contact_material(&a.world).into(),_=>f64::NAN,
        }
    }
}

#[cfg(target_arch="wasm32")]
mod wasm;
