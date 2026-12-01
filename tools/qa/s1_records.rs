//! QA verifier: decode producer records with A01's canonical implementation.
use std::{collections::BTreeMap,env,fs,path::Path};
use strata_core::{hex,Manifest,commitment};
use strata_world::records::{BuildingPlan,GradeOverlay,HistoryGraph,ParcelPlan,TerrainTile,visual_seed};
fn main(){
    let a:Vec<_>=env::args().skip(1).collect();
    let m=Manifest::decode(&fs::read(&a[1]).unwrap()).unwrap();
    let dir=Path::new(&a[2]);let p=ParcelPlan::decode(&fs::read(dir.join("selected-parcel.bin")).unwrap(),&m).unwrap();
    if a[0]=="building"{
        let b=BuildingPlan::decode(&fs::read(Path::new(&a[3]).join("building.c1")).unwrap(),&m).unwrap();
        assert_eq!(b.parcel,p.id);assert_eq!(b.history,p.history);assert_eq!(b.typology,1);assert_eq!(b.floors,9);
        let hash=hex(&b.hash(&m).unwrap());
        println!("building\t{hash}");
        println!("visual_seed\t{}",visual_seed(&m,b.id,2,0));
        return
    }
    assert_eq!(fs::read(dir.join("manifest.bin")).unwrap(),m.encode());
    println!("selected-parcel.bin\t{}",hex(&p.hash(&m).unwrap()));
    let mut histories=0;let mut found=false;let mut tiles=BTreeMap::new();
    for file in fs::read_dir(dir).unwrap(){
        let path=file.unwrap().path();let name=path.file_name().unwrap().to_str().unwrap();
        if !name.ends_with(".bin"){continue}
        let bytes=fs::read(&path).unwrap();
        let hash=if name.starts_with("history-"){
            let g=HistoryGraph::decode(&bytes,&m).unwrap();
            found|=g.events.iter().any(|e|e.id==p.history);histories+=1;
            g.hash(&m).unwrap()
        }else if name.starts_with("grade-"){
            let g=GradeOverlay::decode_body(&bytes,&m).unwrap();assert_eq!(g.encode_body(&m).unwrap(),bytes);
            commitment(&bytes)
        }else if name.starts_with("tile-"){
            let t=TerrainTile::decode(&bytes,&m).unwrap();assert_eq!(t.heights.len(),121);
            let hash=t.hash(&m).unwrap();assert!(tiles.insert((t.chunk.cx,t.chunk.cz,t.layer),t).is_none());hash
        }else{continue};
        println!("{name}\t{}",hex(&hash));
    }
    assert_eq!(histories,2);assert!(found);assert!(!tiles.is_empty());
    for (&(x,z,layer),t) in &tiles{
        assert!(tiles.contains_key(&(x,z,1-layer)));
        if let Some(r)=tiles.get(&(x+1,z,layer)){for row in 0..11{assert_eq!(t.heights[row*11+10],r.heights[row*11]);}}
        if let Some(r)=tiles.get(&(x,z+1,layer)){for col in 0..11{assert_eq!(t.heights[110+col],r.heights[col]);}}
    }
}
