//! QA exercises producer A03 with A01 sampler and exactly the staged manifest.
use std::{cell::RefCell,collections::BTreeMap,env,fs,path::Path};
use strata_core::{hex,Manifest};
use strata_math::Vec3;
use strata_world::{ChunkKey,ObjectKey,Stage,records::{TerrainTile,MaterialId}};
use strata_a03_terrain::{STEP_CM,c1::{BasinTerrain,WorldContext,TerrainTile as ProducerTile}};
fn main() {
    let a:Vec<_>=env::args().skip(1).collect();
    let m=Manifest::decode(&fs::read(&a[0]).unwrap()).unwrap();
    let g=m.genesis();let id=m.world_id().bytes();
    let cache=RefCell::new(BTreeMap::new());
    let basin=BasinTerrain::s1_with(WorldContext{id,horizontal_limit:g.l,vertical_limit:g.v,final_epoch:g.final_epoch},|x,z,scale,slot|{
        let key=(x,z,scale,slot);
        if let Some(v)=cache.borrow().get(&key).copied(){return v}
        let anchor=Vec3{x:x*scale*STEP_CM,y:0,z:z*scale*STEP_CM};
        let v=ObjectKey{stage:Stage::Geology,parent:[0;32],anchor,birth_epoch:0,slot}.id(&m).and_then(|o|o.bounded(0,2001)).map(|(v,_)|v as i64-1000).unwrap();
        cache.borrow_mut().insert(key,v);v
    }).unwrap();
    let left=basin.tile(id,(-1,1),0,0).unwrap();
    let right=basin.tile(id,(0,1),0,0).unwrap();
    let rr=basin.tile(id,(0,1),0,0).unwrap();
    let ll=basin.tile(id,(-1,1),0,0).unwrap();
    assert_eq!(left,ll);assert_eq!(right,rr);
    assert_eq!(ProducerTile::indices().len(),600);
    for tri in ProducerTile::indices().chunks_exact(3){
        assert!(tri.iter().all(|i|*i<121));
        let p=|i:u32|((i%11) as i32,(i/11) as i32);
        let (a,b,c)=(p(tri[0]),p(tri[1]),p(tri[2]));
        assert!((b.1-a.1)*(c.0-a.0)-(b.0-a.0)*(c.1-a.1)>0);
    }
    for row in 0..11{assert_eq!(left.heights[row*11+10],right.heights[row*11]);}
    assert!(basin.query([0;32],0,10_000,0,0).is_err());
    let mut list=String::from("chunk_x,chunk_z,hash\n");
    for t in [left,right] {
        assert_eq!(t.heights.len(),121);
        let tile=TerrainTile{chunk:ChunkKey{cx:t.chunk.0,cz:t.chunk.1},epoch:t.epoch,layer:t.layer,
            origin:Vec3{x:t.origin.0,y:t.origin.1,z:t.origin.2},step_cm:t.step_cm,heights:t.heights,material:MaterialId::Concrete};
        let bytes=tile.encode(&m).unwrap();assert_eq!(TerrainTile::decode(&bytes,&m).unwrap(),tile);
        fs::write(Path::new(&a[1]).join(format!("natural-{}-{}.bin",tile.chunk.cx,tile.chunk.cz)),bytes).unwrap();
        list+=&format!("{},{},{}\n",tile.chunk.cx,tile.chunk.cz,hex(&tile.hash(&m).unwrap()));
    }
    fs::write(Path::new(&a[1]).join("natural-seam.csv"),list).unwrap();
}
