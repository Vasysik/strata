// Read-only observation at the exact, independently walked heavy tower landing.
// This is not a spawned prop, building-state mutation or a persistent discovery.
import {exactRead} from './successor-agc2-source.mjs';
export const LANDING_SHA='3adbedee414628b5954711665abccaeb25312afa099e8ab90d6c7147ffbe4bf5';
export const LANDING_WASM='cea3e50132b34d8527b22ad3e45a7901b6c130a3030670c2f116e9b303553c81';
const PARCEL='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f';
const VISUAL='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14';
const DECISION='fca8cd9f87d300d361a97da2d422e81f36077cc35a6eebf414c1537a5ac7c54e';
const TILE='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
const CONTENT='4249111e4e79056a1dd70eaf8837730063e42a13c736b171da6c5c30d6588dae';
const SPOT='d8c67e8d08d0466ac2cbe1ae72d271711b5135b7beb28c513db0dbe5bced6b45';
const TRACE='5813928e88aba395c03e8f7930bae1608ccd9b52d792dca50351fbaa520bcd0f';
const EVENT='6fe7019dd9129edee2085fbd8beb1ee53419cdf4c3b5cf970343c7fe0c0955a9';
const LIFECYCLE='55f638ccf7a4aae86d88670fc3a8476f45799e2406d0cc81103ad84670a068e0';
const int=Number.isSafeInteger;
const need=(v,m)=>{if(!v)throw Error(m);};
export async function loadLandingTrace(pageURL,fetchAsset=fetch){
 const url=new URL(pageURL);
 need(url.protocol==='http:'&&['127.0.0.1','localhost'].includes(url.hostname),'Landing witness available only in local DEV');
 const b=await exactRead(new URL('./successor-input/landing-key-register.json',url),8192,LANDING_SHA,{fetchAsset});
 const o=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b)), ll=o.location, a=ll?.anchor,t=o.trace,i=o.interaction;
 need(o.schema==='STRATA_DEV_TRACE_PLACEMENT_V1'&&o.content_sha256===CONTENT&&o.lifecycle_sha256===LIFECYCLE&&
      o.source_decision_id===DECISION&&o.source_nature_sha256===TILE&&o.validated_support===true&&
      o.decorative_mesh_supplied===false&&o.ui_or_runtime_admitted===false&&
      ll.id===SPOT&&ll.parcel_id===PARCEL&&ll.geometry_sha256===VISUAL&&ll.solid_index===0&&
      a.xz_numerator_cm[0]===-96250000000&&a.xz_numerator_cm[1]===46247500000&&a.xz_denominator===1e6&&a.floor_y_cm===76637&&
      t.id===TRACE&&t.event_id===EVENT&&t.parcel_id===PARCEL&&t.kind==='resident_key_register'&&
      t.place.room_role_selector==='entrance_landing'&&typeof t.text_ru==='string'&&t.text_ru.length>0&&t.text_ru.length<180&&
      i.kind==='observe_from_landing'&&i.needs_active_matching_renderer_and_physics===true&&i.max_horizontal_cm===80&&i.max_floor_vertical_cm===25&&
      JSON.stringify(o.clearance_cm)==='[60,180,60]','Wrong source-bound landing observation receipt');
 return Object.freeze({id:t.id,eventId:t.event_id,parcel:ll.parcel_id,sourceHash:ll.geometry_sha256,spot:ll.id,
  anchorCm:Object.freeze([a.xz_numerator_cm[0]/1e6,a.floor_y_cm,a.xz_numerator_cm[1]/1e6]),
  label:'Журнал заселения',text:t.text_ru,evidence:'fictional_dev_simulation'});
}
export function createLandingExploration(cue,observe){
 let seen=false;
 const possible=()=>{
  const p=observe();
  if(!p||!p.grounded||p.recoveries!==0||p.physicsRevision!==p.gpuRevision||p.windowWest!==-10||
     p.physicsWasmSha!==LANDING_WASM||!p.auditedRawHashes?.includes(cue.sourceHash)||
     !p.contactRawHashes?.includes(cue.sourceHash)||!p.feet?.every(int))return false;
  const [x,y,z]=p.feet,[a,b,c]=cue.anchorCm;
  // Use a strict subset of the authored 80cm affordance: within the 60cm
  // verified standing envelope, not merely near the lot through a wall.
  return Math.hypot(x-a,z-c)<=26&&Math.abs(y-b)<=8;
 };
 return Object.freeze({observe(){},history:()=>seen?{trace:cue}:null,
  discovered:()=>seen?[{planHash:cue.id}]:[],canNote:()=>false,canDiscover:()=>!seen&&possible(),
  discover(){need(!seen&&possible(),'Grounded supported landing required for this observation');seen=true;}});
}
