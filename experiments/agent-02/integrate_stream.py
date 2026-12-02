"""Integrate A02 working-set runtime into a copy of verified A10 004 alpha.
No changes to A10 branch, canonical records or physics; not a new game/viewer."""
import hashlib,json,shutil,sys
from pathlib import Path
src,site,wasm=map(Path,sys.argv[1:])
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
b=json.loads((site/"build.json").read_text())
assert b["commit"]=="e999197905f8b03193042ae8600257567bc104c4"
assert b["world_id"]=="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
for k,v in b["assets"].items():assert sha(site/k)==v,k
orig=b["assets"].copy()
for name in ["renderer.js","records.mjs","world-stream.mjs"]:shutil.copyfile(src/name,site/"render"/name)
shutil.copyfile(wasm,site/"render/strata_a02.wasm")
p=site/"runtime.mjs";s=p.read_text()
def replace(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
replace("import {createRenderer} from './render/renderer.js';","import {createRenderer} from './render/renderer.js';\nimport {createWorldStream,loadTerrainIndex} from './render/world-stream.mjs';")
replace("scene:renderScene,camera,backend:'webgl'","scene:renderScene,camera,backend:'webgl',landscape:true")
replace("  const audit=async()=>{const a=await renderer.auditGpu();","  let stream=null,streamError=null,desired=null;\n  const audit=async()=>{const a=stream?await stream.auditCollision():await renderer.auditGpu();")
replace("   renderer.setCamera(cameraFromA07(physics.worldId,physics.origin,s,lastInput.yaw,lastInput.pitch));","   const camera=cameraFromA07(physics.worldId,physics.origin,s,lastInput.yaw,lastInput.pitch);\n   renderer.setCamera(camera);\n   if(stream){const k=camera.eyeCm.map(String).join(',');if(k!==desired){desired=k;stream.update(camera).catch(e=>{streamError=String(e);});}}")
replace("  setEye(initial);renderer.pause(true);","  const nearCatalog=structuredClone(gpu.sourceCatalog);\n  const terrain=await loadTerrainIndex(new URL('./render/terrain/index.json',import.meta.url));\n  stream=await createWorldStream({renderer,scene:renderScene,...terrain});\n  setEye(initial);await stream.idle();need(!streamError,streamError);renderer.pause(true);\n  if(new URLSearchParams(location.search).has('qa'))globalThis.STRATA_STREAM_QA={stats:()=>({...stream.stats(),error:streamError}),fullAudit:async()=>{await stream.idle();return renderer.auditGpu();},collisionAudit:async()=>{await stream.idle();return stream.auditCollision();},transactionProbe:async()=>{await stream.idle();const before=await renderer.auditGpu();const invalid={...nearCatalog,worldId:'0'.repeat(64)};let rejected=false;try{await renderer.prepareScene(renderScene,{generation:stream.reserveGeneration(),expectedCatalog:invalid});}catch(e){rejected=String(e).includes('catalog mismatch');}need(rejected,'wrong catalog accepted');const prepared=await renderer.prepareScene(renderScene,{generation:stream.reserveGeneration(),expectedCatalog:nearCatalog});const still=await renderer.auditGpu();need(still.revision===before.revision&&still.meshBytes===before.meshBytes,'prepare changed live GPU');renderer.abortScene(prepared.generation);const after=await renderer.auditGpu();need(after.revision===before.revision&&after.meshBytes===before.meshBytes,'abort changed live GPU');return {rejected,oldRevision:before.revision,preparedRevision:prepared.audit.revision,afterRevision:after.revision,oldBytes:before.meshBytes,preparedBytes:prepared.audit.meshBytes,afterBytes:after.meshBytes};}};")
replace("dispose(){renderer.dispose();}","dispose(){stream?.dispose().catch(()=>{});renderer.dispose();}")
p.write_text(s)
# Preserve original receipt as evidence; explicitly mark modified runtime build.
(site/"original-build.json").write_text(json.dumps(b,indent=2))
b["acceptance"]="A02-streaming-integration-candidate"
b["streaming_scope"]="visual terrain only; original A07 physical bounds retained"
b["assets"]={p.relative_to(site).as_posix():sha(p) for p in site.rglob("*") if p.is_file() and p.name!="build.json"}
(site/"build.json").write_text(json.dumps(b,indent=2))
print("A10 game integrated, original 004 canonical and physics bytes unchanged")
