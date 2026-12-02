// Centerlines from exact City connector deb92bef… and the retained north perimeter.
// Column: from, to, shared X threshold, safe X overlap, natural street Z centers.
const pairs=[
 [-12,-11,-1010,-1019.65,-1000.35,[525]],
 [-11,-12,-1010,-1019.65,-1000.35,[525]],
 [-11,-10,-975,-979.65,-970.35,[525,599]],
 [-10,-11,-975,-979.65,-970.35,[500,599]],
 [-10,-9,-905,-909.65,-900.35,[599]],
 [-9,-10,-905,-909.65,-900.35,[599]],
];
const onSignedRoad=(z,centers)=>centers.some(c=>Math.abs(c-z)<(c===599?.64:1.65));
// Do not stage or commit while inside, on a building support, airborne, stopped or reversing.
// Retention during stops is a bounded, separate policy in the one-candidate transaction.
export function candidate(w,x,dx,z,support,grounded){
 if(support!==1||grounded!==1||!Number.isFinite(z))return null;
 for(const [from,to,gate,, , centers] of pairs)if(from===w){
  const d=Math.sign(to-from);
  if(d*dx>.005&&d*(x-gate)>=-8&&onSignedRoad(z,centers))return to;
 }
 return null;
}
export function inTransferRange(from,to,x,z,support,grounded){
 return support===1&&grounded===1&&pairs.some(([a,b,g,lo,hi,centers])=>a===from&&b===to&&x>=lo&&x<=hi&&Math.sign(to-from)*(x-g)>=0&&onSignedRoad(z,centers));
}
