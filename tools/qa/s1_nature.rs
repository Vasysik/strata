//! QA uses A03's producer adapter and A01 canonical codecs, never a new sampler.
use std::{env,fs,path::Path};
use strata_core::{Manifest,hex};
use strata_world::records::TerrainTile;
use strata_a03_c1::{basin,produce_tile,region_evidence};
fn main(){
 let a:Vec<_>=env::args().skip(1).collect();
 let m=Manifest::decode(&fs::read(&a[0]).unwrap()).unwrap();
 let b=basin(&m).unwrap();
 let left=produce_tile(&m,&b,(-1,1),0,None).unwrap();
 let right=produce_tile(&m,&b,(0,1),0,None).unwrap();
 assert_eq!(left,produce_tile(&m,&b,(-1,1),0,None).unwrap());
 for row in 0..11{assert_eq!(left.tile.heights[row*11+10],right.tile.heights[row*11]);}
 assert_eq!(TerrainTile::indices().len(),600);
 for t in [left,right]{
  assert_eq!(TerrainTile::decode(&t.record,&m).unwrap(),t.tile);
  fs::write(Path::new(&a[1]).join(format!("natural-{}-{}.bin",t.tile.chunk.cx,t.tile.chunk.cz)),t.record).unwrap();
 }
 for rx in [-1,0]{
  let h=region_evidence(&m,&b,rx,0,None,false).unwrap();
  assert_eq!(h,region_evidence(&m,&b,rx,0,None,true).unwrap());
  println!("{rx} {}",hex(&h));
 }
}
