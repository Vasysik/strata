// A10 integration adapter for the A02 existing render-only surface path.
// Exact A03 rational vertices, verified against original natural terrain.
// No geometry generation, colliders, changed heights, or new record types.
const need=(v,m)=>{if(!v)throw Error(m);};
const id=/^[a-f0-9]{64}$/;
function rat(n,d){need(typeof n==='string'&&typeof d==='string'&&/^-?(0|[1-9][0-9]{0,78})$/.test(n)&&/^[1-9][0-9]{0,78}$/.test(d),'Rational coordinate');return [BigInt(n),BigInt(d)];}
const sub=(a,b)=>[a[0]*b[1]-b[0]*a[1],a[1]*b[1]];
const add=(a,b)=>[a[0]*b[1]+b[0]*a[1],a[1]*b[1]];
const mul=(a,b)=>[a[0]*b[0],a[1]*b[1]];
const q=n=>[n,1n], cmp=(a,b)=>a[0]*b[1]-b[0]*a[1],num=a=>Number(a[0])/Number(a[1]);
const style={'road-union':[3,0],'rail-bed':[3,0],'rail-left':[4,12],'rail-right':[4,12],'terminal-west':[1,0],'terminal-east':[1,0]};
export function projectTransportPage(raw,terrain,identity){
 const p=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw));
 need(p.schema==='strata-a10-transport-page-v1'&&p.contextId===identity.contextId&&p.sourceWorld===identity.sourceWorld&&p.citySha256===identity.citySha256&&id.test(p.terrainHash),'Transport identity');
 const tile=terrain.get(p.terrainHash);need(tile instanceof Uint8Array&&tile.length===1057,'Transport missing source tile');
 const d=new DataView(tile.buffer,tile.byteOffset,tile.byteLength),ox=d.getBigInt64(55,true),oz=d.getBigInt64(71,true);
 need(d.getUint8(54)===0&&Array.isArray(p.chunk)&&p.chunk.length===2&&p.chunk.every(Number.isSafeInteger)&&BigInt(p.chunk[0])*10000n===ox&&BigInt(p.chunk[1])*10000n===oz,'Transport natural tile/chunk');
 need(Array.isArray(p.faces)&&p.faces.length>0&&p.faces.length<=20000,'Transport face budget');
 const data=new Float32Array(p.faces.length*21),min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity],seen=new Set(),counts={},materials={};
 let at=0;
 for(const f of p.faces){
  const s=style[f.part];need(s&&f.material===s[0]&&f.liftCm===s[1]&&[0,1].includes(f.half)&&Array.isArray(f.cellCm)&&f.cellCm.length===2&&f.cellCm.every(Number.isSafeInteger),'Transport part/material/lift');
  const x=BigInt(f.cellCm[0]),z=BigInt(f.cellCm[1]),lx=x-ox,lz=z-oz;
  need(lx>=0n&&lx<10000n&&lz>=0n&&lz<10000n&&lx%1000n===0n&&lz%1000n===0n,'Transport cell');
  const n=Number(lz/1000n)*11+Number(lx/1000n),h=i=>d.getBigInt64(87+8*i,true),[a,b,c,e]=[h(n),h(n+1),h(n+11),h(n+12)];
  need(Array.isArray(f.points)&&f.points.length===3,'Transport triangle');
  const key=f.part+':'+f.points.map(v=>v.join('/')).sort().join(';');need(!seen.has(key),'Duplicate transport face');seen.add(key);
  const pts=f.points.map(v=>{
   need(Array.isArray(v)&&v.length===6,'Transport vertex');
   const [px,py,pz]=[rat(v[0],v[1]),rat(v[2],v[3]),rat(v[4],v[5])];
   const dx=sub(px,q(x)),dz=sub(pz,q(z)),sum=add(dx,dz),zero=q(0n),thousand=q(1000n);
   need(cmp(dx,zero)>=0n&&cmp(dz,zero)>=0n&&cmp(dx,thousand)<=0n&&cmp(dz,thousand)<=0n&&(f.half===0?cmp(sum,thousand)<=0n:cmp(sum,thousand)>=0n),'Transport outside source triangle');
   const dy=f.half===0?add(q(1000n*a),add(mul(dx,q(b-a)),mul(dz,q(c-a)))):add(q(1000n*e),add(mul(sub(thousand,dx),q(c-e)),mul(sub(thousand,dz),q(b-e))));
   need(cmp(mul(py,thousand),add(dy,q(BigInt(f.liftCm)*1000n)))===0n,'Transport natural height/lift mismatch');
   return [num(sub(px,q(ox)))*.01,num(py)*.01,num(sub(pz,q(oz)))*.01];
  });
  const [u,v]=[1,2].map(i=>pts[i].map((x,j)=>x-pts[0][j])),normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],length=Math.hypot(...normal);
  need(length>0&&normal[1]>0&&pts.flat().every(Number.isFinite),'Transport winding/finite');
  for(const pt of pts){for(let j=0;j<3;j++){min[j]=Math.min(min[j],pt[j]);max[j]=Math.max(max[j],pt[j]);}data.set([...pt,...normal.map(x=>x/length),f.material],at);at+=7;}
  counts[f.part]=(counts[f.part]??0)+1;materials[f.material]=(materials[f.material]??0)+3;
 }
 return {origin:[ox,0n,oz],terrainHash:p.terrainHash,min,max,data,counts,materials};
}
