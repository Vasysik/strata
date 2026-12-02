"""Patch only staged A02 for AGC2 projection and retain/seal/rollback GPU transaction."""
from pathlib import Path
from stage_successor_renderer import one

def patch_agc2(site):
    site=Path(site)
    renderer=site/"render"/"renderer.js"
    records=site/"render"/"records.mjs"
    src=Path(__file__).with_name("successor-agc2-render.mjs").read_bytes()
    rec=one(records.read_text(),"export async function projectScene(w, spec) {","""export async function projectScene(w, spec) {
    if(spec?.successorCluster){
        const {projectClusterPrism}=await import("./successor-agc2-render.mjs");
        return projectClusterPrism(w,spec,projectScene);
    }""")
    ren=renderer.read_text()
    ren=ren.replace('manifest?.domain==="DEV-PRISM-v1"', '["DEV-PRISM-v1","DEV-PRISM-CLUSTER-v2"].includes(manifest?.domain)')
    ren=one(ren, 'm.domain==="DEV-PRISM-v1"?', '["DEV-PRISM-v1","DEV-PRISM-CLUSTER-v2"].includes(m.domain)?')
    ren=one(ren, "let cachedDraws=null, preparing=false, staged=null, newestGeneration=-1;",
                  "let cachedDraws=null, preparing=false, staged=null, retained=null, newestGeneration=-1;")
    ren=one(ren, " function commit(stage){", """ function retain(stage){
  if(gl.isContextLost())throw Error("WebGL2 context lost before reversible swap");
  const old={batch,pages:activePages,atlas};
  bindTextures(stage.pages[0]);gl.bindVertexArray(stage.batch.vao);
  gl.uniform1i(gl.getUniformLocation(prog,"atlasRow"),stage.atlas?.row??0);
  batch=stage.batch;activePages=stage.pages;textures=activePages[0];
  return old; // Do not release any old GPU object until paired seal.
 }
 function restore(old,current){
  if(gl.isContextLost())throw Error("WebGL2 context lost before reversible restore");
  bindTextures(old.pages[0]);gl.bindVertexArray(old.batch.vao);
  gl.uniform1i(gl.getUniformLocation(prog,"atlasRow"),old.atlas?.row??0);
  batch=old.batch;activePages=old.pages;textures=activePages[0];
  release(current);
 }
 function commit(stage){""")
    ren=one(ren, "draw,replace,prepare,commit,abort:release,readback,uploadVisual",
                 "draw,replace,prepare,commit,retain,restore,releaseRetained:release,abort:release,readback,uploadVisual")
    ren=one(ren,"if(!state.ready||stopped||disposed||updating)return;","if(!state.ready||stopped||disposed||updating||retained)return;")
    ren=one(ren,"if(fixture||disposed||updating||preparing||staged||!state.ready||!backend?.prepare)",
                "if(fixture||disposed||updating||preparing||staged||retained||!state.ready||!backend?.prepare)")
    ren=one(ren," commitScene(generation){",""" commitSceneRetainingPrevious(generation){
  if(!stopped||retained||!staged||staged.generation!==generation||disposed||staged.target!==backend||!state.ready||!backend.retain)
   throw Error("AGC2 renderer requires a paused verified stage");
  const s=staged,prior={...currentProjection(),sourceHashes:sceneHashes.slice()};
  const oldGpu=s.target.retain(s.gpu);
  retained={generation,prior,oldGpu,currentGpu:s.gpu,target:s.target};staged=null;
  install(s.next);
 },
 sealRetainedScene(generation){
  if(!retained||retained.generation!==generation||retained.target!==backend)
   throw Error("Unknown AGC2 retained render scope");
  const r=retained;
  r.target.releaseRetained(r.oldGpu);retained=null;
 },
 rollbackRetainedScene(generation){
  if(!retained||retained.generation!==generation||retained.target!==backend)
   throw Error("Unknown AGC2 retained render scope");
  const r=retained;
  r.target.restore(r.oldGpu,r.currentGpu);install(r.prior);retained=null;
 },
 commitScene(generation){""")
    ren=one(ren,"if(fixture||disposed||updating||preparing||staged||!state.ready)throw Error(\"Scene update unavailable\");",
                "if(fixture||disposed||updating||preparing||staged||retained||!state.ready)throw Error(\"Scene update unavailable\");")
    ren=one(ren,"for(const r of visual.values())backend?.releaseVisual(r.gpu);visual.clear();visualBytes=0;backend?.dispose();backend=null;",
                "if(retained){retained.target.releaseRetained(retained.oldGpu);retained=null;}for(const r of visual.values())backend?.releaseVisual(r.gpu);visual.clear();visualBytes=0;backend?.dispose();backend=null;")
    records.write_text(rec);renderer.write_text(ren)
    (site/"render"/"successor-agc2-render.mjs").write_bytes(src)
