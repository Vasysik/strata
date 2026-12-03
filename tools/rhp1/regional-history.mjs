// Sibling development-only read projection. The only city producer is #47 Rust.
// Call from a Worker. Inputs are authenticated by the shipping build; no disk
// history pack, terrain approximation, second city seed or prepared lot list.
import {openGroundRegions,A03_CONTEXT} from './region-ground.mjs';
export const RHP1_CONTEXT='93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0';
export const RHP1_WASM='87fac6c735c3717503823d23a9184870ab27fc46dcd7d5ef4bd712137e6547cf';
const hash=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
const need=(v,m)=>{if(!v)throw Error(m)};
const coord=n=>Number.isSafeInteger(n)&&n>=-2500&&n<2500;
const uint=s=>{need(/^(0|[1-9]\d*)$/.test(s)&&Number.isSafeInteger(+s),'unsigned integer');return +s};
const point=s=>{const t=s.split(',');need(t.length===2&&t.every(v=>/^(0|-?[1-9]\d*)$/.test(v)&&Number.isSafeInteger(+v)),'integer coordinates');return t.map(Number)};
const points=(s,n)=>{const a=s.split(';').map(point);need(n===null||a.length===n,'point count');return a};
const hex=s=>/^[a-f0-9]{64}$/.test(s),regionKey=(x,z)=>x+','+z;
const own=(x,z,p)=>Math.floor(p[0]/400000)===x&&Math.floor(p[1]/400000)===z;
const fields=(keys,row)=>{need(row.length===keys.length,'field count');return Object.fromEntries(keys.map((k,i)=>[k,uint(row[i])]))};
const fi='populationTarget housed housing workshopJobs publicCapacity streets lots'.split(' ');
const ei='foodSupport farmJobs extractionJobs serviceJobs extracted oreRemaining unconstrainedPeople demand'.split(' ');
// Private: only freshly produced WASM output plus an independent exact A03 page reach here.
async function project(data,page) {
  const x=page.rx,z=page.rz, rows=new TextDecoder('utf-8',{fatal:true}).decode(data).trimEnd().split('\n').map(l=>l.split('\t'));
  const [kind,nc,pc,rx,rz,peak,dev,mode,natureSha256]=rows[0];
  need(kind==='H'&&nc===A03_CONTEXT&&pc===RHP1_CONTEXT&&rx===String(x)&&rz===String(z)&&dev==='SCENARIO_NOT_CANONICAL'&&mode==='economy'&&natureSha256===page.natureSha256,'wrong source/position/context');
  const source={planningContext:pc,natureContext:nc,natureSha256,waterSha256:page.waterSha256,regionLedgerSha256:await hash(data)};
  const region=[x,z], towns=new Map(),streets=new Map(),economies=new Map(),histories=new Map(),briefs=[],seen=new Set(), totals=new Map(),gates=new Map(),approaches=new Map(),links=[];
  const gateId=(side)=>side<2?'x/'+(x+(side===1))+'/'+z:'z/'+x+'/'+(z+(side===3));
  const owned=p=>need(own(x,z,p),'cross-owned urban object');
  for(const [k,...a] of rows.slice(1)) {
    if(k==='D') {const id=uint(a[0]),anchorCm=point(a[1]);owned(anchorCm);need(!towns.has(id),'duplicate town');towns.set(id,{district:id,anchorCm});}
    if(k==='F'||k==='E') {const dt=uint(a[0]),epoch=uint(a[1]),m=k==='F'?histories:economies, key=dt+':'+epoch;need(epoch<=6&&!m.has(key),'invalid history');m.set(key,{epoch,...fields(k==='F'?fi:ei,a.slice(2))});}
    if(k==='S'){const [ds,id,bo,wi,ps]=a, district=uint(ds), bornEpoch=uint(bo), widthCm=uint(wi),pointsCm=points(ps,2);pointsCm.forEach(owned);need(hex(id)&&towns.has(district)&&!streets.has(id)&&widthCm>0,'street identity');streets.set(id,{id,district,bornEpoch,widthCm,pointsCm});}
    if(k==='G'){const side=uint(a[0]),pointCm=point(a[1]);need(side<4&&!gates.has(side),'duplicate common edge');gates.set(side,{side,id:gateId(side),pointCm});}
    if(k==='P'){const [s,d,l,g,ps]=a;approaches.set(uint(s),{district:uint(d),lengthCm:uint(l),maxGradePermille:uint(g),pointsCm:points(ps,null)});}
    if(k==='R'){links.push({from:uint(a[0]),to:uint(a[1]),kind:a[2],bends:uint(a[3]),pointsCm:points(a[4],null),physicallyOpen:false});}
    if(k==='L'){const [ds,parcelId,streetId,bo,purpose,cap,ps,ac]=a,district=uint(ds),bornEpoch=uint(bo),capacity=uint(cap),cornersCm=points(ps,4),[roadAttachmentCm,entranceCm]=points(ac,2),street=streets.get(streetId);
      need(hex(parcelId)&&!seen.has(parcelId)&&street?.district===district&&street.bornEpoch<=bornEpoch&&bornEpoch>0&&bornEpoch<6,'lot/street source'); seen.add(parcelId);
      [...cornersCm,roadAttachmentCm,entranceCm].forEach(owned);
      const key=district+':'+bornEpoch,history=histories.get(key),economy=economies.get(key),populationTarget=history?.populationTarget;
      need(economy&&economy.demand===populationTarget,'birth ledger');
      const purposeTarget=purpose==='housing'?populationTarget:purpose==='workshop'&&bornEpoch>=2?Math.floor(populationTarget/8):purpose==='public'&&bornEpoch>=3?Math.floor(populationTarget/4):0;
      const tk=district+':'+purpose,capacityBefore=totals.get(tk)||0;
      need(capacity>0&&capacityBefore<purposeTarget,'capacity without unmet demand');totals.set(tk,capacityBefore+capacity);
      briefs.push({region,district,parcelId,streetId,bornEpoch,purpose,capacity,cornersCm,roadAttachmentCm,entranceCm,street,history,economy,source,assignment:{populationTarget,purposeTarget,capacityBefore,capacityAdded:capacity}});
    }
  }
  const m=rows.at(-1);need(m[0]==='M'&&uint(m[1])===towns.size&&uint(m[2])===briefs.length&&uint(m[3])===streets.size,'producer counts');
  for(const t of towns.values()){
    t.frames=Array.from({length:7},(_,ep)=>histories.get(t.district+':'+ep));t.economy=Array.from({length:7},(_,ep)=>economies.get(t.district+':'+ep));
    for(let i=0;i<7;i++){const f=t.frames[i],e=t.economy[i];need(f&&e&&f.populationTarget===e.demand,'missing epoch/forecast');
      need(f.housed===Math.min(e.demand,f.housing)&&e.demand<=e.foodSupport&&e.demand<=e.unconstrainedPeople,'supply or capacity mismatch');
      if(i)need(t.economy[i-1].oreRemaining===e.extracted+e.oreRemaining,'unaccounted reserves');}
  }
  for(const g of gates.values()){g.approach=approaches.get(g.side)??null;g.physicallyOpen=false;if(g.approach)need(g.approach.pointsCm.at(-1).join()===g.pointCm.join(),'gate approach terminus'); }
  return {schema:'A04/RHP1',region,source,peakDemand:uint(peak),districts:[...towns.values()],streets:[...streets.values()],briefs,gates:[...gates.values()],links,scope:'development planning only; no physical roads, buildings or gameplay admission'};
}
export async function openRegionalHistory(physicsIndependentHistoryWasm,groundWasm){
  need(physicsIndependentHistoryWasm instanceof Uint8Array,'wasm bytes');const bytes=physicsIndependentHistoryWasm.slice();need(await hash(bytes)===RHP1_WASM,'history wasm digest');
  const [{instance},ground]=await Promise.all([WebAssembly.instantiate(bytes,{}),openGroundRegions(groundWasm)]);
  const e=instance.exports;
  async function request(rx,rz,{reverse=false,expectedNatureSha256}={}){need(coord(rx)&&coord(rz),'outside A04 planning domain');const page=await ground.request(rx,rz);need(expectedNatureSha256===undefined||expectedNatureSha256===page.natureSha256,'caller terrain mismatch');
    const status=e.rhp1_request(rx,rz,reverse?1:0);need(status===0,'history producer failed '+status);
    const n=e.rhp1_len(),p=e.rhp1_ptr();need(n>0&&n<=2500000&&p>=0&&p+n<=e.memory.buffer.byteLength,'production bounds');
    const ledger=new Uint8Array(e.memory.buffer,p,n).slice();return await project(ledger,page);}
  return Object.freeze({request});
}
// A stable edge reservation from neighbouring halves does NOT imply a usable route.
export function joinFrontier(a,b){
  const [x,z]=a.region,[u,v]=b.region;need(a.schema==='A04/RHP1'&&b.schema===a.schema&&a.source.planningContext===RHP1_CONTEXT&&b.source.planningContext===RHP1_CONTEXT&&Math.abs(u-x)+Math.abs(v-z)===1,'nonadjacent or foreign context');
  const s=u<x?0:u>x?1:v<z?2:3,t=s^1,c=a.gates.find(g=>g.side===s),d=b.gates.find(g=>g.side===t);
  need(Boolean(c)===Boolean(d),'one-sided gate opportunity');if(!c)return null;
  need(c.id===d.id&&c.pointCm.join()===d.pointCm.join(),'seam mismatch');
  const reversed=u<x||v<z,lower=reversed?b:a;return {id:c.id,owner:lower.region,pointCm:c.pointCm,approaches:(reversed?[d,c]:[c,d]).map(g=>Boolean(g.approach)),physicallyOpen:false};
}
