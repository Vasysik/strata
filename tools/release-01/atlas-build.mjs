// Render-only overview derived from exact, admitted source terrain. No generation.
import {readFile,writeFile} from 'node:fs/promises';
import {resolve} from 'node:path';
import {pathToFileURL,fileURLToPath} from 'node:url';
const root=pathToFileURL(resolve(process.argv[2])+'/');
const raw=async p=>new Uint8Array(await readFile(new URL(p,root)));
const json=async p=>JSON.parse(new TextDecoder().decode(await raw(p)));
const scene=await json('scene.json'), catalog=await json('terrain/catalog.json');
const {openTerrainPages}=await import(new URL('terrain/terrain-stream.mjs',root));
const {openWorldRuntime}=await import(new URL('terrain/world-stream.mjs',root));
const fetcher=async url=>new Response(await readFile(fileURLToPath(url)));
const provider=await openTerrainPages(new URL('terrain/',root),scene.sourceWorld,scene.terrainCatalogSha256,{fetcher});
const world=await openWorldRuntime(await raw('terrain/strata_web.wasm'),{worldId:scene.sourceWorld,manifest:await raw('manifest.bin'),generator:await raw('generator.txt'),parameters:await raw('params.txt')});
const [x0,z0,x1,z1]=catalog.bounds,w=(x1-x0)*10+1,h=(z1-z0)*10+1;
if(w*h>500000)throw Error('Atlas sample budget');
const values=new Array(w*h).fill(null);let count=0;
try{for(let pz=z0;pz<z1;pz+=5)for(let px=x0;px<x1;px+=5){
 const entries=[];
 for(let z=pz;z<Math.min(pz+5,z1);z++)for(let x=px;x<Math.min(px+5,x1);x++){
  const request={cx:BigInt(x),cz:BigInt(z),epoch:catalog.epoch,layer:0},hash=provider.expectedHash(request),bytes=await provider.getTile(request);
  world.verifyTile(request,hash,bytes);entries.push({request,hash,bytes});
 }
 const {physicsTiles}=await provider.projectAdmitted(entries);
 for(const t of physicsTiles){count++;for(let j=0;j<11;j++)for(let i=0;i<11;i++){
  const index=((t.chunk[1]-z0)*10+j)*w+(t.chunk[0]-x0)*10+i,v=t.heights[j*11+i];
  if(values[index]!==null&&values[index]!==v)throw Error('Atlas seam mismatch');values[index]=v;
 }}
}}finally{world.close();}
if(count!==(x1-x0)*(z1-z0)||values.includes(null))throw Error('Incomplete source coverage');
const city=await json('history.json'),plans=await json('city-catalog.json'),transport=await json('transport/source/transport.json');
if(city.source_world!==scene.sourceWorld||plans.contextId!==scene.contextId||city.frames.length!==7||Object.keys(plans.plans).length!==63)throw Error('Atlas context');
const frames=city.frames.map(f=>({epoch:f.epoch,streets:f.towns.flatMap(t=>t.streets.map(s=>s.path_cm.map(p=>[p[0],p[2]]))),lots:f.towns.flatMap(t=>t.lots.map(l=>({rect:l.footprint_cm,abandoned:l.abandoned,use:l.use}))),population:f.towns.reduce((n,t)=>n+t.metrics.population,0)}));
const buildings=Object.values(plans.plans).map(p=>({rect:[p.origin[0]+p.bounds.min[0],p.origin[2]+p.bounds.min[2],p.origin[0]+p.bounds.max[0],p.origin[2]+p.bounds.max[2]],abandoned:p.abandoned,use:p.use,floors:p.floors}));
let min=Infinity,max=-Infinity;for(const y of values){min=Math.min(min,y);max=Math.max(max,y);}
const result={schema:'strata-release-atlas-v1',contextId:scene.contextId,sourceWorld:scene.sourceWorld,citySha256:scene.citySha256,terrainCatalogSha256:scene.terrainCatalogSha256,boundsCm:[x0*10000,z0*10000,x1*10000,z1*10000],w,h,stepCm:1000,tiles:count,min,max,heights:values,frames,buildings,trunk:city.trunk_cm,rail:city.rail_cm,plannedRail:transport.candidate_rail_x_y1000_z_cm.map(p=>[p[0],p[2]]),roadEpoch:city.road_activation_epoch,railEpoch:city.rail_activation_epoch};
await writeFile(new URL('release-atlas.json',root),JSON.stringify(result)+'\n');
console.log('Verified atlas',count,'tiles',values.length,'unique vertices',min,max,provider.stats());
