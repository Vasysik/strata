"""Generate a typed native probe from the exact real A05 scene DTO, not fixture data."""
import json,re,sys
from pathlib import Path
scene,catalog,out=map(Path,sys.argv[1:])
s=json.loads(scene.read_text())
r=json.loads(catalog.read_text())
world="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
assert s["worldId"]==s["plan"]["worldId"]==r["worldId"]==world
assert s["plan"]["sourceHash"]==r["planHash"]
assert len(s["colliders"])==len(s["plan"]["components"])==1196 and len(s["plan"]["portals"])==115 and len(s["tiles"])==4
def ident(h):
    assert re.fullmatch(r"[a-f0-9]{64}",h)
    return "["+",".join(str(x) for x in bytes.fromhex(h))+"]"
def arr(a,n):
    assert len(a)==n and all(type(x) is int for x in a)
    return "["+",".join(map(str,a))+"]"
def boolean(v):
    assert type(v) is bool
    return str(v).lower()
def num(v):
    assert type(v) is int
    return str(v)
def points(a):return "vec!["+",".join(arr(p,3) for p in a)+"]"
parts=["use strata_a07_controller::{c1::{self, Frame, Collider, Portal, TerrainTile},scene::{Component, TileInput, SceneInput}, Controller};","fn main() {"]
parts.append("let origin="+arr(s["origin"],3)+";let spawn="+arr(s["spawn"],3)+";")
parts.append("let frame=Frame{origin,horizontal_limit:"+num(s["horizontalLimit"])+",vertical_limit:"+num(s["verticalLimit"])+"};")
parts.append("let world="+ident(world)+";let plan_hash="+ident(r["planHash"])+";")
parts.append("let components=vec![")
for c in s["plan"]["components"]:
    parts.append("Component{id:"+ident(c["id"])+",material:"+num(c["material"])+",min:"+arr(c["min"],3)+",max:"+arr(c["max"],3)+"},")
parts.append("];let colliders=vec![")
for c in s["colliders"]:
    parts.append("Collider{id:"+ident(c["id"])+",component:"+ident(c["component"])+",source_hash:"+ident(c["sourceHash"])+",origin:"+arr(c["origin"],3)+",shape:"+num(c["shape"])+",min:"+arr(c["min"],3)+",max:"+arr(c["max"],3)+",vertices:"+points(c["vertices"])+"},")
parts.append("];let portals=vec![")
for p in s["plan"]["portals"]:
    parts.append("Portal{id:"+ident(p["id"])+",from:"+ident(p["from"])+",to:"+ident(p["to"])+",min:"+arr(p["min"],3)+",max:"+arr(p["max"],3)+",kind:"+num(p["kind"])+",blocked:"+boolean(p["blocked"])+",waypoints:"+points(p["waypoints"])+"},")
parts.append("];let tiles=vec![")
for t in s["tiles"]:
    h=r["tileHashes"][",".join(map(str,t["chunk"]))]
    assert h==t["sourceHash"]
    parts.append("TileInput{world:"+ident(t["worldId"])+",render_hash:"+ident(h)+",tile:TerrainTile{chunk:"+arr(t["chunk"],2)+",origin:"+arr(t["origin"],3)+",source_hash:"+ident(h)+",step_cm:"+num(t["stepCm"])+",heights:"+arr(t["heights"],121)+",material:"+num(t["material"])+",layer:"+num(t["layer"])+",epoch:"+num(t["epoch"])+"}},")
parts.append("];")
parts.append(r'''
let anchor=frame.local(spawn,[0;3]).expect("actual road anchor valid");
println!("actual anchor local {:?}",anchor);
match c1::world(frame,origin,plan_hash,&colliders,&portals,None) {
    Ok(_)=>println!("actual building colliders+portals: PASS"),
    Err(e)=>println!("actual building colliders+portals: FAIL {:?}",e),
}
for entry in &tiles {
    match c1::world(frame,origin,plan_hash,&colliders,&portals,Some((&entry.tile,entry.render_hash))) {
        Ok(w)=>{
            println!("actual tile {:?}: PASS",entry.tile.chunk);
            if entry.tile.chunk==[spawn[0].div_euclid(10000),spawn[2].div_euclid(10000)] {
                match Controller::spawn(&w,anchor) {
                    Some(c)=>{
                        let p=c.position();
                        let d=((p.0-anchor.0).powi(2)+(p.1-anchor.1).powi(2)+(p.2-anchor.2).powi(2)).sqrt();
                        println!("actual road tile isolated spawn {:?}, displacement_m={:.9}, grounded={}",p,d,c.grounded());
                    }
                    None=>println!("actual road tile isolated spawn NONE"),
                }
            }
        },
        Err(e)=>println!("actual tile {:?}: FAIL {:?}",entry.tile.chunk,e)
    }
}
''')
parts.append("let result=SceneInput{world,render_world:world,frame,spawn,final_epoch:"+num(s["finalEpoch"])+",plan_world:world,plan_hash,render_plan_hash:plan_hash,plan_origin:origin,components,colliders,portals,tiles}.build();")
parts.append('match result { Err(c1::Error::Bounds)=>println!("actual full SceneInput::build reproduced Bounds; diagnostic only"), Err(e)=>panic!("different full-scene error {:?}",e), Ok(_)=>panic!("actual full scene did not reproduce previous failure") }')
parts.append("}")
out.write_text("\n".join(parts)+"\n")
