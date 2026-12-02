// Draw only a source-authored, original-terrain-conforming road statically for this window.
// This layer does not add or change any physical collider.
import {sha} from './successor-agc2-source.mjs';
import {CUT} from './west-unified-source.mjs';
const GUARD=(v,m)=>{if(!v)throw Error(m)};
const rational=s=>{
 GUARD(typeof s==='string'&&/^-?\d{1,32}(?:\/[1-9]\d{0,31})?$/.test(s),'Exact XYZ road coordinate');
 const [a,b='1']=s.split('/'),v=Number(BigInt(a))/Number(BigInt(b))/100;
 GUARD(Number.isFinite(v)&&Math.abs(v)<2000,'Road lies outside supported bounds');return v;
};
function yUnder(tri,x,z){
 const [[ax,ay,az],[bx,by,bz],[cx,cy,cz]]=tri,det=(bz-cz)*(ax-cx)+(cx-bx)*(az-cz);
 if(Math.abs(det)<1e-9)return null;
 const u=((bz-cz)*(x-cx)+(cx-bx)*(z-cz))/det,v=((cz-az)*(x-cx)+(ax-cx)*(z-cz))/det,w=1-u-v;
 return Math.min(u,v,w)<-1e-8?null:u*ay+v*by+w*cy;
}
function actualTerrain(ground,cut,tile){
 const replaced=cut&&tile.key==='-9,5',scene=replaced?cut:ground;
 const c=scene.chunks.find(b=>replaced?b.kind==='hillside-cut'&&b.sourceHash===CUT:b.kind===10&&b.sourceHash===tile.sourceHash);
 GUARD(c&&(replaced?c.count===816:c.count===600),'Road support requires actual current GPU terrain range');
 const origin=c.origin.map(q=>Number(q)/100),v=scene.verts,triangles=[];
 GUARD(origin[0]===tile.x*100&&origin[2]===tile.z*100,'Road support tile origin differs');
 for(let i=c.first*7;i<(c.first+c.count)*7;i+=21)
  triangles.push([0,7,14].map(n=>[0,1,2].map(j=>v[i+n+j]+origin[j])));
 return {origin,triangles,terrainHash:c.sourceHash};
}
export async function projectWestPaving(streets,input,ground,cut){
 const meshes=[],active=new Map(input.tiles.map(t=>[t.key,t]));
 for(const spec of streets){
  GUARD(spec.bytes instanceof Uint8Array&&spec.bytes.length<=2*1024*1024&&await sha(spec.bytes)===spec.sha,'Exact authored road package required');
  const p=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(spec.bytes));
  const validated=spec.validate(p);
  const {positions,faces,allowTiles,materials}=validated;
  GUARD(positions.length>0&&faces.length>0&&positions.length<10000&&faces.length<18000,'Independent bounded road vertices and faces required');
  const coords=positions.map(v=>{GUARD(v.length===3,'Exact road XYZ triple');return v.map(rational)}),groups=new Map();
  for(const [ia,ib,ic,tag] of faces){
   const a=coords[ia],b=coords[ib],c=coords[ic];
   GUARD(a&&b&&c&&Object.hasOwn(materials,tag),'Road source triangle or material index');
   const u=b.map((v,i)=>v-a[i]),v=c.map((v,i)=>v-a[i]);
   const n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],len=Math.hypot(...n);
   GUARD(len>1e-7&&n[1]/len>.90,'Road overlay must have upward terrain-coincident triangles');
   const lo=[0,2].map(j=>Math.floor((Math.min(a[j],b[j],c[j])+1e-8)/100)),hi=[0,2].map(j=>Math.ceil((Math.max(a[j],b[j],c[j])-1e-8)/100)-1),key=lo.join(',');
   GUARD(lo[0]===hi[0]&&lo[1]===hi[1]&&allowTiles.has(key),'Road faces must be clipped to exact original owner tile');
   if(!active.has(key))continue;
   let g=groups.get(key);
   if(!g){g={...actualTerrain(ground,cut,active.get(key)),data:[],maxDeviation:0,min:[Infinity,Infinity,Infinity],max:[-Infinity,-Infinity,-Infinity]};groups.set(key,g)}
   for(const [f,h] of [[0,0],[1,0],[0,1],[.5,0],[0,.5],[.5,.5],[1/3,1/3]]){
    const q=a.map((e,j)=>e+u[j]*f+v[j]*h);
    const values=g.triangles.map(r=>yUnder(r,q[0],q[2])).filter(y=>y!==null);
    GUARD(values.length>0,'Paved route triangle has no actual active support');
    const delta=Math.max(...values.map(y=>Math.abs(y-q[1])));
    GUARD(delta<=.0101,'Original paved road or edited terrain separated over 1cm');
    g.maxDeviation=Math.max(g.maxDeviation,delta);
   }
   for(const q of [a,b,c]){
    const z=q.map((x,i)=>x-g.origin[i]+(i===1?.014:0));
    for(let i=0;i<3;i++){g.min[i]=Math.min(g.min[i],z[i]);g.max[i]=Math.max(g.max[i],z[i]);}
    g.data.push(...z,...n.map(x=>x/len),materials[tag]);
   }
  }
  for(const r of groups.values())meshes.push({...r,data:new Float32Array(r.data),origin:r.origin.map(q=>BigInt(Math.round(q*100))),sourceHash:spec.sha,domain:spec.domain});
 }
 return meshes;
}
