// WW1 consumer adapter. No global scene edits; a snapshot selects both GPU and physics
// references in one transaction. Host owns input, pose, actual GPU upload and locomotion.
const fitHash="49c16f902fb2240fce0b0310b72eaab74df64b6462588aac2bd8611c99c6e751";
const shellHash="d9469c8b85c9070bbd1e54d4acf7ca802adbe1941f8292dcfa549ee266d5a8e3";
const keys=["loading","service","store"];
const hash=async b=>Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",b)),x=>x.toString(16).padStart(2,"0")).join("");
function bnds(s){
  const c=s.corners_xz_numerator_cm,d=s.xz_denominator,x=c.map(p=>p[0]/d),z=c.map(p=>p[1]/d);
  return [Math.min(...x),Math.min(...z),s.y_range_cm[0],Math.max(...x),Math.max(...z),s.y_range_cm[1]];
}
const hull=(a,b)=>a.map((v,i)=>i<3?Math.min(v,b[i]):Math.max(v,b[i]));
const overlap=(a,b)=>a.slice(0,3).every((v,i)=>v<b[i+3]&&b[i]<a[i+3]);
const gap=(p,b,i)=>Math.max(b[i]-p[i],0,p[i]-b[i+3]);
export async function loadWorkshop(nativeBytes,fitBytes){
  if(await hash(nativeBytes)!==shellHash||await hash(fitBytes)!==fitHash)throw Error("WW1_SOURCE_MISMATCH");
  const decode=b=>JSON.parse(new TextDecoder().decode(b)),s=decode(nativeBytes),g=decode(fitBytes);
  if(s.parcel_id!==g.parcel_id||g.source_shell_sha256!==shellHash)throw Error("WW1_WRONG_PARCEL");
  // Protect nested buffers from mutation across states (once, not per animation tick).
  const freeze=o=>{if(o&&typeof o==="object"&&!Object.isFrozen(o)){Object.freeze(o);for(const v of Object.values(o))freeze(v)}return o};
  freeze(s);freeze(g);
  const views=[],sweeps={}; let bits=0; // abandoned doors initially closed
  for(const k of keys){
    const d=g.doors[k];
    sweeps[k]=d.closed.map((leaf,i)=>hull(bnds(leaf),bnds(d.open[i])));
  }
  for(let mask=0;mask<8;mask++){
    const parts=keys.map((k,i)=>[k,(mask>>i)&1?"open":"closed"]);
    views.push(freeze({parcel_id:g.parcel_id,states:Object.fromEntries(parts),
      meshes:[g.static_mesh,...parts.flatMap(([k,v])=>g.door_state_mesh[k][v])],
      solids:[...s.raw_development_collision_solids,...g.fixed_solids,...parts.flatMap(([k,v])=>g.doors[k][v])],
      materials:g.material_render}));
  }
  return Object.freeze({current:()=>views[bits],toggle(key,poseXZYcm,otherBodies=[]){
    const i=keys.indexOf(key);if(i<0)return "UNKNOWN_DOOR";
    if(!Array.isArray(poseXZYcm)||poseXZYcm.length!==3||!poseXZYcm.every(Number.isFinite))return "INVALID_POSE";
    if(!Array.isArray(otherBodies)||!otherBodies.every(b=>Array.isArray(b)&&b.length===6&&b.every(Number.isFinite)&&b.slice(0,3).every((v,i)=>v<b[i+3])))return "INVALID_BODY";
    const [x,z,floor]=poseXZYcm;
    const touch=g.doors[key].closed.map(bnds);
    if(!touch.some(b=>Math.hypot(gap(poseXZYcm,b,0),gap(poseXZYcm,b,1))<=180&&floor+130>=b[2]&&floor+130<=b[5]))return "OUT_OF_REACH";
    const bodies=[[x-30,z-30,floor,x+30,z+30,floor+205],...otherBodies];
    if(sweeps[key].some(b=>bodies.some(actor=>overlap(b,actor))))return "LEAF_SWEEP_OCCUPIED";
    bits^=1<<i;return "OK";
  }});
}
