use std::{env,fs};
use strata_core::Manifest;
use strata_world::records::{ParcelPlan,TerrainRequest,TerrainQuery};
use strata_a03_c1::{basin,produce_query};
fn main(){
 let a:Vec<_>=env::args().skip(1).collect();
 let m=Manifest::decode(&fs::read(&a[0]).unwrap()).unwrap();
 let p=ParcelPlan::decode(&fs::read(&a[1]).unwrap(),&m).unwrap();
 let x=(p.footprint.min.x+p.footprint.max.x)/2;
 let z=(p.footprint.min.z+p.footprint.max.z)/2;
 let b=basin(&m).unwrap();
 let q=produce_query(&m,&b,TerrainRequest{x,z,epoch:m.genesis().final_epoch,layer:0},None).unwrap();
 let bytes=q.encode(&m).unwrap();
 assert_eq!(TerrainQuery::decode(&bytes,&m).unwrap(),q);
 fs::write(&a[2],bytes).unwrap();
}
