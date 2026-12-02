// Palette drawn from the exact A05 material types; this creates textures, not objects.
import {interiorSha} from './interior-admission.mjs';
export async function authoredInteriorPage(sourceSha){
 if(!/^[a-f0-9]{64}$/.test(sourceSha))throw Error('No authored interior material authority');
 const rgba=new Uint8Array(408*204*4),rough=new Uint8Array(408*204);
 const seed=parseInt(sourceSha.slice(0,8),16)|0;
 const cols=[[110,105,94],[178,168,150],[112,109,96],[121,115,92],[97,76,56],[167,180,167]];
 const noise=(u,v,j)=>{let n=Math.imul(u*17^seed,0x165667b1)^Math.imul(v*13+23,0x1b873593)^Math.imul(j+19,0x85ebca6b);
  n=Math.imul(n^(n>>>16),0x7feb352d);return ((n^(n>>>15))>>>0)/4294967295;};
 const ch=(u,v,j)=>{const x=u/16,y=v/16,ix=Math.floor(x),iy=Math.floor(y),a=x-ix,b=y-iy;
  return noise(ix,iy,j)*(1-a)*(1-b)+noise(ix+1,iy,j)*a*(1-b)+noise(ix,iy+1,j)*(1-a)*b+noise(ix+1,iy+1,j)*a*b;};
 const byte=n=>Math.max(0,Math.min(255,Math.round(n)));
 for(let y=0;y<204;y++)for(let x=0;x<408;x++){
  const j=Math.floor(x/68),u=Math.max(0,Math.min(63,x%68-2)),v=Math.max(0,Math.min(63,y%68-2));
  const w=ch(u,v,j);let tint=(w-.5)*13,gloss=[208,217,210,213,198,143][j];
  if(j===4)tint+=(ch(u,Math.floor(v/7),12)-.5)*18+(u<2||u>61?-10:0); // aged painted timber
  if(j===5){tint+=(w>.75?-6:0)+(w<.29?5:0);gloss+=7*w;}                 // matte enamel
  const i=y*408+x;for(let k=0;k<3;k++)rgba[i*4+k]=byte(cols[j][k]+tint);
  rgba[i*4+3]=255;rough[i]=byte(gloss+(w-.5)*12);
 }
 return {albedo:rgba,roughness:rough,row:2,albedoSha256:await interiorSha(rgba),roughnessSha256:await interiorSha(rough)};
}
