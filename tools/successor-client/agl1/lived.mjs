/* Lived-in west: all positions are real source world centimetres, never camera props. */
import {sha,exactRead} from './successor-agc2-source.mjs';
const CLUES='18f9fbd78f74903f245c35c306b9435a54a13b26ec5ea1f3ecb519abde5bd107',COURT='b692a8c8ab4ea8e1aa6e25112393e5bca2a2c68668ee8a014dbfa9fbd2ae455c';
const check=(g,m)=>{if(!g)throw Error('AGL1 '+m)};
const ordered=o=>Array.isArray(o)?o.map(ordered):(o!==null&&typeof o==='object'?Object.fromEntries(Object.keys(o).sort().map(k=>[k,ordered(o[k])])):o);
const sum=o=>sha(new TextEncoder().encode(JSON.stringify(ordered(o))));
const xyz=a=>[a[0]/1e6,a[2]/1e6,a[1]/1e6];
const parse=b=>JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(b));
function box(p){const v=p.corners_xz_numerator_cm,x=v.map(q=>q[0]/1e6),z=v.map(q=>q[1]/1e6),[y,Y]=p.y_range_cm;
 let b=[Math.min(...x),y,Math.min(...z),Math.max(...x),Y,Math.max(...z)];check(p.xz_denominator===1e6&&v.length===4&&
 new Set(v.map((q,i)=>x[i]+','+z[i])).size===4&&x.every(k=>k===b[0]||k===b[3])&&z.every(k=>k===b[2]||k===b[5]),'non-rectangular room');return b;}
function struck(p,q,b){let near=0,far=1;for(let i=0;i<3;i++){const d=q[i]-p[i];if(d===0){if(p[i]<b[i]||p[i]>b[i+3])return false;continue;}
 const u=(b[i]-p[i])/d,v=(b[i+3]-p[i])/d;near=Math.max(near,Math.min(u,v));far=Math.min(far,Math.max(u,v));if(near>far)return false;}return true;}
