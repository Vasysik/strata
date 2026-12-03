import {candidate as oldCandidate,inTransferRange as oldGate} from './west-handoffs-v2.mjs';
// Original A03 street centerlines for six physical overlap gates, metres. Each
// serves both directions. Diagonal approach band uses perpendicular metres.
const gates=[
 [-11,-10,-975,450,0],[-12,-11,-1010,460,-1],[-12,-11,-1010,490,1],
 [-11,-10,-975,500,0],[-10,-9,-905,455,-1],[-10,-9,-905,450,0],
];
const overlap=(x,z)=>x>=-924.69&&x<=-900.35&&z>=400.35&&z<=400.49;
const exact=(w,x,dx,z,mat,g,dz,commit)=>{
 if(mat!==1||g!==1)return null;
 if(w===-10&&x>=-924.69&&x<=-900.35&&dz<-.005&&z>=400.35&&z<=409)
  return !commit||overlap(x,z)?-8:null;
 if(w===-8&&x>=-924.69&&x<=-900.35&&dz>.005&&z>=400&&z<=400.49)
  return !commit||overlap(x,z)?-10:null;
 if(w===-8)return null;
 for(const [a,b,gx,gz,slope] of gates){
  if(w!==a&&w!==b)continue;
  const dir=w===a?1:-1,t=(x-gx)*dir;
  if(dx*dir<.01||Math.abs(z-gz-(x-gx)*slope)/Math.hypot(slope,1)>1.65)continue;
  if(t>=(commit?0:-7)&&t<=3.9)return w===a?b:a;
 }
 return null;
};
export function candidate(w,x,dx,z,mat,g,dz){return exact(w,x,dx,z,mat,g,dz,false)??oldCandidate(w,x,dx,z,mat,g,dz);}
export function inTransferRange(from,to,x,z,mat,g,dx,dz){return exact(from,x,dx,z,mat,g,dz,true)===to||oldGate(from,to,x,z,mat,g,dx,dz);}
export function nearSeam(w,x,z,dx,dz){return (w===-10||w===-8)&&x>=-925.5&&x<=-899.5&&z>=399.3&&z<=403&&Math.abs(dz)>.005;}
export function waitPair(w,wanted,x,z){return ((w===-10&&wanted===-8)||(w===-8&&wanted===-10))&&overlap(x,z);}
export const atNewGate=(w,x,dx,z,mat,g,dz)=>exact(w,x,dx,z,mat,g,dz,true)!==null;
