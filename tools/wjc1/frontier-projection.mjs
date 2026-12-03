import {sha} from '../successor-agc2-source.mjs';
const need=(v,m)=>{if(!v)throw Error(m)};
const E='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
// Units are tenths of a centimetre up to conversion to A02's local Float32 metres.
export function makeGround(input){
 need(input.west===-12&&input.regional?.length===3,'Only physical westmost closure');const [raw]=input.regional,v=new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
 const edge=new Map();for(const t of input.tiles.filter(t=>t.x===-11)){
  const b=new DataView(t.bytes.buffer,t.bytes.byteOffset,t.bytes.byteLength);
  for(let j=0;j<=10;j++){const z=t.z*10+j,n=Number(b.getBigInt64(87+8*j*11,true));if(edge.has(z))need(edge.get(z)===n,'Original C1 seam fork');edge.set(z,n);}
 }
 need(edge.size===21,'21 original west seam samples required');
 const h=(x,z)=>{const i=(z*41+x+40)*32+68;need(Number.isSafeInteger(i)&&i>=68&&i<=v.byteLength-32,'A03 index');return v.getInt32(i,true)};
 const val=(gx,gz)=>{
   const x=Math.floor(gx/10),z=Math.floor(gz/10),cx=gx-10*x,cz=gz-10*z;
   const a=h(x,z),b=h(x+1,z),c=h(x,z+1),d=h(x+1,z+1);
   const p=cx+cz<=10?a*(10-cx-cz)+b*cx+c*cz:b*(10-cz)+c*(10-cx)+d*(cx+cz-10);
   if(gx===-110){const old=edge.get(gz)*10;need(Number.isFinite(old)&&Math.abs(old-p)<=8,'Nonlocal old rim adjustment');return old}return p;
 };
 const cells=[];
 for(let z=4;z<=5;z++)for(let x=-14;x<=-12;x++){
  const ys=Array.from({length:121},(_,i)=>val(x*10+i%11,z*10+Math.floor(i/11)));const pts=ys.map((y,i)=>[i%11*10,y/1000,Math.floor(i/11)*10]);
  const data=[];for(let j=0;j<10;j++)for(let i=0;i<10;i++){const k=j*11+i;for(const ids of [[k,k+11,k+1],[k+1,k+11,k+12]]){
   const [a,b,c]=ids.map(t=>pts[t]),u=b.map((n,l)=>n-a[l]),v=c.map((n,l)=>n-a[l]),n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],len=Math.hypot(...n);need(n[1]>0,'Winding');
   for(const a of ids.map(j=>pts[j]))data.push(...a,...n.map(k=>k/len),1);
  }}
  cells.push({x,z,ys,data:new Float32Array(data),min:[0,Math.min(...ys)/1000,0],max:[100,Math.max(...ys)/1000,100]});
 }
 return cells;
}
export async function combineFrontier(base,input){
 const cells=makeGround(input),chunks=[...base.chunks];let total=base.verts.length;const parts=[base.verts],dups=new Set(base.chunks.filter(c=>c.kind===10).map(c=>c.origin.map(Number).join(',')));
 for(const {x,z,ys,data,min,max} of cells){
  const origin=[BigInt(x*10000),0n,BigInt(z*10000)];need(!dups.has(origin.map(Number).join(',')),'Duplicate carrier floor');
  const bytes=new TextEncoder().encode(JSON.stringify(['WTC1/GROUND-DECICM/1',E,x,z,...ys]));
  chunks.push({kind:'frontier-natural',sourceHash:await sha(bytes),origin,min,max,near:true,slot:chunks.length,first:total/7,count:600,materialPage:0});parts.push(data);total+=data.length;
 }
 need(chunks.length===base.chunks.length+6&&total*4<=8*1024*1024,'WTC1 GPU resident budget');const verts=new Float32Array(total);let n=0;for(const a of parts){verts.set(a,n);n+=a.length}
 return {...base,verts,chunks,sourceHashes:chunks.map(c=>c.sourceHash)};
}
