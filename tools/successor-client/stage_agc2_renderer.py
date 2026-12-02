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
    # Local cluster only; preserve original shader branch byte behavior for other worlds.
    ren=one(ren, "uniform vec3 uvPhase;", "uniform vec3 uvPhase;uniform vec3 artOrigin;out vec3 localArt;out vec3 artNormal;")
    ren=one(ren, " vec3 q=abs(n);", " localArt=p+artOrigin;artNormal=n;\n vec3 q=abs(n);")
    ren=one(ren, "uniform float sky;uniform int atlasRow;uniform float landscape;", """uniform float sky;uniform int atlasRow;uniform float landscape;
in vec3 localArt;in vec3 artNormal;
uniform int artKind;uniform float baseHeight;""")
    ren=one(ren, " float f=1.-exp(-max(0.,distanceZ)*.012);", """ if(artKind>0&&material>0){
  vec3 n=normalize(artNormal),a=abs(n);
  bool roof=a.y>.72;
  vec2 panel=roof?localArt.xz*.52:vec2(dot(localArt.xz,normalize(vec2(-n.z,n.x))),localArt.y-baseHeight)/vec2(2.4,2.85);
  vec2 coord=artKind==1?localArt.xz*.83:panel;
  if((material==1||material==5)&&artKind==2)coord*=1.53;
  ivec2 at=ivec2((material-1)*68+2,atlasRow*68+2)+ivec2(floor(fract(coord)*64.));
  vec3 al=decodeSrgb(texelFetch(albedo,at,0).rgb);
  float rough=texelFetch(roughness,at,0).r;
  float day=max(0.,dot(n,normalize(vec3(-.69,.55,.44))));
  vec3 illuminant=vec3(.46,.51,.56)+vec3(.72,.58,.43)*day;
  float stain=.89+.11*smoothstep(-.2,.65,sin(localArt.x*.17+sin(localArt.z*.09))*cos(localArt.z*.13));
  if(artKind==2&&!roof){
   float baseDry=smoothstep(.15,2.2,localArt.y-baseHeight);
   al*=mix(vec3(.71,.79,.71),vec3(1.),baseDry);
  }
  float haze=1.-exp(-max(0.,distanceZ-5.)*.0038);
  vec3 linear=mix(al*illuminant*stain*(1.-.09*rough),decodeSrgb(vec3(.49,.53,.53)),haze);
  color=vec4(floor(encodeSrgb(linear)*63.+.5)/63.,1.);
  return;
 }
 float f=1.-exp(-max(0.,distanceZ)*.012);""")
    ren=one(ren, 'const vp=gl.getUniformLocation(prog,"vp"), phase=gl.getUniformLocation(prog,"uvPhase");',
        'const vp=gl.getUniformLocation(prog,"vp"), phase=gl.getUniformLocation(prog,"uvPhase");\n const artKind=gl.getUniformLocation(prog,"artKind"),artOrigin=gl.getUniformLocation(prog,"artOrigin"),baseHeight=gl.getUniformLocation(prog,"baseHeight");')
    ren=one(ren, "  gl.viewport(0,0,canvas.width,canvas.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);", """  const weather=!b&&manifest?.weatherArt===true;
  if(weather)gl.clearColor(.49,.53,.53,1);else gl.clearColor(sky,sky,sky,1);
  gl.uniform1i(artKind,0);
  gl.viewport(0,0,canvas.width,canvas.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);""")
    ren=one(ren, "   gl.uniformMatrix4fv(vp,false,c.matrix);gl.uniform3fv(phase,c.origin?worldUvPhase(c.origin):[0,0,0]);", """   if(weather){
    gl.uniform1i(artKind,c.kind===10?1:c.kind==="successor-exterior"?2:c.kind==="road"?3:0);
    gl.uniform3fv(artOrigin,c.origin?c.origin.map(v=>Number(v)*.01):[0,0,0]);
    gl.uniform1f(baseHeight,c.min?.[1]??0);
   }
   gl.uniformMatrix4fv(vp,false,c.matrix);gl.uniform3fv(phase,c.origin?worldUvPhase(c.origin):[0,0,0]);""")
    records.write_text(rec);renderer.write_text(ren)
    (site/"render"/"successor-agc2-render.mjs").write_bytes(src)
    (site/"render"/"successor-agc2-weather.mjs").write_bytes(Path(__file__).with_name("successor-agc2-weather.mjs").read_bytes())
