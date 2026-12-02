// Preserve overlapping source-complete four-band closure. Physics still rejects unsafe support.
const pairs=[
 [-12,-11,-1010,-1019.65,-1000.35],
 [-11,-12,-1010,-1019.65,-1000.35],
 [-11,-10,-975,-979.65,-970.35],
 [-10,-11,-975,-979.65,-970.35],
 [-10,-9,-905,-909.65,-900.35],
 [-9,-10,-905,-909.65,-900.35],
];
export function candidate(w,x,dx){
 for(const [from,to,gate] of pairs)if(from===w){
  const d=Math.sign(to-from);
  if(d*dx>.005&&d*(x-gate)>=-8)return to;
 }
 return null;
}
export function inTransferRange(from,to,x){
 return pairs.some(([a,b,g,lo,hi])=>a===from&&b===to&&x>=lo&&x<=hi&&Math.sign(to-from)*(x-g)>=0);
}