export function livedLoader(url,fetchAsset){
 let data;const memo=new Map();
 return async input=>{
  if(!input.fixed.length)return null;
  data??=Promise.all([['lived-clues.json',CLUES],['lived-court.json',COURT]].map(async([n,h])=>parse(await exactRead(new URL('./successor-input/'+n,url),16384,h,{fetchAsset}))));
  const [rec,court]=await data,home=input.fixed[0],h=home.record,t=rec.inspections.find(p=>p.parcel_id===h.parcel_id),base=input.buildings.find(b=>b.parcel===h.parcel_id);
  check(input.fixed.length===1&&rec.schema==='WEST_LIVED_INSPECTIONS_V1'&&t?.source.base_sha256===base?.sourceHash&&t.source.overlay_sha256===home.pin.sha&&home.pin.west===input.west,'source/revision pairing');
  if(memo.has(home.pin.sha))return memo.get(home.pin.sha);
  const a=t.placement,own=h.raw_development_collision_solids,old=base.model.raw_development_collision_solids;
  check(a.denominator===1e6&&a.floor===1&&a.fixture_sha256===await sum(own[a.fixture_index])&&own[a.fixture_index].role===a.fixture_role&&t.fictional_trace.historical_occupant_claim===false,'source fixture');
  const leaves=h.doors,gate=leaves.find(d=>d.door_id===a.room_door_id);
  check(gate?.name===a.room_id&&leaves.every(d=>d.default_state==='open'&&d.fixed_states_only),'no inferred door/room state');
  const removed=new Set(h.removed_collider_record_sha256),kept=(await Promise.all(old.map(async p=>removed.has(await sum(p))?null:p))).filter(Boolean);
  check(old.length-kept.length===4,'superseded deck count');
  const boxes=[...own,...kept,...leaves.flatMap(d=>d.state_payloads.open.raw_development_collision_solids)].map(box);
  const anchor=xyz(a.anchor_xzy_numerator_cm),stance=xyz(a.stance_xzy_numerator_cm),deck=boxes[a.deck_index];
  check(deck[4]===stance[1]&&own[a.deck_index].role==='bearing-deck-with-framed-core','floor support');
  const outside=court.parcel===h.parcel_id?court:null;
  if(outside)check(court.schema==='STRATA_DEV_CYL1'&&court.source_sha256.house===home.pin.sha&&court.door===home.pin.front&&court.objects.map(o=>o.role).join(':')==='rest-seat:margin-patch:door-luminaire'&&court.objects[2].operation==='off'&&court.objects[2].supply==='unverified'&&court.no_wire,'false exterior admission');
  const token={t,a,anchor,stance,deck,boxes,west:input.west,count:home.pin.count,court:outside};memo.set(home.pin.sha,token);return token;
 };
}
export function localSight(k,p){
 if(!k||!p||!p.accepted||!p.grounded||p.crouch||p.recoveries!==0||p.prisms!==k.count||p.west!==k.west)return null;
 const feet=p.feet,s=k.stance,d=k.deck;
 if(Math.abs(feet[1]-s[1])>2||Math.hypot(feet[0]-s[0],feet[2]-s[2])>28||feet[0]-30<d[0]||feet[0]+30>d[3]||feet[2]-30<d[2]||feet[2]+30>d[5])return null;
 const eye=[feet[0],feet[1]+163,feet[2]],a=k.anchor,v=a.map((n,i)=>n-eye[i]),len=Math.hypot(...v);
 if(!Number.isFinite(len)||len>160||len<1)return null;
 const dir=[Math.sin(p.yaw)*Math.cos(p.pitch),Math.sin(p.pitch),-Math.cos(p.yaw)*Math.cos(p.pitch)];
 if(v.reduce((n,x,i)=>n+x*dir[i],0)<len*.94)return null;
 for(let i=0;i<k.boxes.length;i++)if(struck(eye,a,k.boxes[i])!==(i===k.a.fixture_index))return null;
 return {id:k.t.inspection_id,title:k.t.fictional_trace.title_ru,body:k.t.fictional_trace.text_ru,place:k.court?'Кухня':'Кладовая'};
}
export function audited(k,gpu,revision){
 if(!k)return false;
 const a=k.a,t=k.t,rows=gpu.batches,one=f=>rows.filter(f).length===1;
 check(gpu.sourceCatalog.rawHashes.includes(t.source.base_sha256)&&one(b=>b.kind==='successor-interior-static'&&b.sourceOverlaySha256===t.source.overlay_sha256&&b.interiorRevision===revision)&&one(b=>b.doorId===a.room_door_id&&b.sourceOverlaySha256===t.source.overlay_sha256&&b.interiorRevision===revision&&b.doorState==='open')&&one(b=>b.kind==='agl1-household-mark'&&b.sourceHash===t.inspection_id)&&(!k.court||one(b=>b.kind==='agl1-frontage'&&b.sourceHash===COURT)),'absent current mark, room leaf or fixture');return true;
}
let colors;
async function page(){if(!colors)colors=(async()=>{
 const c=[[66,63,54],[204,191,155],[110,105,73],[71,74,45],[116,113,102],[65,62,55]],albedo=new Uint8Array(408*204*4),roughness=new Uint8Array(408*204);
 for(let y=0;y<204;y++)for(let x=0;x<408;x++){const i=y*408+x,p=c[x/68|0],d=((x*7+y*13)%11)-5;
 albedo.set([p[0]+d,p[1]+d,p[2]+d,p[0]===0?0:255],i*4);roughness[i]=210+d;}
 return {row:2,albedo,roughness,albedoSha256:await sha(albedo),roughnessSha256:await sha(roughness)};})();return colors;}
