import {pondPacket,verifyActive} from '../pond-bridge.mjs';
import {verifyWestActive} from '../west-source-v2.mjs';
import * as gates from '../pond-handoffs.mjs';
import {sha} from '../successor-agc2-source.mjs';
const need=(v,m)=>{if(!v)throw Error(m)};
const hashes=['8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7','08c8f8573d3cee36028b6fa09117b5237dc079fc35665c690adde27f4cd772a4','184350c58919f86c0de93b6af43eade7e1dbea2418c0dd4b5a181e7fed82d241'];
const ask=()=>new Promise((yes,no)=>{const w=new Worker(new URL('./frontier-page-worker.mjs',import.meta.url),{type:'module'});
 const t=setTimeout(()=>{w.terminate();no(Error('Western generator timed out'))},30000);
 w.onmessage=({data})=>{clearTimeout(t);w.terminate();if(data.error)no(Error(data.error));else yes(data.bytes)};
 w.onerror=e=>{clearTimeout(t);w.terminate();no(Error(e.message))}; w.postMessage('west-source');
});
export function frontierSource(old){
 let source=null,loads=0;
 return {async window(k,opts){if(k!==-13)return old.window(k,opts);
 if(!source){loads++;source=ask().then(async b=>{need(b.length===3&&b.every((v,i)=>v instanceof Uint8Array&&v.length===[53860,40922,38092][i]),'Wrong WTC1 byte extents');need((await Promise.all(b.map(sha))).every((v,i)=>v===hashes[i]),'Wrong WTC1 worker result');return b});}
 const [west,regional]=await Promise.all([old.window(-12,opts),source]);return {...west,regional};
 },stats:()=>({...old.stats(),regionalLoads:loads})};
}
export function packet(body,revision,states){
 const orig=pondPacket(body,revision,states);if(!body.regional)return orig;
 need(body.west===-12&&!body.pond,'Only actual westmost carrier may extend');
 const a=body.regional,out=new Uint8Array(orig.length+4+12+a.reduce((n,b)=>n+b.length,0)),d=new DataView(out.buffer);
 out.set(orig);d.setBigInt64(104,-13n,true);out.set([87,84,67,49],orig.length);let o=orig.length+4;
 for(const b of a){d.setUint32(o,b.length,true);o+=4;out.set(b,o);o+=b.length;}return out;
}
export function assertActive(r,body,st){
 if(!body.regional)return verifyActive(r,body,st);
 verifyWestActive(r,-12,st,-13,3);
 need(r(26)===0&&r(27)===0,'Unexpected foreign water interior');
 need(r(28)===6&&r(29)===1200,'WTC1 physical source extents do not match six drawn tiles');
}
const egress=(w,x,dx,z,mat,g,commit)=>{
 if(mat!==1||g!==1||z<400.35||z>599.65)return null;
 if(w===-12&&dx<-.005&&x<=(commit?-1085:-1073)&&x>=-1099.65)return -13;
 if(w===-13&&dx>.005&&x>=(commit?-1083:-1094)&&x<=-1080)return -12;
 return null;
};
export function candidate(w,x,dx,z,mat,g,dz){return egress(w,x,dx,z,mat,g,false)??(w===-13?null:gates.candidate(w,x,dx,z,mat,g,dz));}
export function inTransferRange(a,b,x,z,mat,g,dx,dz){return egress(a,x,dx,z,mat,g,true)===b||gates.inTransferRange(a,b,x,z,mat,g,dx,dz);}
export function nearSeam(w,x,z,dx,dz){return (w===-12||w===-13)&&x>=-1096&&x<=-1080||gates.nearSeam(w,x,z,dx,dz);}
export function atNewGate(w,x,dx,z,mat,g,dz){return egress(w,x,dx,z,mat,g,true)!==null||gates.atNewGate(w,x,dx,z,mat,g,dz);}
export const waitPair=gates.waitPair;
