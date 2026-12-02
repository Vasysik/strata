import {exactRead,sha} from './successor-agc2-source.mjs';
export const WORLD='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f',CTX='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
export const WIDE='2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a', RESERVE='d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83';
export const WASM='11c863dd9f4f667cf57e8a5e3cef748fe8bd2f5dd576308269e66c6ab00c4af4', TILE='3cd3653396ac11806544b5f22121f9c82075b3fceeb74b3a4e98a9c422e763c6';
export const need=(b,m)=>{if(!b)throw Error(m)};
export async function openEast(url,fetchAsset,entry,variant){
 need(url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)&&[0,1].includes(entry)&&[0,1,2].includes(variant),'ELV2 is bounded to local explicitly fixed fixtures');
 const get=(file,limit,pin)=>exactRead(new URL('./successor-input/'+file,url),limit,pin,{fetchAsset});
 const [manifest,bytes,reserve,raw,physics]=await Promise.all([
 get('east-manifest.bin',160,'f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1'),
 get('east-5-3.bin',1057,'1c03da2486e25d12a3b7733ab18381f4d932e18cf5affbf59c960de6ee76c717'),
 get('east-reserve.json',100000,RESERVE),get('east-wide.json',1436688,WIDE),get('east-live.wasm',500000,WASM)]);
 need(manifest.length===160&&bytes.length===1057&&raw.length===1436688&&physics.length===412585,'ELV2 exact lengths');
 const p=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 need(p.schema==='STRATA_A05_DEV_TWO_SECTION_PARENT_V1'&&p.parent_reserve_raw_sha256===RESERVE&&p.sections.length===2&&p.proposed_not_applied&&p.inhabitable_join===false&&p.occupancy_asserted===false,'ELV2 exact two planned cores');
 const doors=new Set;
 for(const [i,s] of p.sections.entries()){
  need(s.doors.length===71&&s.doors[0].name==='exterior'&&s.raw_development_collision_solids.length===[581,580][i],'ELV2 section roster');
  for(const d of s.doors){need(d.fixed_only===true&&d.default==='open'&&!doors.has(d.door_id),'ELV2 stable fixed leaf roster');doors.add(d.door_id);}
 }
 need(p.joint_geometry.raw_development_collision_solids.length===4,'ELV2 real joint roster');
 return {entry,variant,manifest,tile:{key:'5,3',kind:10,schema:1,near:true,renderLod:0,sourceHash:TILE,bytes},reserve,raw,physics,p};
}
export function packet(input,r){
 const parts=[input.manifest,input.tile.bytes,input.reserve,input.raw];
 const n=parts.reduce((a,b)=>a+4+b.length,16);
 need(n<=2*1024*1024&&Number.isInteger(r)&&r>0&&r<=0xffffffff,'ELV2 exact packet bound');
 const result=new Uint8Array(n),dv=new DataView(result.buffer);
 result.set([69,76,86,50]);[r,input.entry,input.variant].forEach((v,i)=>dv.setUint32(4+4*i,v,true));
 let i=16;for(const b of parts){dv.setUint32(i,b.length,true);result.set(b,i+4);i+=4+b.length;}
 return result;
}
export const hashState=async p=>sha(new TextEncoder().encode(JSON.stringify(canonical(p))));
function canonical(x){return Array.isArray(x)?x.map(canonical):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;}