function geom(origin){let v=[],min=[Infinity,Infinity,Infinity],max=[-Infinity,-Infinity,-Infinity];
 function tri(a,b,c,mat){const u=b.map((v,i)=>v-a[i]),w=c.map((v,i)=>v-a[i]);const n=[u[1]*w[2]-u[2]*w[1],u[2]*w[0]-u[0]*w[2],u[0]*w[1]-u[1]*w[0]],l=Math.hypot(...n);check(l>1e-8,'zero area');for(const q of [a,b,c]){const p=q.map((x,j)=>(x-origin[j])/100);p.forEach((x,j)=>{min[j]=Math.min(min[j],x);max[j]=Math.max(max[j],x)});v.push(...p,...n.map(x=>x/l),mat);}}
 function quad(a,b,c,d,m){tri(a,b,c,m);tri(a,c,d,m);}
 function cube(x,y,z,X,Y,Z,m){const q=[[x,y,z],[X,y,z],[X,y,Z],[x,y,Z],[x,Y,z],[X,Y,z],[X,Y,Z],[x,Y,Z]];for(const f of [[0,1,2,3],[7,6,5,4],[4,5,1,0],[1,5,6,2],[2,6,7,3],[3,7,4,0]])quad(...f.map(i=>q[i]),m);}
 return {tri,quad,cube,done:()=>({data:Float32Array.from(v),min,max,origin:origin.map(BigInt)})};}
function marks(k,origin){const g=geom(origin),[x,y,z]=k.anchor;
 // Entirely supported by the exact target tabletop/shelf, just above the existing face.
 if(k.court){for(let i=0;i<5;i++){let xx=x-10+i*4;g.cube(xx,y+.14,z-.8,xx+.6,y+.23,z+2,1);if(i%2===0)g.cube(xx+.8,y+.14,z+.9,xx+2.6,y+.23,z+1.4,1);}}
 else{for(let i=0;i<3;i++){const xx=x-11+i*8;g.cube(xx,y+.1,z-2.6,xx+6,y+.22,z+1.6,2);g.cube(xx+.8,y+.23,z-.8,xx+4.1,y+.31,z-.35,1);}}
 return g.done();}
function verge(k,origin){const g=geom(origin),p=k.court.objects[1],f=k.court.objects[2],[x,z]=p.xz_cm,y=p.ground_y_cm;
 check(p.form==='uncut-herb-margin'&&p.natural_sample.height_cm===y&&p.natural_sample.moisture_permille===724&&p.height_cm===65&&p.footprint_xz_cm[0]===x-54,'verge admission');
 for(let i=0;i<51;i++){const xx=x+((i*37)%95)-47,zz=z+((i*53)%89)-44,h=24+(i*17)%42,w=1.5+(i%3)*.65,b=[xx-w,y,zz],c=[xx+w,y,zz],t=[xx+(i%5)-2,y+h,zz+3];g.tri(b,c,t,3+i%2);g.tri(c,b,t,3+i%2);}
 const [fx,fy,fz]=f.xyz_cm,[dx,dy,dz]=f.size_cm;
 // Frontage fixture is above standing reach. No light, wire, use prompt or hidden collider.
 g.cube(fx-dx/2,fy-dy/2,fz-dz/2,fx+dx/2,fy+dy/2,fz+dz/2,6);g.cube(fx+dx/2-.4,fy-dy*.31,fz-dz*.36,fx+dx/2+.03,fy+dy*.31,fz+dz*.36,5);
 return g.done();}
export async function attachLived(base,k){
 if(!k)return base;
 const id=k.t.inspection_id,origin=[Math.floor(k.stance[0]/10000)*10000,0,Math.floor(k.stance[2]/10000)*10000],parts=[[marks(k,origin),'agl1-household-mark',id]];
 if(k.court)parts.push([verge(k,origin),'agl1-frontage',COURT]);
 const chunks=[...base.chunks],pages=[...base.atlas.pages,await page()],verts=new Float32Array(base.verts.length+parts.reduce((s,[x])=>s+x.data.length,0));verts.set(base.verts);let off=base.verts.length;
 for(const [{data,origin,min,max},kind,sourceHash] of parts){chunks.push({origin,min,max,slot:chunks.length,first:off/7,count:data.length/7,near:true,materialPage:pages.length,kind,sourceHash});verts.set(data,off);off+=data.length;}
 check(verts.byteLength<=8*1024*1024&&pages.length<=32&&chunks.length<=(k.court?57:133),'GPU working-set cap');return {...base,verts,chunks,sourceHashes:chunks.map(c=>c.sourceHash),atlas:{...base.atlas,pages}};
}
