import {unifiedPacket,verifyWestActive} from './west-source-v2.mjs';
import {projectPond} from './west-pond-projection.mjs';
export const SHA='e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b';
export const DATA='e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03';
const need=(v,msg)=>{if(!v)throw Error(msg)};
export function mixedSource(base,pondRaw){
 const pond=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(pondRaw));
 need(pond.mixed_chunks.length===8&&pond.flowing_river_or_culvert_generated===false&&pond.admitted_to_game===false,'AGP1 exact original data only');
 return {async window(w,opts){const input=await base.window(w===-8?-10:w,opts);return w===-8?{...input,pond,pondRaw}:input;},stats:()=>base.stats()};
}
export function pondPacket(body,r,states){
 const orig=unifiedPacket(body,r,states,1),has=!!body.pondRaw;
 const out=has?new Uint8Array(orig.length+4+body.pondRaw.length):orig;
 if(has){out.set(orig);const d=new DataView(out.buffer);d.setBigInt64(104,-8n,true);d.setUint32(orig.length,body.pondRaw.length,true);out.set(body.pondRaw,orig.length+4);}
 out.set([65,71,80,49]);return out;
}
export function verifyActive(read,body,st){
 const w=body.pond?-8:body.west;
 verifyWestActive(read,body.west,st,w,1);
 need(read(26)===(body.pond?8:0)&&read(27)===(body.pond?21:0),'AGP1 authenticated mixed/water receipt mismatch');
}
export async function combinePond(w,base,input,project){
 const dry=input.tiles.filter(t=>t.key==='-10,4'||t.key==='-9,4');
 const extra=await projectPond(w,{pond:input.pond,manifest:input.manifest,tiles:dry},project);
 const pages=[...base.atlas.pages,...extra.atlas.pages],chunks=[...base.chunks],parts=[base.verts];let n=base.verts.length;
 need(pages.length<=32,'AGP1 atlas source budget');
 const original=new Map(base.chunks.filter(c=>c.kind===10).map(c=>[c.sourceHash,c]));
 for(const c of extra.chunks){
  if(c.kind===10){need(original.get(c.sourceHash)?.count===c.count,'identical base dry seam required');continue;}
  need(c.kind==='pond-natural'||c.kind==='pond-water','unapproved extra batch');
  if(!c.count)continue; // seven authentic records emit no water faces
  const mesh=extra.verts.subarray(c.first*7,(c.first+c.count)*7);
  chunks.push({...c,first:n/7,slot:chunks.length,materialPage:c.materialPage?pages.length:0});parts.push(mesh);n+=mesh.length;
 }
 need(n*4<=8*1024*1024&&chunks.filter(c=>c.kind==='pond-water').reduce((n,c)=>n+c.count,0)===63&&chunks.filter(c=>c.kind==='pond-natural').length===8,'invalid bounded AGP1 geometry');
 const verts=new Float32Array(n);let at=0;for(const m of parts){verts.set(m,at);at+=m.length;}
 return {...base,verts,chunks,atlas:{...base.atlas,pages},sourceHashes:chunks.map(c=>c.sourceHash)};
}
