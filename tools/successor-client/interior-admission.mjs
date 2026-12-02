// A10 normalized fixed-scene gate. The producer geometry and independently built A07
// are separate authorities. No physics is synthesized here and no old scene can satisfy it.
const SOURCE_TOWER='6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f';
const SOURCE_TOWER_BODY='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14';
const SOURCE_TOWER_DECISION='fca8cd9f87d300d361a97da2d422e81f36077cc35a6eebf414c1537a5ac7c54e';
const CONTEXT='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
const TERRAIN='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f';
export const INTERIOR_DOMAIN='DEV-INTERIOR-FIXED-v1';
const hash=s=>typeof s==='string'&&/^[0-9a-f]{64}$/.test(s);
const int=Number.isSafeInteger;
const need=(v,m)=>{if(!v)throw Error(m);};
const seal=new WeakMap();
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('');
export async function interiorSha(b){return hex(await crypto.subtle.digest('SHA-256',b));}
export const STAGE_MISSING='Interior scene blocked: independent A07 contact binding and source geometry are required';
async function exact(bytes,pin,max,label){
 need(hash(pin)&&bytes instanceof Uint8Array&&bytes.length>0&&bytes.length<=max,label+' identity missing');
 const copy=bytes.slice();
 need(await interiorSha(copy)===pin,label+' differs from pinned bytes');
 return copy;
}
function coordinate(pt){
 return Array.isArray(pt)&&pt.length===3&&pt.every(v=>int(v)&&Math.abs(v)<=1_000_000);
}
function validVolume(a){
 return Array.isArray(a)&&a.length===2&&a.every(coordinate)&&a[0].every((x,i)=>x<a[1][i]);
}
function insideVolume(a,p){
 return coordinate(p)&&a[0].every((x,i)=>x<=p[i]&&p[i]<=a[1][i]);
}
function identify(body){
 need(body.contextId===CONTEXT&&body.terrainWorldId===TERRAIN&&body.sourceParcel===SOURCE_TOWER&&
      body.sourceTowerSha256===SOURCE_TOWER_BODY&&body.sourceDecisionId===SOURCE_TOWER_DECISION,'Wrong actual parent tower/terrain context');
}
function bindRooms(rows){
 need(Array.isArray(rows)&&rows.length>0&&rows.length<=128,'Missing typed interior rooms');
 const rooms=new Map();
 for(const r of rows){
  need(hash(r.id)&&!rooms.has(r.id)&&typeof r.role==='string'&&/^[a-z][a-z0-9_]{1,47}$/.test(r.role)&&
       validVolume(r.approachXYZcm)&&hash(r.supportSourceHash),'Interior room authority or bounded approach missing');
  rooms.set(r.id,r);
 }
 return rooms;
}

export async function admitFixedInterior({pins,visual,contacts,physics}={}){
 pins=pins&&Object.freeze({...pins});
 need(pins?.schema==='strata-a10-fixed-interior-pins-v1'&&pins.domain===INTERIOR_DOMAIN&&
      hash(pins.visualSha256)&&hash(pins.contactReceiptSha256)&&hash(pins.physicsWasmSha256),STAGE_MISSING);
 const [visualBytes,contactBytes,wasm]=await Promise.all([
  exact(visual,pins.visualSha256,2*1024*1024,'Interior visual state'),
  exact(contacts,pins.contactReceiptSha256,128*1024,'Independent A07 contact receipt'),
  exact(physics,pins.physicsWasmSha256,16*1024*1024,'Independent A07 interior WASM')
 ]);
 const v=parse(visualBytes), c=parse(contactBytes);
 identify(v);identify(c);
 need(v.schema==='strata-a10-interior-visual-bindings-v1'&&c.schema==='strata-a10-interior-a07-bindings-v1'&&
      v.domain===INTERIOR_DOMAIN&&c.domain===INTERIOR_DOMAIN&&v.mode==='fixed-observed'&&c.mode===v.mode&&
      hash(v.stageId)&&c.stageId===v.stageId&&c.visualStateSha256===pins.visualSha256&&c.physicsWasmSha256===pins.physicsWasmSha256&&
      hash(v.sourceOverlaySha256)&&c.sourceOverlaySha256===v.sourceOverlaySha256&&
      hash(v.staticVisualSha256)&&hash(v.staticSolidSha256)&&c.staticSolidSha256===v.staticSolidSha256&&
      hash(c.packetSha256)&&hash(c.sealedContactSetSha256)&&hash(c.standingRouteReceiptSha256)&&
      int(c.revision)&&c.revision>=1,'Independent observed interior contact lineage missing');
 need(Array.isArray(v.leaves)&&v.leaves.length>0&&v.leaves.length<=256&&
      Array.isArray(c.leaves)&&c.leaves.length===v.leaves.length,'Explicit visual and physical leaves required');
 const materials=v.materialSlots;
 need(materials&&Object.getPrototypeOf(materials)===Object.prototype&&
      Object.keys(materials).length>=1&&Object.keys(materials).length<=24&&
      Object.entries(materials).every(([tag,i])=>/^[a-z][a-z0-9-]{1,63}$/.test(tag)&&int(i)&&i>=1&&i<=6),
      'Interior visual material slots must be producer-bound and finite');
 const rooms=bindRooms(v.rooms),doors=new Map(),verifiedLeaves=new Map();
 for(const d of c.leaves){
  need(hash(d.id)&&!verifiedLeaves.has(d.id)&&hash(d.solidSha256)&&['open','closed'].includes(d.state),'Missing authored leaf/collision state');
  verifiedLeaves.set(d.id,d);
 }
 for(const d of v.leaves){
  const physical=verifiedLeaves.get(d.id);
  need(hash(d.id)&&!doors.has(d.id)&&rooms.has(d.roomId)&&hash(d.frameSourceHash)&&hash(d.visualSha256)&&
       hash(d.solidSha256)&&typeof d.state==='string'&&physical?.state===d.state&&physical.solidSha256===d.solidSha256,
       'Door visual state cannot be paired with its exact physical contact set');
  doors.set(d.id,d);
 }
 const token=Object.freeze({domain:INTERIOR_DOMAIN,stageId:v.stageId,revision:c.revision,canonicalWorld:false,dynamicDoors:false});
 seal.set(token,{pins,c,v,doors,rooms,wasm});return token;
}
function mustHave(token){
 const a=seal.get(token);need(a,'No admitted fixed interior session');return a;
}
// Authoritative packet may only be the already verified A07 variant for this fixed stage.
// Returning a copy prevents GPU work from observing later caller mutation of the original bytes.
export async function interiorPhysicsInput(token,packet){
 const a=mustHave(token);
 return {packet:await exact(packet,a.c.packetSha256,4*1024*1024,'Interior fixed A07 packet'),
         wasm:a.wasm.slice(),revision:a.c.revision,contactSetSha256:a.c.sealedContactSetSha256};
}
export async function interiorVisualInput(token,{staticMesh,leaves}={}){
 const a=mustHave(token);
 need(leaves instanceof Map&&leaves.size===a.doors.size,'No implicit open/closed leaf or selected geometry fallback');
 const mesh=await exact(staticMesh,a.v.staticVisualSha256,2*1024*1024,'Static authored interior mesh');
 const list=[];
 for(const [id,d] of a.doors){
  list.push({id,roomId:d.roomId,state:d.state,visualSha256:d.visualSha256,bytes:await exact(leaves.get(id),d.visualSha256,64*1024,'Exact door leaf mesh')});
 }
 return {staticMesh:mesh,leaves:list,staticVisualSha256:a.v.staticVisualSha256,sourceOverlaySha256:a.v.sourceOverlaySha256,
         materialSlots:Object.freeze({...a.v.materialSlots})};
}

