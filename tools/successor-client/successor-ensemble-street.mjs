// Optional AGC3 visual overlay. It can neither add collision nor alter original C1.
import {sha} from '../successor-agc2-source.mjs';
export const STREET_SHA='dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c';
const DOMAIN_CONTENT='edc3e3009c515ecaadde19e0e9a6b660434d4582bfa2e5d7d12dd2013b22c0e8';
const TERRAIN_CONTENT='b395c2ed172015eb1a3f74cff2d4603d430a189171806cd3ab050d97342d5896';
const BASE_INDEX='954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da';
const ZIP='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17';
const SOURCE='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
const MATERIAL=Object.freeze({'patched-asphalt-connector-v1':3,'worn-asphalt-frontage-junction-v1':4,'flush-aged-concrete-walkway-v1':6});
const CELLS='[[-11,4],[-11,5],[-10,4],[-10,5],[-9,4],[-9,5]]';
const restrict=(ok,why)=>{if(!ok)throw Error(why);};
function rational(v){
 restrict(typeof v==='string'&&/^-?\d{1,32}(?:\/[1-9]\d{0,31})?$/.test(v),'Street exact rational text');
 const [n,d='1']=v.split('/');
 const m=Number(BigInt(n))/Number(BigInt(d))/100;
 restrict(Number.isFinite(m)&&Math.abs(m)<2000,'Street coordinate outside bounded carrier');
 return m;
}
function localGroundTriangle(tri,x,z){
 const [[ax,ay,az],[bx,by,bz],[cx,cy,cz]]=tri;
 const det=(bz-cz)*(ax-cx)+(cx-bx)*(az-cz);
 if(det===0)return null;
 const u=((bz-cz)*(x-cx)+(cx-bx)*(z-cz))/det,v=((cz-az)*(x-cx)+(ax-cx)*(z-cz))/det,w=1-u-v;
 return Math.min(u,v,w)<-1e-8?null:u*ay+v*by+w*cy;
}
function groundTriangles(ground,tile){
 const c=ground.chunks.find(x=>x.kind===10&&x.sourceHash===tile.sourceHash);
 restrict(c&&c.count===600,'Street attachment requires real verified type-10 draw');
 const origin=c.origin.map(q=>Number(q)/100),v=ground.verts,triangles=[];
 restrict(origin[0]===tile.x*100&&origin[2]===tile.z*100,'Street carrier draw origin');
 for(let i=c.first*7;i<(c.first+c.count)*7;i+=21)
  triangles.push([0,7,14].map(off=>[0,1,2].map(axis=>v[i+off+axis]+origin[axis])));
 return {origin,triangles};
}
export async function stageStreet(bytes,ground,tiles){
 restrict(bytes instanceof Uint8Array&&bytes.length===17928&&await sha(bytes)===STREET_SHA,'Exact supported street source hash missing');
 const pkg=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(bytes));
 restrict(pkg.schema==='STRATA_A00_DEV_RATIONAL_STREET_V1'&&pkg.content_sha256===DOMAIN_CONTENT&&
  pkg.source_ZIP_sha256===ZIP&&pkg.source_tile_sha256===SOURCE&&pkg.source_index_sha256===BASE_INDEX&&
  pkg.terrain_carrier_content_sha256===TERRAIN_CONTENT&&JSON.stringify(pkg.required_closed_terrain_chunks)===CELLS&&
  pkg.natural_terrain_unchanged===true&&pkg.controller_accepted===false&&pkg.has_new_collision===false&&
  pkg.positions_xyz_rational_cm.length===105&&pkg.triangles_with_material.length===177,
  'Street source/model authority mismatch');
 const coords=pkg.positions_xyz_rational_cm.map(v=>{restrict(v.length===3,'XYZ rational street vertex');return v.map(rational);});
 const base=new Map(tiles.map(t=>[t.key,t])),groups=new Map(),closed=new Set(pkg.required_closed_terrain_chunks.map(a=>a.join(',')));
 for(const [ia,ib,ic,tag] of pkg.triangles_with_material){
  const a=coords[ia],b=coords[ib],c=coords[ic];
  restrict(a&&b&&c&&Object.hasOwn(MATERIAL,tag),'Street face index/material input');
  const u=b.map((x,i)=>x-a[i]),v=c.map((x,i)=>x-a[i]);
  const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],l=Math.hypot(...n);
  restrict(l>0.00001&&n[1]/l>.92,'Street degenerate/reversed/steep triangle');
  const lo=[0,2].map(j=>Math.floor((Math.min(a[j],b[j],c[j])+1e-8)/100));
  const hi=[0,2].map(j=>Math.ceil((Math.max(a[j],b[j],c[j])-1e-8)/100)-1);
  const key=lo.join(',');
  restrict(lo[0]===hi[0]&&lo[1]===hi[1]&&closed.has(key),'Street triangle crosses unavailable terrain chunk');
  const tile=base.get(key);
  if(!tile)continue; // omit the complete triangle, never draw over an absent tile
  let g=groups.get(key);
  if(!g){g={...groundTriangles(ground,tile),tile,verts:[],maxDeviation:0};groups.set(key,g);}
  // Independently verify quantized A02 ground at every vertex and interior samples.
  // One centimetre hard limit; GPU-only print plane can clear by 1.4 cm with no collider change.
  for(const [f,h] of [[0,0],[1,0],[0,1],[.5,0],[0,.5],[.5,.5],[1/3,1/3]]){
   const p=a.map((x,i)=>x+u[i]*f+v[i]*h);
   const hits=g.triangles.map(t=>localGroundTriangle(t,p[0],p[2])).filter(y=>y!==null);
   restrict(hits.length>0,'Street decal has no supporting A02 terrain');
   const deviation=Math.max(...hits.map(y=>Math.abs(y-p[1])));
   restrict(deviation<=.0101,'Street does not match original C1 ground within 1cm');
   g.maxDeviation=Math.max(g.maxDeviation,deviation);
  }
  // 14 mm print-plane separation is graphical only and bounded against verified C1.
  for(const v of [a,b,c])g.verts.push(...v.map((x,i)=>x-g.origin[i]+(i===1?.014:0)),...n.map(x=>x/l),MATERIAL[tag]);
 }
 return [...groups].map(([key,g])=>({key,tile:g.tile,data:new Float32Array(g.verts),
   origin:g.origin.map(x=>BigInt(Math.round(x*100))),maxDeviation:g.maxDeviation}));
}
