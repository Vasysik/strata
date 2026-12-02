//! ELV2 fixed East proposed house, original terrain and paired shared body.
mod exact;
use exact::{Result,source_world};
use strata_a07_controller::{Controller,Input,V,World};

pub const MAX_PACKET:usize=2*1024*1024;
const INITIAL:[V;2]=[V(573.25,750.64,329.05),V(590.75,750.76,329.05)];

fn inside(V(x,_,z):V)->bool{
    (562.65..=599.65).contains(&x)&&(324.0..=350.65).contains(&z)
}

fn decode(raw:&[u8])->Result<(u32,u32,u32,World)>{
    if raw.len()>MAX_PACKET||raw.get(..4)!=Some(b"ELV2"){return Err("wrong bounded ELV2 packet");}
    fn u32_at(bytes:&[u8])->Result<u32>{
        Ok(u32::from_le_bytes(bytes.get(..4).ok_or("truncated ELV2 prefix")?.try_into()
            .map_err(|_|"truncated ELV2 u32")?))
    }
    let revision=u32_at(&raw[4..])?;
    if revision==0{return Err("zero ELV2 revision");}
    let entry=u32_at(&raw[8..])?;
    let variant=u32_at(&raw[12..])?;
    if entry>1||variant>2{return Err("wrong immutable East entry or leaf state");}
    let mut remaining=&raw[16..];
    let mut blob=|limit|->Result<&[u8]>{
        let len=u32_at(remaining)? as usize;
        if len==0||len>limit{return Err("invalid ELV2 record size");}
        let tail=&remaining[4..];
        let field=tail.get(..len).ok_or("truncated ELV2 record bytes")?;
        remaining=&tail[len..];Ok(field)
    };
    let m=blob(160)?;
    let tile=blob(1057)?;
    let reserve=blob(2857)?;let overlay=blob(1436688)?;
    if !remaining.is_empty(){return Err("trailing ELV2 bytes");}
    Ok((revision,entry,variant,source_world(m,tile,reserve,overlay,variant)?))
}

struct Active {revision:u32,entry:u32,variant:u32,world:World,player:Controller,blocked:bool}
#[derive(Default)]
pub struct EastStage{
    active:Option<Active>,
    prepared:Option<(u32,u32,u32,World)>,
    rollback:Option<(u32,Option<Active>)>,
    high:u32,
}
impl EastStage{
    fn player_for(&self,world:&World,entry:u32)->Result<Controller>{
        if let Some(old)=&self.active{
            if !inside(old.player.position())||!world.successor_pose_clear(&old.player)
                || (old.player.grounded()&&old.player.contact_material(world)!=old.player.contact_material(&old.world)){
                return Err("active ELV2 pose would collide or lose actual support");
            }
            return Ok(old.player.clone());
        }
        let init=INITIAL[entry as usize];
        let player=Controller::spawn_successor_near(world,init).ok_or("no actual bounded ELV2 street spawn")?;
        let V(x,y,z)=player.position();
        if !inside(player.position())||!player.grounded()||player.contact_material(world)!=1||
            (x-init.0).hypot(z-init.2)>0.09||(y-init.1).abs()>0.35{
            return Err("ELV2 spawn not grounded at original natural street");
        }
        Ok(player)
    }
    pub fn prepare(&mut self,bytes:&[u8])->Result<()>{
        if self.rollback.is_some(){return Err("previous publication must seal or roll back");}
        let (revision,entry,variant,world)=decode(bytes)?;
        if revision<=self.high{return Err("stale ELV2 revision");}
        if self.active.as_ref().is_some_and(|a|a.entry!=entry||a.variant!=variant){return Err("immutable East entry or front state mismatch");}
        self.player_for(&world,entry)?;
        self.high=revision;
        self.prepared=Some((revision,entry,variant,world));
        Ok(())
    }
    pub fn validate(&self,r:u32)->Result<()>{
        let (rev,entry,variant,world)=self.prepared.as_ref().ok_or("no prepared ELV2 stage")?;
        if *rev!=r||self.rollback.is_some()||self.active.as_ref().is_some_and(|a|a.entry!=*entry||a.variant!=*variant){return Err("wrong ELV2 validation revision");}
        self.player_for(world,*entry)?;
        Ok(())
    }
    pub fn commit(&mut self,revision:u32)->Result<()>{
        self.validate(revision)?;
        let (_,entry,variant,world)=self.prepared.take().ok_or("no prepared ELV2 stage")?;
        let player=self.player_for(&world,entry)?;
        let blocked=self.active.as_ref().is_some_and(|a|a.blocked);
        let old=self.active.replace(Active{revision,entry,variant,world,player,blocked});
        self.rollback=Some((revision,old));
        Ok(())
    }
    pub fn abort(&mut self,revision:u32)->Result<()>{
        if self.prepared.as_ref().map(|x|x.0)!=Some(revision){return Err("wrong ELV2 abort revision");}
        self.prepared=None;Ok(())
    }
    pub fn rollback(&mut self,revision:u32)->Result<()>{
        if self.rollback.as_ref().map(|x|x.0)!=Some(revision){return Err("wrong ELV2 rollback revision");}
        self.active=self.rollback.take().ok_or("ELV2 no rollback")?.1;Ok(())
    }
    pub fn seal(&mut self,revision:u32)->Result<()>{
        if self.rollback.as_ref().map(|x|x.0)!=Some(revision){return Err("wrong ELV2 seal revision");}
        self.rollback=None;Ok(())
    }
    pub fn advance(&mut self,ns:u64,x:f64,z:f64,flags:u32)->Result<()>{
        if self.rollback.is_some()||!x.is_finite()||!z.is_finite()||x.abs()>1.||z.abs()>1.||flags&!15!=0||ns>250_000_000{
            return Err("unsealed ELV2 stage or invalid input");
        }
        let a=self.active.as_mut().ok_or("no active ELV2 stage")?;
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
        let Some(a)=visible else{return if k==8 {0.}else{f64::NAN};};
        let V(x,y,z)=a.player.position();
        match k{
            0=>x,1=>y,2=>z,3=>u8::from(a.player.grounded()).into(),4=>a.revision.into(),
            5=>a.player.ticks() as f64,6=>a.player.recovery_count() as f64,
            7=>u8::from(a.blocked).into(),8=>1.,9=>5.,10=>1307.,11=>3.,12=>a.variant.into(),13=>a.entry.into(),
            14=>a.player.contact_material(&a.world).into(),15=>u8::from(a.variant!=1).into(),16=>u8::from(a.variant!=2).into(),_=>f64::NAN,
        }
    }
}

#[cfg(target_arch="wasm32")]
mod wasm;
