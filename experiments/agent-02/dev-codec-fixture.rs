// Explicit A01-codec test fixture, never a city producer or release input.
use std::{fs, path::Path};
use strata_core::{hex, Manifest};
use strata_math::Vec3;
use strata_world::{fixture_development, ChunkKey, ObjectKey, Stage};
use strata_world::records::{TerrainTile, MaterialId};
use strata_world::records::development::DevelopmentGeometry;
fn main() {
    let dir = std::env::args().nth(1).unwrap();
    let dir = Path::new(&dir);
    fs::create_dir_all(dir).unwrap();
    let (ctx, plan) = fixture_development::sample();
    let source = Manifest::decode(&ctx.encode()[8..168]).unwrap();
    fs::write(dir.join("context.bin"), ctx.encode()).unwrap();
    fs::write(dir.join("source.bin"), source.encode()).unwrap();
    let mut second = plan.clone();
    second.plan.origin = Vec3 { x: -200, y: 0, z: 1200 };
    second.natural_anchor = Vec3 { x: -150, y: 0, z: 1250 };
    second.plan.parcel = [31;32];
    second.plan.history = [32;32];
    second.source_building = [33;32];
    second.state_event = [34;32];
    second.plan.id = ObjectKey { stage: Stage::Building, parent: second.plan.parcel, anchor: second.natural_anchor, birth_epoch: second.construction_epoch, slot: 0 }.id(ctx.manifest()).unwrap().bytes();
    second.plan.components[0].id = [35;32];
    second.plan.rooms[0].id = [36;32];
    second.plan.portals[0].id = [37;32];
    second.plan.portals[0].to = [36;32];
    println!("context_id={}", hex(&ctx.context_id()));
    println!("source_world={}", hex(&ctx.source_world()));
    for (i,p) in [plan,second].iter().enumerate() {
        let (m,mut c)=fixture_development::geometry(&ctx,p);
        if i==1 {c.id=[38;32];}
        let g=DevelopmentGeometry::new(&ctx,p).unwrap();
        fs::write(dir.join(format!("plan{i}.bin")),p.encode(&ctx).unwrap()).unwrap();
        fs::write(dir.join(format!("mesh{i}.bin")),g.encode_mesh(&m).unwrap()).unwrap();
        fs::write(dir.join(format!("collider{i}.bin")),g.encode_collider(&c).unwrap()).unwrap();
        println!("plan{i}={}",hex(&p.hash(&ctx).unwrap()));
        println!("mesh{i}={}",hex(&g.mesh_hash(&m).unwrap()));
        println!("collider{i}={}",hex(&g.collider_hash(&c).unwrap()));
    }
    for (i,x) in [-1,0].into_iter().enumerate() {
        let tile=TerrainTile { chunk:ChunkKey{cx:x,cz:0}, epoch:source.genesis().final_epoch,layer:0,origin:Vec3{x:x*10000,y:0,z:0},step_cm:1000,heights:vec![0;121],material:MaterialId::Concrete };
        fs::write(dir.join(format!("tile{i}.bin")),tile.encode(&source).unwrap()).unwrap();
        println!("tile{i}={}",hex(&tile.hash(&source).unwrap()));
    }
}
