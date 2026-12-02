// A10 GPU staging extension for a fixed, physically paired interior revision.
import {INTERIOR_DOMAIN,interiorSha,interiorVisualInput} from './interior-admission.mjs';
import {exterior} from './render/successor-prism-render.mjs';
const need=(v,m)=>{if(!v)throw Error(m);};
const id=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const raw=b=>new Uint8Array(b.buffer,b.byteOffset,b.byteLength);
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);

// Frame/wall/furnishing batches are emitted by the producer. Only the exact
// selected leaf is added: a closed texture cannot replace an absent prism.
export async function appendFixedInterior({base,token,visualMeshes,materialPage}){
 need(base?.manifest?.domain==='DEV-PRISM-ENSEMBLE-v1'&&base.manifest.canonicalWorld===false&&
      base.verts instanceof Float32Array&&Array.isArray(base.chunks)&&Array.isArray(base.atlas?.pages),
      'Interior starts only from the real noncanonical AGC3 tower scene');
 const admitted=await interiorVisualInput(token,visualMeshes);
 const atlas=await materialPage(admitted.sourceOverlaySha256);
 need(atlas?.albedo instanceof Uint8Array&&atlas.albedo.byteLength===408*204*4&&
      atlas.roughness instanceof Uint8Array&&atlas.roughness.byteLength===408*204&&[0,1,2].includes(atlas.row)&&
      await interiorSha(atlas.albedo)===atlas.albedoSha256&&await interiorSha(atlas.roughness)===atlas.roughnessSha256,
      'Interior material atlas missing or invalid');
 const pages=base.atlas.pages.concat(atlas);need(pages.length<=33,'Interior GPU page budget');
 const geom=[{bytes:admitted.staticMesh,sourceHash:admitted.staticVisualSha256,kind:'successor-interior-static',doorId:null,doorState:null},
  ...admitted.leaves.map(l=>({bytes:l.bytes,sourceHash:l.visualSha256,kind:'successor-interior-leaf',doorId:l.id,doorState:l.state}))];
 const pieces=[base.verts],chunks=base.chunks.slice(),records=[];
 let n=base.verts.length;const hashes=new Set();
 for(const g of geom){
  need(id(g.sourceHash)&&!hashes.has(g.sourceHash),'Interior GPU range must have unique exact source identity');
  hashes.add(g.sourceHash);
  const model=parse(g.bytes);
  const {data,origin,min,max}=exterior(model,{materialId:admitted.materialSlots,maxFaces:g.doorId===null?16000:256});
  const c={kind:g.kind,sourceHash:g.sourceHash,doorId:g.doorId,doorState:g.doorState,interiorRevision:token.revision,
   stageId:token.stageId,sourceOverlaySha256:admitted.sourceOverlaySha256,materialPage:pages.length,
   first:n/7,count:data.length/7,near:true,origin,min,max,slot:chunks.length};
  chunks.push(c);pieces.push(data);n+=data.length;
  records.push({kind:c.kind,stageId:c.stageId,doorId:c.doorId,doorState:c.doorState,sourceHash:c.sourceHash,
   interiorRevision:c.interiorRevision,sourceOverlaySha256:c.sourceOverlaySha256,materialPage:c.materialPage,
   origin:origin.map(String),count:c.count,sha256:await interiorSha(raw(data))});
 }
 need(n*4<=8*1024*1024,'Interior staged GPU budget');
 const verts=new Float32Array(n);let pos=0;for(const p of pieces){verts.set(p,pos);pos+=p.length;}
 return {projection:{...base,verts,chunks,atlas:{...base.atlas,pages},
  manifest:{...base.manifest,interiorDomain:INTERIOR_DOMAIN,interiorStageId:token.stageId,interiorRevision:token.revision},
  sourceHashes:base.sourceHashes.concat(admitted.sourceOverlaySha256)},expectedRecords:records};
}
// This must consume actual A02 buffer readback and never a spec echo.
export function verifyInteriorGpu(actual,expected){
 need(actual?.backend==='WebGL2'&&Array.isArray(actual.batches)&&Array.isArray(expected)&&expected.length>=2,
      'Actual interior GPU readback required');
 const fields=['kind','stageId','doorId','doorState','sourceHash','interiorRevision','sourceOverlaySha256','materialPage','origin','count','sha256'];
 const rows=actual.batches.filter(b=>b.kind==='successor-interior-static'||b.kind==='successor-interior-leaf');
 need(same(rows.map(r=>Object.fromEntries(fields.map(k=>[k,r[k]]))),expected),
      'Actual interior GPU bytes or selected door leaf differ from staged exact state');
 return true;
}
