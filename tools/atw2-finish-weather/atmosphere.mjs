// ATW1, read-only presentation of one verified A03 West tile. All times/weather are fictional.
export const CONTEXT='79dca800f5b26597ecb39b7cc487d525a1154a1d662cb798856e8cb0e8b7c17d';
export const WEST='8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7';
export const PLANNING='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0',TERRAIN='c63284433e317fefb6fcf14055c5607ecfab348957570a9278c72cb30b87790f';
const b=(v,a=0,c=1)=>Math.max(a,Math.min(c,v)), mix=(a,c,t)=>a+(c-a)*t,S=t=>t*t*(3-2*t);
const sm=(a,c,t)=>S(b((t-a)/(c-a))), mx=(a,c,t)=>a.map((v,k)=>mix(v,c[k],t));
const hx=a=>Array.from(a,x=>x.toString(16).padStart(2,'0')).join('');
export async function admitWest(bytes){
 if(!(bytes instanceof Uint8Array)||bytes.length!==53860)throw Error('ATW1 source size');
 const raw=bytes.slice(),v=new DataView(raw.buffer);
 if(new TextDecoder().decode(raw.slice(0,8))!=='STRNATD1'||hx(raw.subarray(8,40))!==CONTEXT||
 v.getUint8(40)!==0||v.getUint16(42,true)!==41||v.getBigInt64(44,true)!==-400000n||v.getBigInt64(52,true)!==0n||
 v.getUint32(60,true)!==10000||v.getUint16(64,true)!==32||hx(new Uint8Array(await crypto.subtle.digest('SHA-256',raw)))!==WEST)throw Error('ATW1 unadmitted A03 bytes');
 return function sample(x,z){
  if(![x,z].every(Number.isFinite)||x< -400000||x>0||z<0||z>400000)throw Error('ATW1 outside admitted region');
  const gx=(x+400000)/10000,gz=z/10000,i=Math.min(39,Math.floor(gx)),j=Math.min(39,Math.floor(gz)),u=gx-i,w=gz-j;
  // Same b--c diagonal as ground. No local random seed or page-boundary state.
  let ids,weights;if(u+w<=1){ids=[j*41+i,j*41+i+1,(j+1)*41+i];weights=[1-u-w,u,w]}
  else {ids=[j*41+i+1,(j+1)*41+i,(j+1)*41+i+1];weights=[1-w,1-u,u+w-1]}
  const val=(offset,fn)=>ids.reduce((s,id,k)=>s+weights[k]*v[fn](68+32*id+offset,true),0);
  return {x,z,moisture:val(14,'getUint16'),rainIndex:val(20,'getUint16'),heightCm:val(0,'getInt32'),source:WEST};
 }
}
const seed=parseInt(CONTEXT.slice(0,8),16)|0;
function rnd(i,j,k){let h=Math.imul(i,0x68e31da4)^Math.imul(j,0xb5297a4d)^Math.imul(k,0x1b56c4e9)^seed;
 h=Math.imul(h^(h>>>16),0x7feb352d);h=Math.imul(h^(h>>>15),0x846ca68b);return ((h^(h>>>16))>>>0)/4294967296;}
function noise(x,z,clock){
 const i=Math.floor(x),j=Math.floor(z),k=Math.floor(clock),u=S(x-i),v=S(z-j),t=S(clock-k);
 const plane=k=>mix(mix(rnd(i,j,k),rnd(i+1,j,k),u),mix(rnd(i,j+1,k),rnd(i+1,j+1,k),u),v);
 return mix(plane(k),plane(k+1),t);
}
function atmosphereAt(s,m){
 const moist=b(s.moisture/1000),weight=b(s.rainIndex/24); // explicit artistic mappings of A03 indices
 const x=s.x/350000+m/320,z=s.z/350000-m/510;
 const vapor=.72*noise(x,z,m/440)+.28*noise(x*2.7+.3,z*2.7-1.6,m/165);
 const cloud=sm(.25,.79,vapor+.18*(moist-.5)+.07*(weight-.5));
 return {cloud,precipitation:sm(.68,.95,cloud)*sm(.36,.78,moist+.13*weight)};
}
export function deriveWeather(s,minute){
 if(s?.source!==WEST||![s.x,s.z,s.moisture,s.rainIndex,s.heightCm,minute].every(Number.isFinite)||minute<0||minute>5200000)throw Error('ATW1 invalid climate/time');
 const hour=(minute%1440)/60,angle=(hour-6)*Math.PI/12,elev=.74*Math.sin(angle);
 const sun=b(elev),day=sm(-.13,.14,elev),warm=(1-sm(.06,.55,sun))*day;
 const {cloud,precipitation}=atmosphereAt(s,minute);
 let wet=0,ws=0;for(let i=0;i<13;i++){const w=Math.exp(-i*.23);wet+=atmosphereAt(s,minute-i*15).precipitation*w;ws+=w}
 wet=b(wet/ws*1.22);
 const m=b(s.moisture/1000),fog=.00038+.00145*cloud+.0041*precipitation+.0019*m*(1-sm(.03,.31,Math.abs(elev)))*(.35+cloud);
 const direct=sun*(1-.89*cloud), skyDay=mx(mx([.47,.66,.82],[.83,.56,.42],warm*.82),[.57,.62,.65],cloud*.96);
 const sky=mx(mx([.075,.111,.177],[.095,.12,.15],cloud),skyDay,day);
 const ambient=mx([.020,.030,.052],mx([.40,.49,.59],[.52,.55,.57],cloud),day);
 const beam=mx([1.13,.99,.78],[1.24,.57,.29],warm).map(k=>k*direct);
 const sunDir=[Math.cos(angle),elev,-.40];const l=Math.hypot(...sunDir);
 return {minute,hour,cloud,precipitation,wet,fog,direct,day,sky,ambient,beam,sunDir:sunDir.map(k=>k/l),electricEmission:0};
}
// No sources are granted power by weather or clock. Only the source-labelled exposed pavement gets film.
export const filmFor=(w,role,up)=>role==='road'?w.wet*sm(.56,.95,up):0;
export const naturalWindow=(w,inwardM,outsideRectM)=>w.day*(1-sm(.07,1.35,inwardM))*(1-sm(.02,.48,outsideRectM))*(inwardM>=0?1:0);
