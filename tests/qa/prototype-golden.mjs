import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { Script } from 'node:vm';
const root = new URL('../../prototype/', import.meta.url);
const js = readFileSync(new URL('game.js', root), 'utf8');
const html = readFileSync(new URL('standalone.html', root), 'utf8');
function integrity(source, standalone) {
  const match = standalone.match(/<script>([\s\S]*?)<\/script>/);
  assert.ok(match, 'standalone must contain an inline script');
  assert.equal(match[1].trim(), source.trim(), 'standalone source diverged');
  new Script(source);
  new Script(match[1]);
}
integrity(js, html);
assert.throws(() => integrity(js, '<html></html>'));
assert.throws(() => integrity(js, html.replace('const SEED=', 'const BROKEN=')));
const bytes = readFileSync(new URL('core/strata_core.wasm', root));
const {instance} = await WebAssembly.instantiate(bytes);
const e = instance.exports;
// Independently calculated from v1 integer hash and f64 terrain equations.
// Float tolerance is prototype compatibility only, not canonical identity.
const vectors = [
 [0,0,7,2093009159,-9.582807558821514,1],
 [-192,-72,7,686371736,-1.7817851824730837,0.3528017713306646],
 [123,96,7,3740678441,-1.1312623064471732,0.5075416137034503],
 [-1,-1,0,2453531517,-9.570444449430237,0.9955364577905019],
 [-48,47,19,46984693,-6.364475189264928,0.7879699992104947],
 [2147483647,-2147483648,7,655486083]
];
function check(exports) {
 for(const [x,z,s,hash,height,density] of vectors) {
   assert.equal(exports.world_hash(x,z,s)>>>0,hash);
   if(height !== undefined) {
     assert.ok(Math.abs(exports.ground_height(x,z)-height)<=1e-8);
     assert.ok(Math.abs(exports.urban_density(x,z)-density)<=1e-8);
   }
 }
}
check(e);
assert.throws(()=>check({...e,world_hash:()=>0}));
assert.throws(()=>check({...e,ground_height:()=>NaN}));
for(let x=-480;x<=480;x+=48) for(let z=-480;z<=480;z+=48) {
 const h=e.ground_height(x,z), u=e.urban_density(x,z);
 assert.ok(Number.isFinite(h)&&u>=0&&u<=1);
 assert.equal(e.ground_height(x,z),h);
}
console.log('PASS: standalone parity, six WASM hash vectors, five terrain vectors, 441 grid samples and negative controls');