// A fixed layer cannot become visible and cannot surface a trace before the real A07
// adapter and actual GPU auditing agree on stage revision and sealed contact set.
export function assertCommittedInterior(token,observed){
 const {c,v}=mustHave(token);
 need(observed?.domain===INTERIOR_DOMAIN&&observed.running===true&&observed.stageId===v.stageId&&
      observed.physicsRevision===c.revision&&observed.gpuRevision===c.revision&&
      observed.sealedContactSetSha256===c.sealedContactSetSha256&&observed.sourceOverlaySha256===v.sourceOverlaySha256,
      'Interior draw blocked: GPU and contacts are not sealed to the same source state');
 return true;
}

// Actual textual evidence is optional; a missing trace is a missing affordance, not lore.
export async function admitInteriorCues(token,bytes){
 const a=mustHave(token), pin=a.pins.cueReceiptSha256;
 if(!pin){need(bytes===undefined||bytes===null,'Unpinned history cues not allowed');return null;}
 const data=parse(await exact(bytes,pin,96*1024,'Room-bound discovery cue receipt'));
 identify(data);
 need(data.schema==='strata-a10-interior-trace-binding-v1'&&data.stageId===a.v.stageId&&
      data.sourceOverlaySha256===a.v.sourceOverlaySha256&&hash(data.lifecycleSourceSha256)&&
      Array.isArray(data.cues)&&data.cues.length>0&&data.cues.length<=24,'No exact interior trace provenance');
 const seen=new Set();
 for(const cue of data.cues){
  const r=a.rooms.get(cue.roomId);
  need(r&&hash(cue.id)&&!seen.has(cue.id)&&hash(cue.eventId)&&cue.supportSourceHash===r.supportSourceHash&&
       coordinate(cue.anchorXYZcm)&&insideVolume(r.approachXYZcm,cue.anchorXYZcm)&&
       cue.resolvedPhysicalLocation===true&&typeof cue.label==='string'&&cue.label.length<=128&&cue.label.length>0&&
       typeof cue.text==='string'&&cue.text.length<=1800&&cue.text.length>0&&
       ['fictional_dev_simulation','observed_planning_record'].includes(cue.evidenceClass),
       'Trace may only resolve to its exact supported authored room');
  seen.add(cue.id);
 }
 const cueSet=Object.freeze({cues:data.cues.map(c=>Object.freeze({...c,anchorXYZcm:Object.freeze(c.anchorXYZcm)}))});
 cueAuthority.set(cueSet,token);return cueSet;
}
const cueAuthority=new WeakMap();
export function nearbyInteriorCue(token,cueSet,{observed,roomId,feetXYZcm}={}){
 if(!cueSet)return null;
 need(cueAuthority.get(cueSet)===token,'Trace receipt belongs to another interior session');
 assertCommittedInterior(token,observed);
 const a=mustHave(token),r=a.rooms.get(roomId);
 if(!r||!insideVolume(r.approachXYZcm,feetXYZcm))return null;
 // Runtime must provide an actual A07 room/contact observation, not the
 // nearest exterior lot. Visibility is bounded by the exact certified room.
 return cueSet.cues.find(c=>c.roomId===roomId&&
  c.anchorXYZcm.every((v,i)=>Math.abs(v-feetXYZcm[i])<=(i===1?80:145)))??null;
}
