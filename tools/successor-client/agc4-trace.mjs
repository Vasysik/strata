
import {exactRead} from './successor-agc2-source.mjs';
const RAW='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14',OV='be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2';
export async function prepareCues(url,fetchAsset,variant,wasm){
 const read=async (n,p)=>JSON.parse(new TextDecoder().decode(await exactRead(new URL('./successor-input/'+n,url),8192,p,{fetchAsset})));
 const [a,b]=await Promise.all([read('agc4-landing.json','3969c63264e22f2d05acb4f0e0d3f41144d6a8b5009a9e169e098c8d791bdbfb'),read('agc4-kitchen.json','412dd39469508f5a633c6adf08ddbffa4d8a801bed2996799ca1d18054c89848')]);
 if(a.apartment_geometry.raw_sha256!==OV||b.location.overlay_sha256!==OV||[a,b].some(x=>x.location.geometry_sha256!==RAW||x.decorative_mesh_supplied!==false))throw Error('AGC4 trace is not physically paired');
 const cues=[a,b].map((x,i)=>{const z=x.location.anchor;return {id:x.trace.id,label:i?'Домовая памятка':'Журнал заселения',text:x.trace.text_ru,evidence:'fictional_dev_simulation',pos:[z.xz_numerator_cm[0]/z.xz_denominator,z.floor_y_cm,z.xz_numerator_cm[1]/z.xz_denominator]};});
 return observe=>{
  const found=[];let last=null;
  const choose=()=>{
   const p=observe();if(!p||p.physicsWasmSha!==wasm||p.physicsRevision!==p.gpuRevision||p.windowWest!==-10||![1,2].includes(p.variant)||(variant!==null&&p.variant!==variant)||p.near!==392||!p.grounded||p.recoveries!==0||
   !p.auditedRawHashes.includes(RAW)||!p.contactRawHashes.includes(RAW)||!p.auditedOverlays.includes(OV))return null;
   return cues.find((x,i)=>!found.includes(x.id)&&(!i||p.variant===1)&&Math.hypot(p.feet[0]-x.pos[0],p.feet[2]-x.pos[2])<=26&&Math.abs(p.feet[1]-x.pos[1])<=8);
  };
  return {observe(){},history:()=>last?{trace:last}:null,discovered:()=>found.map(planHash=>({planHash})),canNote:()=>false,canDiscover:()=>!!choose(),discover(){last=choose();if(!last)throw Error('Exact grounded contact required');found.push(last.id)}};
 };
}
