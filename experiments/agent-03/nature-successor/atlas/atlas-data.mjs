// Display adapter only. No generator, terrain smoothing, water reconstruction or fake overlays.
import { REGION_CM } from "../region-ground.mjs";
export const MIN_RX = -2474993, MAX_RX = 2474992;
export const TILE_PIXELS=256, STEP=10000, SIDE=41;
export const key=(x,z)=>x+","+z;
export const inDomain=n=>Number.isSafeInteger(n)&&n>=MIN_RX&&n<=MAX_RX;
const bound=(v,a,b)=>Math.max(a,Math.min(v,b));
const origin=rx=>rx*REGION_CM;
export function visible(cam,w,h,halo=0){
  const lo=(v,d)=>Math.max(MIN_RX,Math.floor((v-d/2-halo)/REGION_CM));
  // right/bottom viewport boundary excluded (shrinking by 1 cm would skip sub-cm slivers).
  const hi=(v,d)=>Math.min(MAX_RX,Math.ceil((v+d/2+halo)/REGION_CM)-1);
  const a=[];for(let z=lo(cam.z,h*cam.s);z<=hi(cam.z,h*cam.s);z++)
    for(let x=lo(cam.x,w*cam.s);x<=hi(cam.x,w*cam.s);x++)a.push([x,z]);
  const dist=p=>(origin(p[0])+REGION_CM/2-cam.x)**2+(origin(p[1])+REGION_CM/2-cam.z)**2;
  return a.sort((a,b)=>dist(a)-dist(b)||a[1]-b[1]||a[0]-b[0]);
}
export function camera(cam,w,h){
  const m=Math.max(w,h,1), s=bound(cam.s,REGION_CM/(2*m),REGION_CM*3/m);
  const clamp=(v,d)=>bound(v,origin(MIN_RX)+d*s/2,origin(MAX_RX+1)-d*s/2);
  return {x:clamp(cam.x,w),z:clamp(cam.z,h),s};
}
export function worldAt(c,w,h,px,py){return [c.x+(px-w/2)*c.s,c.z+(py-h/2)*c.s]}
export function zoomAt(c,w,h,f,px=w/2,py=h/2){
  const [x,z]=worldAt(c,w,h,px,py),s=camera({...c,s:c.s*f},w,h).s;
  return camera({x:x-(px-w/2)*s,z:z-(py-h/2)*s,s},w,h);
}
function stencil(x,z){
  const i=Math.floor(z/STEP)*SIDE+Math.floor(x/STEP),u=x%STEP,v=z%STEP;
  return u+v<=STEP?[i,i+1,i+SIDE,STEP-u-v,u,v]:[i+1,i+SIDE,i+SIDE+1,STEP-v,STEP-u,u+v-STEP];
}
function view(raw){
  if(!(raw instanceof Uint8Array)||raw.length!==68+32*SIDE*SIDE)throw Error("bad A03 sample array");
  return new DataView(raw.buffer,raw.byteOffset,raw.byteLength);
}
// Corresponds to MapTile::ground at integer cm (including Euclidean floor and exact diagonal).
export function groundAt(raw,x,z){
  if(![x,z].every(v=>Number.isSafeInteger(v)&&v>=0&&v<REGION_CM))throw RangeError("outside half-open region");
  const d=view(raw),[a,b,c,wa,wb,wc]=stencil(x,z),off=i=>68+i*32;
  const cells=[a,b,c].map(i=>({h:d.getInt32(off(i),true),w:d.getInt32(off(i)+4,true),k:d.getUint8(off(i)+30),f:d.getUint8(off(i)+31)}));
  const h=cells[0].h*wa+cells[1].h*wb+cells[2].h*wc;
  const lake=cells.find(c=>(c.k===1||c.k===4)&&c.w>c.h);
  return {heightCm:Math.floor(h/STEP),standingWater:!!lake&&h<lake.w*STEP,
    channelCandidate:cells.some(c=>c.k===2||c.k===3),flags:cells.reduce((v,c)=>v|c.f,0)};
}
const palette=[[-250,59,76,77],[0,88,107,96],[200,113,130,104],[400,134,145,116],
               [600,164,162,130],[800,180,167,140],[1100,201,187,160],[1500,222,215,193]];
function tint(m){let i=1;while(i<palette.length-1&&m>palette[i][0])i++;
  const a=palette[i-1],b=palette[i],t=bound((m-a[0])/(b[0]-a[0]),0,1);
  return [a[1]+(b[1]-a[1])*t,a[2]+(b[2]-a[2])*t,a[3]+(b[3]-a[3])*t];
}
// Colors/contours are cartographic style. Interpolate the actual A03 triangles, not a second field.
export function reliefPixels(page){
  const pos=page.localPositionsCm,r=new Uint8ClampedArray(TILE_PIXELS*TILE_PIXELS*4),k=REGION_CM/TILE_PIXELS;
  for(let py=0,j=0;py<TILE_PIXELS;py++)for(let px=0;px<TILE_PIXELS;px++,j+=4){
    const x=(px+.5)*k,z=(py+.5)*k,[a,b,c,wa,wb,wc]=stencil(x,z);
    const ha=pos[a*3+1],hb=pos[b*3+1],hc=pos[c*3+1];
    const flipped=x%STEP+z%STEP>STEP,dx=(flipped?hc-hb:hb-ha)/STEP,dz=(hc-ha)/STEP;
    // On the second triangle [b,c,d], dz is d-b (hc-ha), dx is d-c (hc-hb).
    const h=(ha*wa+hb*wb+hc*wc)/STEP,mag=Math.hypot(dx,dz),rgb=tint(h/100);
    const lighting=bound(((.45*dx+.62*dz+0.64)/Math.hypot(dx,1,dz)-.64)*100,-34,32);
    const interval=2500, nearest=Math.abs(h-Math.round(h/interval)*interval);
    const line=mag>.002?1-bound(nearest/(mag*k*.8+1),0,1):0;
    for(let a=0;a<3;a++)r[j+a]=rgb[a]+lighting-line*(Math.round(h/interval)%4===0?37:16);
    r[j+3]=255;
  }
  return r;
}
// Subtract the exact integer origin before converting rational shorelines to display doubles.
export function vectorWater(page){
  const data=JSON.parse(new TextDecoder().decode(page.waterBytes)),[ox,oz]=page.originCm;
  const relative=(n,d,o)=>Number(BigInt(n)-o*BigInt(d))/d;
  const xy=data.vertices_rational_cm.map(([x,z,d])=>[relative(x,d,ox),relative(z,d,oz)]);
  return {xy,faces:data.triangles,edges:data.channel_edges.map(([x,y,z,ex,ey,ez,width,flow,kind,flags])=>
    [x-Number(ox),z-Number(oz),ex-Number(ox),ez-Number(oz),width,flow,kind,flags])};
}

