// Explicit render-only projection of an independently pinned A03 road receipt.
// No C1 encoder, terrain edit, road generator, or invented collision geometry.
const need=(v,m)=>{if(!v)throw Error(m);};
const id=/^[a-f0-9]{64}$/;
export function projectRoadSurface(raw,terrain){
 const r=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw));
 const vs=r.vertices_x_y1000_z_cm,faces=r.faces;
 need(Array.isArray(vs)&&vs.length<=100000&&Array.isArray(faces)&&faces.length<=100000&&Array.isArray(r.source_tile_hashes),"Road receipt bounds");
 need(new Set(r.source_tile_hashes).size===r.source_tile_hashes.length&&r.source_tile_hashes.every(h=>id.test(h)),"Road tile receipt");
 const declared=new Set(r.source_tile_hashes),seen=new Set(),groups=new Map();
 for(const f of faces){
  need(declared.has(f.tile_hash)&&Array.isArray(f.v)&&f.v.length===3&&f.v.every(i=>Number.isSafeInteger(i)&&i>=0&&i<vs.length)&&Array.isArray(f.cell_cm)&&f.cell_cm.length===2&&f.cell_cm.every(Number.isSafeInteger)&&[0,1].includes(f.half)&&Array.isArray(f.owners)&&f.owners.length&&f.owners.every(o=>id.test(o)),"Road face receipt");
  const key=[...f.v].sort((a,b)=>a-b).join(",");
  need(!seen.has(key),"Duplicate road face");seen.add(key);
  const tile=terrain.get(f.tile_hash);if(!tile)continue;
  const d=new DataView(tile.buffer,tile.byteOffset,tile.byteLength);
  const ox=d.getBigInt64(55,true),oz=d.getBigInt64(71,true);
  const x=BigInt(f.cell_cm[0])-ox,z=BigInt(f.cell_cm[1])-oz;
  need(x>=0n&&z>=0n&&x<10000n&&z<10000n&&x%1000n===0n&&z%1000n===0n&&d.getUint8(54)===0,"Road terrain cell/layer");
  const n=Number(z/1000n)*11+Number(x/1000n),h=i=>d.getBigInt64(87+8*i,true);
  const [a,b,c,e]=[h(n),h(n+1),h(n+11),h(n+12)];
  const points=f.v.map(i=>{
   const v=vs[i];need(Array.isArray(v)&&v.length===3&&v.every(Number.isSafeInteger),"Road vertex");
   const [vx,vy,vz]=v.map(BigInt),dx=vx-ox-x,dz=vz-oz-z;
   need(dx>=0n&&dz>=0n&&dx<=1000n&&dz<=1000n&&(f.half===0?dx+dz<=1000n:dx+dz>=1000n),"Road vertex outside source triangle");
   const y=f.half===0?1000n*a+dx*(b-a)+dz*(c-a):1000n*e+(1000n-dx)*(c-e)+(1000n-dz)*(b-e);
   need(vy===y,"Road height differs from exact natural surface");
   return [Number(vx-ox)*.01,Number(vy)*.00001,Number(vz-oz)*.01];
  });
  const [u,v]=[1,2].map(i=>points[i].map((p,j)=>p-points[0][j]));
  const normal=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],length=Math.hypot(...normal);
  need(length>0&&normal[1]>0,"Road winding");
  let g=groups.get(f.tile_hash);
  if(!g){g={origin:[ox,0n,oz],terrainHash:f.tile_hash,values:[],min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};groups.set(f.tile_hash,g);}
  for(const p of points){for(let j=0;j<3;j++){g.min[j]=Math.min(g.min[j],p[j]);g.max[j]=Math.max(g.max[j],p[j]);}g.values.push(...p,...normal.map(n=>n/length),3);}
 }
 return [...groups.values()].map(({values,...g})=>({...g,data:new Float32Array(values)}));
}
