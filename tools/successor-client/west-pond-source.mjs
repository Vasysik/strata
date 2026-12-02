import {exactRead,sha} from './successor-agc2-source.mjs';
export const POND_RAW='e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03';
export const WPD1_SHA='a874236ec3e89313fd5e067013aa76603dda68ea4dd29bacffa7d843f1e1654d';
export const POND_WORLD='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f';
export const POND_CONTEXT='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
const CARRIER='67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c';
const MAN='f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1';
const TILES=[
 ['-10,4','037fb3f0ad00ead5f912c9fc0f3b40e0121ee18f42475b2152f169675d62014b','ce32853fbe9c9f26ba1d5a242236dfbc849389e49db7651fb3e5ea3708eef6a8'],
 ['-9,4','e599c8768214362c58ffbda39968b3eaea0e769c69d80b592657e425d3f4b313','5de1df37d5db16bde0f344835aff0e0fc002a86680ddfa798e8f164b89e02ea1'],
];
const need=(v,m)=>{if(!v)throw Error(m)};
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const read64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
export async function fetchPond(url,fetchAsset){
 need(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname),'WPD1 local DEV only');
 const get=(f,n,p)=>exactRead(new URL('./successor-input/'+f,url),n,p,{fetchAsset});
 const [carrierRaw,pondRaw,physics]=await Promise.all([get('dev-terrain.json',16000,CARRIER),get('west-pond.json',22128,POND_RAW),get('wpd1.wasm',16*1024*1024,WPD1_SHA)]);
 const carrier=parse(carrierRaw),manifest=read64(carrier.manifest_b64),tiles=[];
 need(manifest.length===160&&await sha(manifest)===MAN&&carrier.experimental_source_world_id===POND_WORLD,'WPD1 exact C1 manifest');
 for(const [key,digest,sourceHash] of TILES){
  const t=carrier.chunks.find(x=>x.chunk.join(',')===key),bytes=read64(t.record_b64);
  need(bytes.length===1057&&await sha(bytes)===digest&&t.c1_record_hash===sourceHash,'WPD1 original dry cell required');
  tiles.push({key,kind:10,schema:1,near:true,renderLod:0,sourceHash,bytes});
 }
 const pond=parse(pondRaw);
 need(pond.schema==='STRATA_DEV_WEST_POND_ACCESS_V1'&&pond.planning_context_sha256===POND_CONTEXT&&
     pond.content_sha256==='d90444c4c2ad0eb25538596d8f3f87623e42b62a31aeeaf459cf5e24a40275bc'&&
     pond.existing_dry_C1_carrier_sha256===CARRIER&&pond.admitted_to_game===false&&
     pond.pool_extent_open_at_source_south_boundary===true&&pond.flowing_river_or_culvert_generated===false&&
     pond.natural_approach.source_water_look_xyz_cm.join(',')==='-90000,75598,30150',
     'Only exact authentic original standing water source is supported');
 return {manifest,tiles,physics,pondRaw,pond};
}
export function pondPacket(p,revision){
 const parts=[p.manifest,...p.tiles.map(t=>t.bytes),p.pondRaw],size=parts.reduce((s,b)=>s+4+b.length,8);
 need(parts.length===4&&size<65536&&Number.isInteger(revision)&&revision>0&&revision<=0xffffffff,'Invalid WPD1 bounded packet');
 const out=new Uint8Array(size),dv=new DataView(out.buffer);out.set([87,80,68,49]);dv.setUint32(4,revision,true);
 let i=8;for(const b of parts){dv.setUint32(i,b.length,true);out.set(b,i+4);i+=4+b.length;}
 return out;
}
export function verifyPond(read){
 for(const [i,v] of [[8,1],[9,8],[10,2],[11,0],[14,-900],[15,755.98],[16,301.5],[18,21]])
  need(Math.abs(read(i)-v)<1e-8,'WPD1 authenticated runtime receipt mismatch');
}
