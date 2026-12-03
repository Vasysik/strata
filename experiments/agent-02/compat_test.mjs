// Unit regression only; no generated world or fake GPU claims.
import assert from "node:assert/strict";
import {worldUvPhase} from "./records.mjs";
const near=(a,b)=>a.every((v,i)=>Math.abs(v-b[i])<1e-12);
assert(near(worldUvPhase([-999999999999n,-1n,123456789045n]),[.01,.99,.45]));
assert(near(worldUvPhase([0n,100n,-100n]),[0,0,0]));
assert(near(worldUvPhase([1n,99n,-101n]),[.01,.99,.99]));
// Same surface at world y=-1cm via two distinct local origins.
const phase=(o,p)=>((worldUvPhase(o)[1]+p)%1+1)%1;
assert(Math.abs(phase([0n,-101n,0n],1)-phase([0n,0n,0n],-.01))<1e-12);
console.log("A02 world UV phase regression PASS");
