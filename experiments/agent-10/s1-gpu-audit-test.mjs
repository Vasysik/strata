// Synthetic receipt rejection tests only; actual GPU readback is a browser gate.
import {checkGpuAudit} from './s1-gpu-audit.mjs';
import assert from 'node:assert/strict';
const h=n=>String(n).repeat(64),physics={worldId:h(1),plan:{sourceHash:h(2)},tiles:[{chunk:[-1,0],sourceHash:h(3)}]};
const atlas={albedoSha256:h(4),roughnessSha256:h(5)};
const expected=[{kind:4,sourceHash:h(2),origin:['-10000','0','0'],count:3,sha256:h(6),materials:{1:3}},{kind:10,sourceHash:h(3),origin:['-10000','0','0'],count:6,sha256:h(7),materials:{2:6}}];
const actual={backend:'WebGL2',revision:0,worldId:h(1),meshBytes:252,batches:structuredClone(expected),...atlas,sourceCatalog:{worldId:h(1),planHash:h(2),tileHashes:{'-1,0':h(3)}}};
assert.deepEqual(checkGpuAudit(actual,expected,physics,atlas),actual.sourceCatalog);
const reordered=structuredClone(actual);reordered.batches.reverse();assert.deepEqual(checkGpuAudit(reordered,expected,physics,atlas),actual.sourceCatalog);
const negatives=[
 a=>a.backend='WebGPU',
 a=>a.worldId=h(9),
 a=>a.batches.pop(),
 a=>a.batches[0].sha256=h(9),
 a=>a.batches[0].origin[0]='0',
 a=>a.batches[0].count=6,
 a=>a.batches[0].materials={2:3},
 a=>a.batches[1]=a.batches[0],
 a=>a.meshBytes++,
 a=>a.albedoSha256=h(9),
 a=>a.roughnessSha256=h(9),
 a=>a.sourceCatalog.planHash=h(9),
 a=>a.sourceCatalog.worldId=h(9),
 a=>a.sourceCatalog.tileHashes['-1,0']=h(9),
 a=>a.sourceCatalog.tileHashes['0,0']=h(8)
];
for(const change of negatives){const copy=structuredClone(actual);change(copy);assert.throws(()=>checkGpuAudit(copy,expected,physics,atlas));}
console.log('PASS 17 GPU audit receipt assertions (synthetic DTOs, not actual GPU)');
