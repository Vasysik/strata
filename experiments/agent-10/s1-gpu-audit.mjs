// Presentation acceptance only. A02 owns actual GPU readback; A05 owns independent streams.
const require=(ok,msg)=>{if(!ok)throw Error(msg);};
const key=b=>JSON.stringify([b.kind,b.sourceHash,b.origin,b.count,b.sha256]);
const counts=m=>JSON.stringify(Object.entries(m??{}).sort());
export function checkGpuAudit(a,expected,physics,atlas){
 require(a?.backend==='WebGL2'&&a.worldId===physics.worldId&&Number.isInteger(a.revision)&&a.revision>=0,'Actual WebGL2 audit required');
 require(Array.isArray(expected)&&expected.length>0&&expected.length<=64&&Array.isArray(a.batches)&&a.batches.length===expected.length,'GPU batch count mismatch');
 const byKey=new Map(expected.map(b=>[key(b),b]));
 require(byKey.size===expected.length,'Duplicate expected GPU range');
 for(const b of a.batches){
  const k=key(b),e=byKey.get(k);
  require(e&&counts(b.materials)===counts(e.materials),'GPU/A05 independent batch or material mismatch');
  byKey.delete(k);
 }
 require(!byKey.size&&a.meshBytes===expected.reduce((n,b)=>n+b.count*28,0),'GPU byte/range mismatch');
 require(a.albedoSha256===atlas.albedoSha256&&a.roughnessSha256===atlas.roughnessSha256,'GPU atlas digest mismatch');
 const c=a.sourceCatalog,tiles=Object.fromEntries(physics.tiles.map(t=>[t.chunk.join(','),t.sourceHash]));
 require(c&&c.worldId===physics.worldId&&c.planHash===physics.plan.sourceHash&&c.tileHashes&&Object.keys(tiles).length===physics.tiles.length&&Object.keys(c.tileHashes).length===Object.keys(tiles).length&&Object.keys(tiles).every(k=>c.tileHashes[k]===tiles[k]),'GPU/A07 exact source catalog mismatch');
 return c;
}
