// The immutable packet is admitted by SHA-256 here and by content/source proofs in A07.
const packets=Object.freeze({
  continue:'19ea16a81c6d433851d5aa872b2a64a71d236cfa8463a69afc88986f4c9d9f49',
  'freeze-annex':'7fa22c44955be88cdde028a3d473cf7487ee4049faf73cc3b1e6764d52d10d74',
  retire:'fff1b1e2f2261d5b5827abe986d79726064c3fc14908dc4b3445a09475554949'
});
export const sha=async u=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',u)),x=>x.toString(16).padStart(2,'0')).join('');
const check=(v,s)=>{if(!v)throw Error(s)};
const surfaces=['natural-ground','original-weathered-panel','later-cast-concrete-with-seams','original-bituminous-roof','stained-cast-concrete','original-monitor-aged-glass','later-corrugated-annex-roof','aged-galvanized-steel','aged-corrugated-sheet','oxidized-gate-sheet'];
export async function scene(raw,policy){
 const hash=await sha(raw);check(Object.hasOwn(packets,policy)&&hash===packets[policy],'ELP1 source packet differs');
 const b=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);let offset=4,fields=[];
 for(let i=0;i<4;i++){const n=b.getUint32(offset,true);offset+=4;fields.push(raw.slice(offset,offset+n));offset+=n;}
 check(offset===raw.length,'trailing packet');
 const model=JSON.parse(new TextDecoder().decode(fields[3])),m=model.mesh;
 const origin=m.origin_xyz_cm.map(v=>v/100),den=m.denominator*100;
 let stream=[],owners=[null];const tri=(a,b,c,material,index)=>{
   const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]),q=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]];
   const norm=Math.hypot(...q);check(norm>1e-10,'collapsed source triangle');const nh=q.map(x=>x/norm);
   for(const p of [a,b,c])stream.push(...p,...nh,material,index);
 };
 for(let i=1;i<=2;i++){const f=fields[i],d=new DataView(f.buffer,f.byteOffset,f.byteLength);
   const get=k=>Number(d.getBigInt64(k,true)),o=[get(55),get(63),get(71)],step=d.getUint32(79,true);
   check(d.getUint32(83,true)===121&&f.length===1057&&step===1000,'bad C1 terrain');
   const points=Array.from({length:121},(_,j)=>[o[0]+j%11*step,o[1]+get(87+j*8),o[2]+Math.floor(j/11)*step].map((v,k)=>v/100-origin[k]));
   owners.push('C1:'+get(34)+','+get(42));const k=owners.length-1;
   for(let z=0;z<10;z++)for(let x=0;x<10;x++){const j=11*z+x;tri(points[j],points[j+11],points[j+1],0,k);tri(points[j+1],points[j+11],points[j+12],0,k);}
 }
 const vertices=m.position_i64.map(p=>p.map(x=>x/den));let bodyTriangles=0;
 check(model.policy===policy&&m.owned_index_spans.length===Object.keys(model.world_solids).length,'body roster differs');
 for(const s of m.owned_index_spans){
  const parcelBody=model.world_solids[s.key],mat=surfaces.indexOf(s.material);
  check(parcelBody&&parcelBody.material===s.material&&mat>0&&s.first_index===bodyTriangles*3&&s.index_count===36,'source span/material mismatch');
  owners.push(s.key);const k=owners.length-1;
  for(let j=s.first_index;j<s.first_index+s.index_count;j+=3){tri(...m.indices.slice(j,j+3).map(i=>vertices[i]),mat,k);bodyTriangles++;}
 }
 check(m.indices.length===bodyTriangles*3,'unowned index tail');
 return {hash,origin,data:new Float32Array(stream),owners,bodyTriangles,bodyCount:owners.length-3,model};
}
