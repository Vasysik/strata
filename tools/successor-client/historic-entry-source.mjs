import {exactRead,sha} from './successor-agc2-source.mjs';
export const HEN2_SHA='705af64bed354328d819d0f816349c4aea72d9dd353628c3da99d318398dd358'; // Bounded mode must fail closed until independent runtime bytes are certified.
export const HEN_WORLD='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f';
export const HEN_CTX='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
export const HEN_PARCEL='08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3';
export const BASE='0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb';
export const HOUSE='319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32';
export const OUTSIDE_LEAF='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675';
const MAN='f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1';
const CARRIER='67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c';
const TILES=[
 ['-11,5','0547015018d54596b92d6a9f147abc7be2de7eaafdcce3a9f17aacff1efb6b4f','965db0020d9be4e79e99a69aa7ce7e0433f90eceb4593707c9f660338aa4cd30'],
 ['-10,5','f4a7387e7b0616d0f3fd74660c54b7d57bc231898aa4fc8ebce3b77c6ac9b763','5e9f82dc7845668ca3920a14cad85b045129a9f94d68ea30559b6084114cfd72']
];
const need=(v,m)=>{if(!v)throw Error(m)};
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const read64=s=>Uint8Array.from(atob(s),c=>c.charCodeAt(0));
export async function openHistoricInputs(url,fetchAsset,variant,pin=HEN2_SHA){
 need(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname)&&[1,2].includes(variant),'Historic entry local only and explicit fixed variant');
 need(pin&&/^[a-f0-9]{64}$/.test(pin),'Independent HEN2 runtime admission missing');
 const get=(p,n,h)=>exactRead(new URL('./successor-input/'+p,url),n,h,{fetchAsset});
 const [terrain,baseRaw,houseRaw,physics]=await Promise.all([
    get('dev-terrain.json',16000,CARRIER),get('historic-base.json',70000,BASE),get('historic-08da.json',150000,HOUSE),get('hen2.wasm',16*1024*1024,pin)]);
 const carrier=parse(terrain),manifest=read64(carrier.manifest_b64),tiles=[];
 need(manifest.length===160&&await sha(manifest)===MAN&&carrier.experimental_source_world_id===HEN_WORLD,'HEN2 C1 manifest mismatch');
 for(const [key,digest,sourceHash] of TILES){
  const t=carrier.chunks.find(t=>t.chunk.join(',')===key);
  const bytes=read64(t.record_b64);need(bytes.length===1057&&await sha(bytes)===digest&&t.c1_record_hash===sourceHash,'Original HEN2 tile absent');
  tiles.push({key,kind:10,schema:1,near:true,renderLod:0,sourceHash,bytes});
 }
 const base=parse(baseRaw),house=parse(houseRaw);
 need(base.parcel_id===HEN_PARCEL&&house.parcel_id===HEN_PARCEL&&house.base_raw_sha256===BASE&&house.base_decision_id===base.decision.decision_id&&
  house.source_nature_sha256===base.decision.source_nature_sha256&&house.removed_collider_record_sha256.length===2&&house.runtime_admitted===false&&
  house.source_visual_deck_replacement==='source exterior mesh had no intermediate decks; retained byte-for-byte'&&house.floors===3&&
  house.doors.length===16&&house.doors[0].door_id===OUTSIDE_LEAF&&new Set(house.doors.map(d=>d.door_id)).size===16&&house.doors.every(d=>d.default_state==='open'&&d.fixed_states_only===true),
  'HEN2 authored source identity mismatch');
 return {manifest,tiles,baseRaw,houseRaw,base,house,physics,variant};
}
export function hen2Packet(p,revision){
 const parts=[p.manifest,...p.tiles.map(t=>t.bytes),p.baseRaw,p.houseRaw];
 const n=parts.reduce((sum,b)=>sum+4+b.length,12);
 need(parts.length===5&&n<=512*1024&&Number.isInteger(revision)&&revision>=1&&revision<=0xffffffff&&[1,2].includes(p.variant),'HEN2 exact packet bounds');
 const out=new Uint8Array(n),dv=new DataView(out.buffer);out.set([72,69,78,50]);dv.setUint32(4,revision,true);dv.setUint32(8,p.variant,true);
 let i=12;for(const b of parts){dv.setUint32(i,b.length,true);out.set(b,i+4);i+=b.length+4;}
 return out;
}
export function verifyHen2(read,variant){
 for(const [field,v] of [[8,1],[9,-10],[10,253],[11,5],[12,variant],[13,2],[14,125],[15,16]])
  need(read(field)===v,'HEN2 sealed original shell plus authored entry provision mismatch');
}
