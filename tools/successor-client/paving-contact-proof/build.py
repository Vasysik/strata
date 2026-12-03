"""Generate an isolated pavement-only proof candidate. Renderer/physics unchanged."""
from pathlib import Path
import hashlib,sys
source,dest=map(Path,sys.argv[1:]);s=source.read_text()
assert hashlib.sha256(source.read_bytes()).hexdigest()=='fa37cf4b1f1974dc1cbf5712ddbae7cccba2359ffd9581b05b58761a5a58ced4'
def rep(a,b):
 global s
 assert s.count(a)==1,a;s=s.replace(a,b)
rep('function actualTerrain(ground,cut,tile){','''// Cache only a numerical contact witness, not admission, faces, materials, sources or GPU evidence.
const contactTables=new Map(),tableLimit=12,sampleLimit=2048;
async function actualTerrain(ground,cut,tile,input,spec){''')
rep(' return {origin,triangles,terrainHash:c.sourceHash};',''' // Hash actual range bytes on every call, even when the caller provides the same object/hash label.
 const range=v.subarray(c.first*7,(c.first+c.count)*7);
 GUARD(range.length===c.count*7&&input.manifest instanceof Uint8Array,'Paving witness exact range');
 const id=JSON.stringify([await sha(input.manifest),ground.manifest?.worldId??null,input.west,
  tile.key,tile.x,tile.z,tile.sourceHash,c.kind,c.sourceHash,c.first,c.count,c.origin.map(String),
  await sha(new Uint8Array(range.buffer,range.byteOffset,range.byteLength)),spec.domain,spec.sha]);
 return {id,surface:{origin,triangles,terrainHash:c.sourceHash}};''')
rep('const meshes=[],active=new Map(input.tiles.map(t=>[t.key,t]));','''const meshes=[],active=new Map(input.tiles.map(t=>[t.key,t])),byGroup=new WeakMap(),newTables=new Map();''')
rep('if(!g){g={...actualTerrain(ground,cut,active.get(key)),data:[],maxDeviation:0,min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};groups.set(key,g)}','''if(!g){
    const {id,surface}=await actualTerrain(ground,cut,active.get(key),input,spec);
    g={...surface,data:[],maxDeviation:0,min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};
    const table={old:contactTables.get(id),fresh:new Map()};newTables.set(id,table);byGroup.set(g,table);groups.set(key,g);
   }''')
rep("""    const values=g.triangles.map(r=>yUnder(r,q[0],q[2])).filter(y=>y!==null);
    GUARD(values.length>0,'Paved route triangle has no actual active support');
    const delta=Math.max(...values.map(y=>Math.abs(y-q[1])));""","""    const table=byGroup.get(g),sample=q.join('|');
    let delta=table.fresh.get(sample)??table.old?.get(sample);
    if(delta===undefined){
     const values=g.triangles.map(r=>yUnder(r,q[0],q[2])).filter(y=>y!==null);
     GUARD(values.length>0,'Paved route triangle has no actual active support');
     delta=Math.max(...values.map(y=>Math.abs(y-q[1])));
     if(delta<=.0101&&table.fresh.size+(table.old?.size??0)<sampleLimit)table.fresh.set(sample,delta);
    }""")
rep(' return meshes;',''' // Only complete successful projections publish. Never expose a mutable table to callers.
 for(const [id,t] of newTables){
  if(!t.fresh.size)continue;
  const merged=new Map(t.old);for(const [k,v] of t.fresh)merged.set(k,v);
  contactTables.delete(id);while(contactTables.size>=tableLimit)contactTables.delete(contactTables.keys().next().value);
  contactTables.set(id,merged);
 }
 return meshes;''')
dest.write_text(s)
