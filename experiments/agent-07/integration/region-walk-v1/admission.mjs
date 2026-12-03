// Worker-side. The authority is the pinned A03 generator, never a self-asserted hash or wet flag.
import {openGroundRegions, verifyGroundSeam, A03_CONTEXT} from "../../../agent-03/nature-successor/region-ground.mjs";
const RAW=68+41*41*32, U=10000, S=400000;
export class AdmissionError extends Error{constructor(code){super(code);this.code=code;}}
const check=(v,code)=>{if(!v)throw new AdmissionError(code)};
const same=(a,b)=>a?.length===b?.length&&a.every((v,i)=>v===b[i]);
const bytes=b=>new Uint8Array(b.buffer,b.byteOffset,b.byteLength);
// Reject even a bounding-box overlap. False negatives near water are intentional;
// these records are not a navigable shoreline/channel-bed/depth specification.
function waterBounds(p){
  const {vertices_rational_cm:v,triangles,channel_edges}=JSON.parse(new TextDecoder().decode(p.waterBytes));
  const rects=[];
  const ratio=(n,d)=>{n=BigInt(n);d=BigInt(d);check(d>0n,"WaterShape");const f=n/d-(n%d<0n?1n:0n);return [Number(f),Number(f+(n%d===0n?0n:1n))]};
  const vs=v.map(([x,z,d])=>[ratio(x,d),ratio(z,d)]);
  for(const [a,b,c] of triangles){
    const t=[vs[a],vs[b],vs[c]];
    rects.push([Math.min(...t.map(i=>i[0][0])),Math.min(...t.map(i=>i[1][0])),Math.max(...t.map(i=>i[0][1])),Math.max(...t.map(i=>i[1][1]))]);
  }
  for(const [x,,z,tx,,tz,w] of channel_edges){
    check(Number.isInteger(w)&&w>0&&w<=65535&&Math.max(Math.abs(x-tx),Math.abs(z-tz))<=U,"WaterShape");
    rects.push([Math.min(x,tx)-w,Math.min(z,tz)-w,Math.max(x,tx)+w,Math.max(z,tz)+w]);
  }
  return rects;
}
function exactMesh(p){
  check(p.schema==="A03/GROUND-PAGE/DEV1"&&p.context===A03_CONTEXT&&p.sourceBytes.byteLength===RAW,"Page");
  check(p.localPositionsCm instanceof Int32Array&&p.localPositionsCm.length===5043&&p.triangles instanceof Uint16Array&&p.triangles.length===9600,"Mesh");
  const v=new DataView(p.sourceBytes.buffer,p.sourceBytes.byteOffset,p.sourceBytes.byteLength);
  for(let i=0;i<1681;i++){const j=i*3;
    check(p.localPositionsCm[j]===i%41*U&&p.localPositionsCm[j+1]===v.getInt32(68+i*32,true)&&p.localPositionsCm[j+2]===Math.floor(i/41)*U,"Mesh");
  }
  for(let i=0;i<1600;i++){
    const a=Math.floor(i/40)*41+i%40,idx=[a,a+41,a+1,a+1,a+41,a+42];
    check(idx.every((n,k)=>p.triangles[i*6+k]===n),"Mesh");
  }
}
function compile(p,q,axis,row,half){
  check(axis===0||axis===1,"Axis");
  // A near-cell channel can extend one grid step plus <=65535 cm width. Outside pages
  // cannot touch this window, even at their farthest encroachment. No corner admission.
  check(Number.isInteger(row)&&row>=8&&row<=31&&Number.isInteger(half)&&half>=1&&half<=4,"Domain");
  check(q.rx===p.rx+(axis===0?1:0)&&q.rz===p.rz+(axis===1?1:0),"Neighbor");
  exactMesh(p);exactMesh(q);
  try{verifyGroundSeam(p,q)}catch{throw new AdmissionError("Seam")}
  const hydro=[...waterBounds(p),...waterBounds(q)];
  const out=new Uint8Array(20+2*RAW+2*half),dv=new DataView(out.buffer);
  out.set([82,71,87,49]);dv.setUint8(4,axis);dv.setUint8(5,row);dv.setUint8(6,half);
  dv.setInt32(8,p.rx,true);dv.setInt32(12,p.rz,true);dv.setUint32(16,RAW,true);
  out.set(p.sourceBytes,20);out.set(q.sourceBytes,20+RAW);
  const pts=[];
  for(let n=-half;n<half;n++){
    const page=n<0?p:q,long=n<0?40+n:n,[x,z]=axis===0?[long,row]:[row,long];
    const x0=Number(page.originCm[0])+x*U,z0=Number(page.originCm[1])+z*U;
    const i=z*41+x,v=new DataView(page.sourceBytes.buffer,page.sourceBytes.byteOffset,page.sourceBytes.byteLength);
    for(const j of [i,i+1,i+41,i+42]){
      const o=68+j*32;
      check(v.getUint8(o+30)===0&&v.getUint8(o+31)===0&&v.getInt32(o+4,true)===-2147483648&&v.getUint16(o+22,true)===0,"WetOrUnresolvedRecord");
    }
    check(!hydro.some(([l,t,r,b])=>l<=x0+U&&r>=x0&&t<=z0+U&&b>=z0),"WetGeometry");
    out[20+2*RAW+n+half]=1;
    pts.push([x0,z0,...[i,i+1,i+41,i+42].map(j=>v.getInt32(68+j*32,true))]);
  }
  return {packet:out,cells:pts,regions:[p,q].map(a=>({coordinate:[a.rx,a.rz],nature:a.natureSha256,water:a.waterSha256})),axis,row,half};
}
export async function openWalkAdmission(wasm){
  const w=await openGroundRegions(wasm);
  async function get(rx,rz,axis,reverse){
    check(axis===0||axis===1,"Axis");const n=[rx+(axis===0?1:0),rz+(axis===1?1:0)];
    if(reverse){const b=await w.request(...n);return [await w.request(rx,rz),b]}
    const a=await w.request(rx,rz);return [a,await w.request(...n)];
  }
  return Object.freeze({
    async prepare(rx,rz,axis,row,half,reverse=false){return compile(...await get(rx,rz,axis,reverse),axis,row,half)},
    async pair(rx,rz,axis,reverse=false){const [p,q]=await get(rx,rz,axis,reverse);return Object.freeze({prepare:(row,half)=>compile(p,q,axis,row,half)})},
    // Imported cached pages are never authoritative: compare all mutable data with
    // freshly regenerated pages, then compile from the fresh private objects only.
    async verifyCached(p,q,axis,row,half){
      const [a,b]=await get(p.rx,p.rz,axis,false);
      for(const [r,s] of [[p,a],[q,b]]){
        exactMesh(r);
        check(r.wasmSha256===s.wasmSha256&&r.rx===s.rx&&r.rz===s.rz&&same(r.originCm,s.originCm)&&
          r.natureSha256===s.natureSha256&&r.waterSha256===s.waterSha256&&same(r.sourceBytes,s.sourceBytes)&&
          same(r.waterBytes,s.waterBytes)&&same(bytes(r.triangles),bytes(s.triangles))&&same(bytes(r.localPositionsCm),bytes(s.localPositionsCm)),"SourceBinding");
      }return compile(a,b,axis,row,half);
    }
  });
}
