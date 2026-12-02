// AGC2 art direction only. Source epoch selects construction palettes, not a decay event.
const palette={
 housing:[[107,104,89],[172,163,141],[71,70,62],[94,101,98],[116,113,99],[117,107,91]],
 workshop:[[106,91,77],[144,116,97],[59,67,65],[119,116,99],[121,101,84],[107,107,93]],
 public:[[109,105,92],[168,157,137],[69,74,68],[115,116,104],[103,102,90],[131,120,102]],
};
const ground=[[103,100,77],[105,108,80],[77,77,69],[88,83,72],[104,96,79],[131,122,103]];
const clamp=x=>Math.min(255,Math.max(0,Math.round(x)));
const mix=(a,b,t)=>a+(b-a)*t;
const ease=t=>t*t*(3-2*t);
const edge=x=>Math.min(x,1-x);
const bytes=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),v=>v.toString(16).padStart(2,'0')).join('');
const cache=new Map();
export function weatherPage(hash,decision=null){
 const {purpose,source_epoch:epoch}=decision??{purpose:'terrain',source_epoch:0};
 if(!/^[a-f0-9]{64}$/.test(hash)||(purpose!=='terrain'&&!Object.hasOwn(palette,purpose))||
    !Number.isSafeInteger(epoch)||epoch<0)throw Error('AGC2 weather material context');
 const key=hash+':'+purpose+':'+epoch;
 if(cache.has(key))return cache.get(key);
 const promise=make(hash,purpose,epoch).catch(error=>{cache.delete(key);throw error;});
 if(cache.size>=40)cache.delete(cache.keys().next().value);
 cache.set(key,promise);return promise;
}
async function make(hash,purpose,epoch){
 const salt=parseInt(hash.slice(0,8),16)|0, earth=purpose==='terrain';
 const colors=earth?ground:palette[purpose];
 const rgba=new Uint8Array(408*204*4),rough=new Uint8Array(408*204);
 function dot(x,y,k){
  let h=Math.imul(x^salt,0x68e31da4)^Math.imul(y+101,0xb5297a4d)^Math.imul(k+13,0x1b56c4e9);
  h=Math.imul(h^(h>>>16),0x7feb352d);return ((h^(h>>>15))>>>0)/4294967295;
 }
 function noise(u,v,n,k){
  const x=Math.floor(u*n),y=Math.floor(v*n), tx=ease(u*n-x),ty=ease(v*n-y),at=(a,b)=>dot((a+n)%n,(b+n)%n,k);
  return mix(mix(at(x,y),at(x+1,y),tx),mix(at(x,y+1),at(x+1,y+1),tx),ty);
 }
 // Render uses row 2. Give every ABI row legal padded texels without pixel-noise filler.
 for(let y=0;y<204;y++)for(let x=0;x<408;x++){
  const j=x/68|0,row=y/68|0,U=Math.max(0,Math.min(63,x%68-2)),V=Math.max(0,Math.min(63,y%68-2));
  const u=(U+.5)/64,v=(V+.5)/64, n=noise(u,v,4,j), fine=noise(u,v,12,j+9), grit=dot(U,V,j+21)-.5;
  let tone=(n-.5)*8+(fine-.5)*6+grit*3,c=[0,0,0],r=214;
  if(earth){const s=noise(u,v,7,31),pebble=dot(U,V,42)>.986;
   tone=(s-.5)*14+(fine-.5)*8+(pebble?14:grit*4);
   if(j===2||j===3){const patch=noise(u,v,3,73);tone+=(patch>.67?-13:0)+(patch<.27?10:0);}
   if(j===5&&edge(v)<.021)tone-=22;c=[(n-.5)*8,(n-.5)*10,(n-.5)*4];r=242;
  }else if(j===0||j===4){
   const damp=noise(u,v,4,43)*noise(u,v,13,44);
   tone-=damp*(j===4?33:19);c=[-damp*4,damp*4,-damp*9];r=230-damp*38;
  }else if(j===1){
   const joints=edge(v)<.022||((purpose==='housing'||purpose==='public')&&edge(u)<.026);
   const shoulder=edge(v)<.041||((purpose==='housing'||purpose==='public')&&edge(u)<.041);
   // Streaks are elongated, not isotropic screen grain. Epoch families differ in finish tint.
   const run=Math.max(0,noise(u,.2*v,13,47)-.48)*Math.max(0,v-.16);
   tone+=(epoch%5-2)*1.8-run*42+(joints?-27:shoulder?6:0);
   if(purpose==='workshop'){
    const band=v*7, brickU=(u*4+(Math.floor(band)%2)*.5)%1;
    if(edge(band%1)<.05||edge(brickU)<.025)tone+=18;else tone-=noise(u,v,8,50)*7;
   }
   c=[(epoch%3-1)*2+run*4,-run*8,-run*11];r=222-run*30;
  }else if(j===2){
   const lap=edge(u)<.027;
   tone+=(fine-.5)*8+(lap?-14:0);r=190;
  }else if(j===3){
   const ridge=edge((u*5)%1), rust=Math.pow(Math.max(0,noise(u,v,6,56)-.35),2)*3;
   tone+=ridge<.07?-18:ridge<.14?9:0;
   c=[rust*70,-rust*20,-rust*44];r=168+rust*38;
  }
  const i=y*408+x,o=i*4;
  for(let k=0;k<3;k++)rgba[o+k]=clamp(colors[j][k]+tone+c[k]+(row-2)*3);
  rgba[o+3]=255;rough[i]=clamp(r+(fine-.5)*21);
 }
 return {albedo:rgba,roughness:rough,row:2,albedoSha256:await bytes(rgba),roughnessSha256:await bytes(rough)};
}
