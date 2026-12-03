// Browser API glue only: Rust owns fixture vertices and perspective/view matrix.
import {projectScene,sha,worldUvPhase} from "./records.mjs";

// One backend implementation used by the legacy test fixture and A10 S1.
export async function createRenderer(initialCanvas, options={}) {
if(!(initialCanvas instanceof HTMLCanvasElement))throw Error("Canvas required");
const fixture=options.fixture===true;
const $=id=>fixture?document.getElementById(id):null;
let canvas=initialCanvas, backend, wasm, verts, sky, raf, paused=false, elapsed=0, previous, chunks=[];
let manifest=null, atlas=null, externalCamera=null, anchor=null, sceneHashes=[], stopped=false, updating=false, disposed=false;
const landscape=options.landscape===true&&!fixture;
// Independent visual residency. Never part of the near/physics transaction.
const horizonEnabled=options.cityHorizon===true&&!fixture;
const visual=new Map(),visualPending=new Set();
let visualBytes=0,visualPeakBytes=0,visualLoads=0,visualEvictions=0;
const VISUAL_LIMIT=40_000_000,VISUAL_COUNT=240;
const rangeKey=c=>c.kind===4?"mesh:"+c.meshHash:c.kind===10?"tile:"+c.sourceHash:"road:"+c.terrainHash;
const visualStats=()=>({enabled:horizonEnabled,resident:visual.size,meshBytes:visualBytes,textureBytes:backend?.visualTextureBytes?.()??0,peakBytes:visualPeakBytes,loads:visualLoads,evictions:visualEvictions,limitBytes:VISUAL_LIMIT,limitResources:VISUAL_COUNT,keys:[...visual.keys()].sort()});

let cachedDraws=null, preparing=false, staged=null, newestGeneration=-1;
const listeners=new AbortController();
let free=false, eye=[0,5,45], yaw=0, pitch=0, drag=null;
const keys=new Set();
const query=fixture?new URLSearchParams(location.search):new URLSearchParams({backend:options.backend??"auto",cull:options.cull===false?"off":"on"});
const state={ready:false,backend:null,frames:0,drawCalls:0,triangles:0,frameMs:null,cpuSubmitMs:null,error:null,depthTest:null,frameSamples:[],adapter:null};
const report=s=>{if(fixture&&$("status"))$("status").textContent=s;options.onStatus?.(s);};
if(fixture)window.STRATA_A02=state;
const fail=e=>{state.ready=false;state.error=String(e);report("Renderer unavailable: "+e);cancelAnimationFrame(raf);};
// Conservative homogeneous clip-space AABB test. Reject only if every
// corner is outside the SAME plane (OpenGL clip depth, before WGSL conversion).
function chunkMatrix(m,c){
 const n=new Float32Array(m);
 const delta=c.origin?c.origin.map((v,i)=>v-anchor[i]):null;
 if(delta&&delta.some(v=>v < -1000000n||v > 1000000n))return null;
 const [x,y,z]=delta?delta.map(v=>Number(v)*.01):[c.ox,0,c.oz];
 for(let row=0;row<4;row++)n[12+row]=m[12+row]+m[row]*x+m[4+row]*y+m[8+row]*z;
 return n;
}
function visible(m,c){
 let outside=63;
 for(const x of [c.min[0],c.max[0]])for(const y of [c.min[1],c.max[1]])for(const z of [c.min[2],c.max[2]]){
  const q=[0,1,2,3].map(i=>m[i]*x+m[i+4]*y+m[i+8]*z+m[i+12]);
  const [a,b,d,w]=q;
  const e=1e-4*Math.max(1,...q.map(Math.abs));
  const mask=(a < -w-e?1:0)|(a>w+e?2:0)|(b < -w-e?4:0)|(b>w+e?8:0)|(d < -w-e?16:0)|(d>w+e?32:0);
  outside &= mask;
 }
 return outside===0;
}
function drawList(m){
 const list=[];
 for(const c of chunks){
  const matrix=chunkMatrix(m,c);
  if(matrix&&(query.get("cull")==="off"||visible(matrix,c)))list.push({...c,matrix});
 }
 if(horizonEnabled){
  const covered=new Set(chunks.map(rangeKey));
  for(const resource of visual.values())for(const c of resource.chunks){
   // During promotion/demotion there is exactly one draw of each original range.
   if(covered.has(rangeKey(c)))continue;
   const matrix=chunkMatrix(m,c);
   if(matrix&&(query.get("cull")==="off"||visible(matrix,c)))list.push({...c,matrix,visualResource:resource});
  }
 }
 return list;
}
const glVS=`#version 300 es
layout(location=0) in vec3 p;
layout(location=1) in vec3 n;
layout(location=2) in float a;
uniform mat4 vp;
uniform vec3 uvPhase;
out float gray;out float distanceZ;out vec2 uv;out float light;
flat out int material;
void main(){
 gl_Position=vp*vec4(p,1.);
 distanceZ=gl_Position.w;
 light=.59+.41*max(0.,dot(normalize(n),normalize(vec3(-.4,.85,.35))));
 gray=a*light;
 material=a>=1.?int(a):0;
 vec3 q=abs(n);
 vec3 worldPhase=p+uvPhase;
 uv=q.y>=max(q.x,q.z)?worldPhase.xz:(q.x>q.z?worldPhase.zy:worldPhase.xy);
}`;
const glFS=`#version 300 es
precision highp float;
in float gray;in float distanceZ;in vec2 uv;in float light;flat in int material;
uniform float sky;uniform int atlasRow;uniform float landscape;uniform sampler2D albedo;uniform sampler2D roughness;
out vec4 color;
vec3 decodeSrgb(vec3 v){return mix(v/12.92,pow((v+.055)/1.055,vec3(2.4)),greaterThan(v,vec3(.04045)));}
vec3 encodeSrgb(vec3 v){v=max(v,vec3(0.));return mix(v*12.92,1.055*pow(v,vec3(1./2.4))-.055,greaterThan(v,vec3(.0031308)));}
void main(){
 float f=1.-exp(-max(0.,distanceZ)*.012);
 if(landscape>.5)f=1.-exp(-max(0.,distanceZ)*.0045)*(1.-smoothstep(185.,255.,distanceZ));
 if(landscape>1.5)f=1.-exp(-max(0.,distanceZ)*.0016)*(1.-smoothstep(520.,740.,distanceZ));
 if(material==0){
  float g=floor(mix(gray,sky,f)*31.+.5)/31.;color=vec4(g,g,g,1.);return;
 }
 ivec2 at=ivec2((material-1)*68+2,atlasRow*68+2)+ivec2(floor(fract(uv)*64.));
 vec3 base=decodeSrgb(texelFetch(albedo,at,0).rgb);
 float rough=texelFetch(roughness,at,0).r;
 vec3 linear=mix(base*light*(1.-.1*rough),decodeSrgb(vec3(sky)),f);
 color=vec4(floor(encodeSrgb(linear)*31.+.5)/31.,1.);
}`;
const wgsl=`
struct Uniforms { vp:mat4x4<f32>, sky:vec4<f32>, uvPhase:vec4<f32> }
@group(0) @binding(0) var<uniform> u:Uniforms;
@group(0) @binding(1) var albedo:texture_2d<f32>;
@group(0) @binding(2) var roughness:texture_2d<f32>;
struct Out { @builtin(position) pos:vec4<f32>, @location(0) gray:f32, @location(1) distanceZ:f32, @location(2) uv:vec2<f32>, @location(3) light:f32, @location(4) @interpolate(flat) material:u32 }
@vertex fn vs(@location(0) p:vec3<f32>,@location(1) n:vec3<f32>,@location(2) a:f32)->Out {
 var o:Out;
 let clip=u.vp*vec4<f32>(p,1.);
 o.pos=vec4<f32>(clip.xy,(clip.z+clip.w)*0.5,clip.w);
 o.distanceZ=clip.w;
 o.light=0.59+0.41*max(0.,dot(normalize(n),normalize(vec3<f32>(-0.4,0.85,0.35))));
 o.gray=a*o.light;
 o.material=select(0u,u32(a),a>=1.);
 let q=abs(n);
 let phase=p+u.uvPhase.xyz;
 o.uv=select(select(phase.xy,phase.zy,q.x>q.z),phase.xz,q.y>=max(q.x,q.z));
 return o;
}
fn decodeSrgb(v:vec3<f32>)->vec3<f32>{
 return select(v/12.92,pow((v+0.055)/1.055,vec3<f32>(2.4)),v>vec3<f32>(0.04045));
}
fn encodeSrgb(value:vec3<f32>)->vec3<f32>{
 let v=max(value,vec3<f32>(0.));
 return select(v*12.92,1.055*pow(v,vec3<f32>(1./2.4))-0.055,v>vec3<f32>(0.0031308));
}
@fragment fn fs(o:Out)->@location(0) vec4<f32>{
 var f=1.-exp(-max(0.,o.distanceZ)*0.012);
 if(u.sky.z>0.5){f=1.-exp(-max(0.,o.distanceZ)*0.0045)*(1.-smoothstep(185.,255.,o.distanceZ));}
 if(o.material==0u){
  let g=floor(mix(o.gray,u.sky.x,f)*31.+0.5)/31.;return vec4<f32>(g,g,g,1.);
 }
 let at=vec2<i32>(i32(o.material-1u)*68+2,i32(u.sky.y)*68+2)+vec2<i32>(floor(fract(o.uv)*64.));
 let base=decodeSrgb(textureLoad(albedo,at,0).rgb);
 let rough=textureLoad(roughness,at,0).r;
 let linear=mix(base*o.light*(1.-0.1*rough),decodeSrgb(vec3<f32>(u.sky.x)),f);
 let color=floor(encodeSrgb(linear)*31.+0.5)/31.;
 return vec4<f32>(color,1.);
}`;
function webgl(){
 const gl=canvas.getContext("webgl2",{antialias:false,depth:true,alpha:false});
 if(!gl)throw Error("WebGL2 unavailable");
 const info=gl.getExtension("WEBGL_debug_renderer_info");
 state.adapter={vendor:gl.getParameter(info?info.UNMASKED_VENDOR_WEBGL:gl.VENDOR),renderer:gl.getParameter(info?info.UNMASKED_RENDERER_WEBGL:gl.RENDERER)};
 function shader(type,source){
  const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);
  if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));
  return s;
 }
 const vs=shader(gl.VERTEX_SHADER,glVS),fs=shader(gl.FRAGMENT_SHADER,glFS);
 const prog=gl.createProgram();gl.attachShader(prog,vs);gl.attachShader(prog,fs);gl.linkProgram(prog);
 gl.deleteShader(vs);gl.deleteShader(fs);
 if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));
 gl.useProgram(prog);const vp=gl.getUniformLocation(prog,"vp"), phase=gl.getUniformLocation(prog,"uvPhase");
 gl.uniform1f(gl.getUniformLocation(prog,"sky"),sky);
 gl.uniform1f(gl.getUniformLocation(prog,"landscape"),horizonEnabled?2:landscape?1:0);
 gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LESS);gl.clearDepth(1);gl.clearColor(sky,sky,sky,1);
 function upload(data){
  const vao=gl.createVertexArray(),buf=gl.createBuffer();
  gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,buf);
  gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);
  for(const [i,n,offset] of [[0,3,0],[1,3,12],[2,1,24]]){
   gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,n,gl.FLOAT,false,28,offset);
  }
  return {vao,buf,count:data.length/7};
 }
 let batch, textures=[], activePages=[];
 const visualTextures=new Map();
 function bindTextures(set){for(let i=0;i<set.length;i++){gl.activeTexture(gl.TEXTURE0+i);gl.bindTexture(gl.TEXTURE_2D,set[i]);}}
 const atlasPages=a=>[a,...(a?.pages??[])];
 function equalPage(a,b){return !!a&&!!b&&a.row===b.row&&a.albedo.every((v,i)=>v===b.albedo[i])&&a.roughness.every((v,i)=>v===b.roughness[i]);}
 function deletePair(pair){pair.forEach(t=>gl.deleteTexture(t));}
 function release(stage){
  gl.deleteBuffer(stage.batch.buf);gl.deleteVertexArray(stage.batch.vao);
  stage.pages.filter(pair=>!activePages.includes(pair)).forEach(deletePair);
 }
 function prepare(data,nextChunks,nextAtlas){
  const next=upload(data), pages=[];
  try{
   for(const [index,page] of atlasPages(nextAtlas).entries()){
    const old=atlasPages(atlas)[index];
    if(activePages[index]&&equalPage(page,old)){pages.push(activePages[index]);continue;}
    const pair=[];pages.push(pair);
    for(const [unit,name,internal,fmt,raw] of [[0,"albedo",gl.RGBA8,gl.RGBA,page?.albedo],[1,"roughness",gl.R8,gl.RED,page?.roughness]]){
     const tex=gl.createTexture();pair.push(tex);
     gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,tex);
     gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
     gl.texImage2D(gl.TEXTURE_2D,0,internal,raw?408:1,raw?204:1,0,fmt,gl.UNSIGNED_BYTE,raw??new Uint8Array(unit?1:4).fill(255));
     gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
     gl.uniform1i(gl.getUniformLocation(prog,name),unit);
    }
   }
   if(gl.getError()!==gl.NO_ERROR||gl.isContextLost())throw Error("WebGL2 resource upload failed");
   return {batch:next,pages,atlas:nextAtlas,bytes:data.byteLength};
  }catch(e){release({batch:next,pages});throw e;}
  finally{bindTextures(textures);if(batch)gl.bindVertexArray(batch.vao);}
 }
 function commit(stage){
  if(gl.isContextLost())throw Error("WebGL2 context lost before commit");
  const old=batch,oldPages=activePages;
  bindTextures(stage.pages[0]);gl.bindVertexArray(stage.batch.vao);
  gl.uniform1i(gl.getUniformLocation(prog,"atlasRow"),stage.atlas?.row??0);
  batch=stage.batch;activePages=stage.pages;textures=activePages[0];
  if(old){gl.deleteBuffer(old.buf);gl.deleteVertexArray(old.vao);}
  oldPages.filter(pair=>!activePages.includes(pair)).forEach(deletePair);
 }
 function replace(data,nextChunks,nextAtlas){const stage=prepare(data,nextChunks,nextAtlas);try{commit(stage);}catch(e){release(stage);throw e;}}
 replace(verts,chunks,atlas);
 // Separate immutable resource buffers. Texture pairs shared by exact content,
 // including the single terrain page. All readback is from actual GL objects.
 function visualTextureKey(page){return page.albedoSha256+":"+page.roughnessSha256+":"+page.row;}
 function visualTextureBytes(){return visualTextures.size*416160;}
 function visualAdditionalBytes(page){return visualTextures.has(visualTextureKey(page))?0:416160;}
 function acquireVisualTexture(page){
  const key=visualTextureKey(page);
  let item=visualTextures.get(key);
  if(item){item.refs++;return item;}
  const pair=[];
  try{
   for(const [unit,internal,fmt,raw] of [[0,gl.RGBA8,gl.RGBA,page.albedo],[1,gl.R8,gl.RED,page.roughness]]){
    const t=gl.createTexture();pair.push(t);gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,t);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);
    gl.texImage2D(gl.TEXTURE_2D,0,internal,408,204,0,fmt,gl.UNSIGNED_BYTE,raw);
    gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);
   }
   if(gl.getError()!==gl.NO_ERROR||gl.isContextLost())throw Error("Visual texture allocation failed");
   item={key,pair,refs:1,row:page.row,proof:null};visualTextures.set(key,item);return item;
  }catch(e){deletePair(pair);throw e;}finally{bindTextures(textures);}
 }
 function releaseVisualTexture(item){if(--item.refs===0){deletePair(item.pair);visualTextures.delete(item.key);}}
 function uploadVisual(projection,page){
  const item=acquireVisualTexture(page);
  let mesh;
  try{
   mesh=upload(projection.verts);
   if(gl.getError()!==gl.NO_ERROR||gl.isContextLost())throw Error("Visual buffer allocation failed");
   return {batch:mesh,texture:item,bytes:projection.verts.byteLength,atlas:page,pages:[item.pair]};
  }catch(e){if(mesh){gl.deleteBuffer(mesh.buf);gl.deleteVertexArray(mesh.vao);}releaseVisualTexture(item);throw e;}
  finally{gl.bindVertexArray(batch.vao);bindTextures(textures);}
 }
 function releaseVisual(resource){gl.deleteBuffer(resource.batch.buf);gl.deleteVertexArray(resource.batch.vao);releaseVisualTexture(resource.texture);}
 async function waitVisualUpload(signal){
  const sync=gl.fenceSync(gl.SYNC_GPU_COMMANDS_COMPLETE,0);if(!sync)throw Error("Visual GPU fence failed");gl.flush();
  const start=performance.now();
  try{for(;;){signal?.throwIfAborted();if(gl.isContextLost())throw Error("Visual GPU context lost");const s=gl.clientWaitSync(sync,0,0);if(s===gl.ALREADY_SIGNALED||s===gl.CONDITION_SATISFIED)return;if(s===gl.WAIT_FAILED||performance.now()-start>15000)throw Error("Visual GPU fence failed");await new Promise(r=>setTimeout(r,4));}}
  finally{gl.deleteSync(sync);}
 }
 function draw(m,b=null){
  gl.viewport(0,0,canvas.width,canvas.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  if(b){
   gl.uniformMatrix4fv(vp,false,m);gl.uniform3f(phase,0,0,0);gl.bindVertexArray(b.vao);gl.drawArrays(gl.TRIANGLES,0,b.count);
   return;
  }
  gl.bindVertexArray(batch.vao);
  let page=-1,road=false,lastResource=null;
  for(const c of (cachedDraws??drawList(m))){
   const resource=c.visualResource??null,index=c.materialPage??0;
   if(resource!==lastResource){gl.bindVertexArray(resource?resource.gpu.batch.vao:batch.vao);page=-1;lastResource=resource;}
   if(index!==page){
    bindTextures(resource?resource.gpu.texture.pair:activePages[index]);
    gl.uniform1i(gl.getUniformLocation(prog,"atlasRow"),resource?resource.gpu.texture.row:atlasPages(atlas)[index]?.row??0);page=index;
   }
   const isRoad=c.kind==="road";if(isRoad!==road){if(isRoad){gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(-1,-1);}else gl.disable(gl.POLYGON_OFFSET_FILL);road=isRoad;}
   gl.uniformMatrix4fv(vp,false,c.matrix);gl.uniform3fv(phase,c.origin?worldUvPhase(c.origin):[0,0,0]);gl.drawArrays(gl.TRIANGLES,c.first,c.count);
  }
  if(road)gl.disable(gl.POLYGON_OFFSET_FILL);
 }
 // Actual GPU depth test, same program: near white triangle vs far dark triangle,
 // rendered in both submission orders. Sample the center before compositing.
 const triangle=(z,g)=>[-.8,-.8,z,0,1,0,g,.8,-.8,z,0,1,0,g,0,.8,z,0,1,0,g];
 const ident=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
 const samples=[];
 for(const a of [[...triangle(-.5,.99),...triangle(.5,.1)],[...triangle(.5,.1),...triangle(-.5,.99)]]){
  const b=upload(new Float32Array(a));draw(ident,b);
  const px=new Uint8Array(4);gl.readPixels(canvas.width>>1,canvas.height>>1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
  samples.push(px[0]);gl.deleteBuffer(b.buf);gl.deleteVertexArray(b.vao);
 }
 state.depthTest={passed:samples[0]>180&&samples[0]===samples[1],samples};
 if(!state.depthTest.passed)throw Error("WebGL2 depth self-test failed");
 const lost=e=>{e.preventDefault();fail("WebGL2 context lost; recreate renderer");};
 canvas.addEventListener("webglcontextlost",lost);
 // Explicit actual WebGL2 readback, not a scene-level self-declared hash.
 function readback(stage=null,skipTextures=false){
  if(!(stage?.atlas??atlas))throw Error("GPU audit requires an external scene");
  const data=new Uint8Array(stage?.bytes??verts.byteLength);
  const oldBuffer=gl.getParameter(gl.ARRAY_BUFFER_BINDING);
  gl.bindBuffer(gl.ARRAY_BUFFER,(stage?.batch??batch).buf);
  gl.getBufferSubData(gl.ARRAY_BUFFER,0,data);
  gl.bindBuffer(gl.ARRAY_BUFFER,oldBuffer);
  if(skipTextures){if(gl.getError()!==gl.NO_ERROR)throw Error("Visual GPU vertex readback failed");return {data};}
  const old=gl.getParameter(gl.FRAMEBUFFER_BINDING), fbo=gl.createFramebuffer();
  const raw=[];
  try{
   gl.bindFramebuffer(gl.FRAMEBUFFER,fbo);
   for(const pair of (stage?.pages??activePages))for(let i=0;i<2;i++){
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,pair[i],0);
    if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error("Atlas readback framebuffer incomplete");
    const rgba=new Uint8Array(408*204*4);
    gl.readPixels(0,0,408,204,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
    raw.push(i===0?rgba:rgba.filter((_,k)=>k%4===0));
   }
   if(gl.getError()!==gl.NO_ERROR)throw Error("GPU readback failed");
  }finally{gl.bindFramebuffer(gl.FRAMEBUFFER,old);gl.deleteFramebuffer(fbo);}
  return {data,albedo:raw[0],roughness:raw[1],pages:Array.from({length:raw.length/2-1},(_,i)=>({albedo:raw[2+i*2],roughness:raw[3+i*2]}))};
 }
 return {name:"WebGL2",draw,replace,prepare,commit,abort:release,readback,uploadVisual,releaseVisual,waitVisualUpload,visualTextureBytes,visualAdditionalBytes,resize(){},dispose(){canvas.removeEventListener("webglcontextlost",lost);activePages.forEach(deletePair);gl.deleteBuffer(batch.buf);gl.deleteVertexArray(batch.vao);gl.deleteProgram(prog);}};
}
async function webgpu(){
 if(atlas?.pages?.length||manifest?.domain||horizonEnabled)throw Error("Development/multi-page GPU rendering requires WebGL2");
 if(!navigator.gpu)throw Error("WebGPU API unavailable");
 const adapter=await navigator.gpu.requestAdapter();
 if(!adapter)throw Error("WebGPU adapter unavailable");
 const device=await adapter.requestDevice();
 const info=adapter.info;
 state.adapter=info?{vendor:info.vendor,architecture:info.architecture,device:info.device,description:info.description,isFallbackAdapter:info.isFallbackAdapter}:null;
 try{
 const context=canvas.getContext("webgpu");
 if(!context)throw Error("WebGPU canvas unavailable");
 const format=navigator.gpu.getPreferredCanvasFormat();
 context.configure({device,format,alphaMode:"opaque"});
 const shader=device.createShaderModule({code:wgsl});
 const pipeline=await device.createRenderPipelineAsync({
  layout:"auto",vertex:{module:shader,entryPoint:"vs",buffers:[{arrayStride:28,attributes:[
    {shaderLocation:0,offset:0,format:"float32x3"},{shaderLocation:1,offset:12,format:"float32x3"},{shaderLocation:2,offset:24,format:"float32"}]}]},
  fragment:{module:shader,entryPoint:"fs",targets:[{format}]},primitive:{topology:"triangle-list"},
  depthStencil:{format:"depth24plus",depthWriteEnabled:true,depthCompare:"less"}
 });
 let buffer,uniforms,binds=[],textures=[];
 const alignment=device.limits.minUniformBufferOffsetAlignment;
 const stride=Math.ceil(96/alignment)*alignment;
 async function replace(data,nextChunks,nextAtlas){
  if(nextAtlas?.pages?.length)throw Error("Multi-page materials require WebGL2");
  device.pushErrorScope("validation");
  const nextBuffer=device.createBuffer({size:data.byteLength,usage:GPUBufferUsage.VERTEX|GPUBufferUsage.COPY_DST});
  const nextUniform=device.createBuffer({size:stride*nextChunks.length,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
  const nextTextures=[];
  let nextBinds,failed;
  try{
   device.queue.writeBuffer(nextBuffer,0,data);
   for(const [format,raw,bpp] of [["rgba8unorm",nextAtlas?.albedo,4],["r8unorm",nextAtlas?.roughness,1]]){
    const width=raw?408:1,height=raw?204:1;
    const texture=device.createTexture({size:[width,height],format,usage:GPUTextureUsage.TEXTURE_BINDING|GPUTextureUsage.COPY_DST});
    nextTextures.push(texture);
    device.queue.writeTexture({texture},raw??new Uint8Array(bpp).fill(255),{bytesPerRow:width*bpp,rowsPerImage:height},[width,height]);
   }
   nextBinds=nextChunks.map((_,i)=>device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:[
    {binding:0,resource:{buffer:nextUniform,offset:i*stride,size:96}},
    {binding:1,resource:nextTextures[0].createView()},
    {binding:2,resource:nextTextures[1].createView()}
   ]}));
  }catch(e){failed=e;}
  const validation=await device.popErrorScope();
  if(failed||validation){nextBuffer.destroy();nextUniform.destroy();nextTextures.forEach(t=>t.destroy());throw failed??Error(validation.message);}
  buffer?.destroy();uniforms?.destroy();textures.forEach(t=>t.destroy());
  buffer=nextBuffer;uniforms=nextUniform;binds=nextBinds;textures=nextTextures;
 }
 await replace(verts,chunks,atlas);
 let depth;
 function resize(){depth?.destroy();depth=device.createTexture({size:[canvas.width,canvas.height],format:"depth24plus",usage:GPUTextureUsage.RENDER_ATTACHMENT});}
 resize();
 function draw(m){
  const list=cachedDraws??drawList(m);
  const data=new Float32Array(24);data[16]=sky;data[17]=atlas?.row??0;data[18]=landscape?1:0;
  for(const c of list){
   data.set(c.matrix);data.set(c.origin?worldUvPhase(c.origin):[0,0,0],20);device.queue.writeBuffer(uniforms,c.slot*stride,data);
  }
  const encoder=device.createCommandEncoder();
  const pass=encoder.beginRenderPass({colorAttachments:[{view:context.getCurrentTexture().createView(),
    clearValue:{r:sky,g:sky,b:sky,a:1},loadOp:"clear",storeOp:"store"}],
   depthStencilAttachment:{view:depth.createView(),depthClearValue:1,depthLoadOp:"clear",depthStoreOp:"discard"}});
  pass.setPipeline(pipeline);pass.setVertexBuffer(0,buffer);
  for(const c of list){pass.setBindGroup(0,binds[c.slot]);pass.draw(c.count,1,c.first,0);}
  pass.end();
  device.queue.submit([encoder.finish()]);
 }
 // Execute depth order readback in the actual WebGPU pipeline (offscreen 1px).
 // Both render passes draw identical geometry in opposite submission order.
 async function depthProbe(){
  const target=device.createTexture({size:[1,1],format,usage:GPUTextureUsage.RENDER_ATTACHMENT|GPUTextureUsage.COPY_SRC});
  const zbuffer=device.createTexture({size:[1,1],format:"depth24plus",usage:GPUTextureUsage.RENDER_ATTACHMENT});
  const read=device.createBuffer({size:256,usage:GPUBufferUsage.COPY_DST|GPUBufferUsage.MAP_READ});
  const geometry=device.createBuffer({size:6*28,usage:GPUBufferUsage.VERTEX|GPUBufferUsage.COPY_DST});
  const triangle=(z,g)=>[-.8,-.8,z,0,1,0,g,.8,-.8,z,0,1,0,g,0,.8,z,0,1,0,g];
  const ident=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1,sky,0,0,0,0,0,0,0]);
  const samples=[];
  try{
   device.queue.writeBuffer(uniforms,0,ident);
   for(const v of [[...triangle(-.5,.99),...triangle(.5,.1)],[...triangle(.5,.1),...triangle(-.5,.99)]]){
    device.queue.writeBuffer(geometry,0,new Float32Array(v));
    const encoder=device.createCommandEncoder();
    const pass=encoder.beginRenderPass({
     colorAttachments:[{view:target.createView(),clearValue:{r:sky,g:sky,b:sky,a:1},loadOp:"clear",storeOp:"store"}],
     depthStencilAttachment:{view:zbuffer.createView(),depthClearValue:1,depthLoadOp:"clear",depthStoreOp:"discard"}
    });
    pass.setPipeline(pipeline);pass.setBindGroup(0,binds[0]);pass.setVertexBuffer(0,geometry);pass.draw(6);pass.end();
    encoder.copyTextureToBuffer({texture:target},{buffer:read,bytesPerRow:256},[1,1,1]);
    device.queue.submit([encoder.finish()]);
    await read.mapAsync(GPUMapMode.READ);
    samples.push(new Uint8Array(read.getMappedRange())[0]);
    read.unmap();
   }
   state.depthTest={passed:samples[0]>180&&samples[0]===samples[1],samples};
   if(!state.depthTest.passed)throw Error("WebGPU depth self-test failed");
  }finally{target.destroy();zbuffer.destroy();geometry.destroy();read.destroy();}
 }
 await depthProbe();
 let disposed=false;
 device.lost.then(info=>{if(!disposed&&backend?.name==="WebGPU")fallback("WebGPU device lost: "+info.message);});
 device.addEventListener("uncapturederror",e=>{if(!disposed&&backend?.name==="WebGPU")fallback("WebGPU error: "+e.error.message);});
 return {name:"WebGPU",draw,replace,resize,loseForTest(){if(query.has("loss-test"))device.destroy();},dispose(){disposed=true;depth.destroy();buffer.destroy();uniforms.destroy();textures.forEach(t=>t.destroy());context.unconfigure();device.destroy();}};
 }catch(e){device.destroy();throw e;}
}
function fallback(reason){
 try{
  cancelAnimationFrame(raf);backend?.dispose();backend=null;
  // Context types cannot be switched on one canvas.
  const next=canvas.cloneNode(false);canvas.replaceWith(next);canvas=next;if(fixture)attachCanvas();options.onCanvasChanged?.(canvas);
  backend=webgl();state.backend=backend.name;state.ready=true;state.error=null;
  report(reason+"; WebGL2 fallback (Rust/WASM mesh).");previous=undefined;if(!stopped&&!disposed&&!updating)raf=requestAnimationFrame(frame);
 }catch(e){fail(reason+"; "+e);}
}
function frame(now){
 if(!state.ready||stopped||disposed||updating)return;
 try{
  if(previous!==undefined){
   state.frameMs=now-previous;
   const dt=Math.min(.1,(now-previous)/1000);
   if(fixture&&!paused&&!free)elapsed+=dt;
   if(fixture&&free){
    const f=Number(keys.has("KeyW"))-Number(keys.has("KeyS"));
    const s=Number(keys.has("KeyD"))-Number(keys.has("KeyA"));
    const u=Number(keys.has("KeyE"))-Number(keys.has("KeyQ"));
    const step=dt*12/Math.max(1,Math.hypot(f,s,u));
    eye[0]=Math.max(-180,Math.min(180,eye[0]+step*(Math.sin(yaw)*f+Math.cos(yaw)*s)));
    eye[2]=Math.max(-180,Math.min(180,eye[2]+step*(-Math.cos(yaw)*f+Math.sin(yaw)*s)));
    eye[1]=Math.max(1,Math.min(100,eye[1]+step*u));
   }
  }
  previous=now;
  const start=performance.now();
  const aspect=canvas.width/canvas.height;
  let ptr;
  if(fixture)ptr=free?wasm.free_camera_ptr(...eye,yaw,pitch,aspect):wasm.camera_ptr(elapsed,aspect);
  else{
   if(!externalCamera)return;
   anchor=externalCamera.eyeCm;
   ptr=horizonEnabled?wasm.city_camera_ptr(externalCamera.yawCd*Math.PI/18000,externalCamera.pitchCd*Math.PI/18000,aspect):wasm.free_camera_ptr(0,0,0,externalCamera.yawCd*Math.PI/18000,externalCamera.pitchCd*Math.PI/18000,aspect);
  }
  const matrix=new Float32Array(wasm.memory.buffer,ptr,16);
  cachedDraws=drawList(matrix);
  backend.draw(matrix);
  state.cpuSubmitMs=performance.now()-start;
  if(state.frameMs!==null){
   state.frameSamples.push([state.frameMs,state.cpuSubmitMs]);
   if(state.frameSamples.length>300)state.frameSamples.shift();
  }
  const visible=cachedDraws??drawList(matrix);
  state.frames++;state.drawCalls=visible.length;
  state.triangles=visible.reduce((n,c)=>n+c.count/3,0);
  state.totalChunks=chunks.length+(horizonEnabled?[...visual.values()].reduce((n,r)=>n+r.chunks.filter(c=>!chunks.some(b=>rangeKey(b)===rangeKey(c))).length,0):0);state.culledChunks=state.totalChunks-visible.length;
  if(horizonEnabled)state.horizon={...visualStats(),drawCalls:visible.filter(c=>c.visualResource).length,visiblePlans:[...new Set(visible.filter(c=>c.kind===4).map(c=>c.sourceHash))].sort(),visibleFarPlans:[...new Set(visible.filter(c=>c.kind===4&&c.visualResource).map(c=>c.sourceHash))].sort(),visibleTerrain:visible.filter(c=>c.kind===10).length};
  state.gpuMeshBytes=verts.byteLength;state.gpuAtlasBytes=atlas?[atlas,...(atlas.pages??[])].reduce((n,a)=>n+a.albedo.byteLength+a.roughness.byteLength,0):0;
  state.camera=fixture?(free?[...eye]:null):externalCamera.eyeCm.map(String);
  state.worldId=manifest?.domain?null:manifest?.worldId??null;if(manifest?.domain){state.contextId=manifest.contextId;state.canonicalWorld=false;}state.sourceHashes=sceneHashes.slice();
  if(fixture)$("metrics").textContent=state.backend+" | "+canvas.width+"×"+canvas.height+" | "+state.triangles+" triangles | "+state.drawCalls+"/"+state.totalChunks+" draws | rAF Δ "+(state.frameMs?.toFixed(2)??"—")+" ms | CPU submit "+state.cpuSubmitMs.toFixed(2)+" ms";
  options.onFrame?.(state);
  raf=requestAnimationFrame(frame);
 }catch(e){if(backend?.name==="WebGPU"&&query.get("backend")!=="webgpu")fallback(String(e));else fail(e);}
}
function attachCanvas(){
 canvas.addEventListener("pointerdown",e=>{if(free){canvas.setPointerCapture(e.pointerId);drag=[e.clientX,e.clientY];}});
 canvas.addEventListener("pointermove",e=>{
  if(!drag||!free)return;
  yaw+=(e.clientX-drag[0])*.005;
  pitch=Math.max(-1.5,Math.min(1.5,pitch-(e.clientY-drag[1])*.005));
  drag=[e.clientX,e.clientY];
 });
 for(const type of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(type,()=>{drag=null;});
}

if(fixture){
$("resolution").onchange=()=>{
 const width=Number($("resolution").value);
 if(![320,640].includes(width)||!backend||!state.ready)return;
 canvas.width=width;canvas.height=width*9/16;backend.resize();
};
$("pause").onclick=()=>{paused=!paused;$("pause").textContent=paused?"Resume route":"Pause route";};
$("reset").onclick=()=>{elapsed=0;eye=[0,5,45];yaw=0;pitch=0;};
$("camera").onclick=()=>{
 free=!free;keys.clear();$("camera").textContent=free?"Orbit camera":"Free camera";
};
addEventListener("keydown",e=>{
 if(free&&["KeyW","KeyA","KeyS","KeyD","KeyQ","KeyE"].includes(e.code)&&!["SELECT","INPUT"].includes(e.target.tagName)){keys.add(e.code);e.preventDefault();}
},{signal:listeners.signal});
addEventListener("keyup",e=>keys.delete(e.code),{signal:listeners.signal});
addEventListener("blur",()=>{keys.clear();drag=null;},{signal:listeners.signal});
document.addEventListener("visibilitychange",()=>{if(document.hidden){keys.clear();drag=null;}},{signal:listeners.signal});

attachCanvas();
}
async function start(){
 if(query.get("backend")==="unsupported")throw Error("Capability negative-test mode; no renderer selected");
 // Pages packaging copies the WASM next to index.html; source checkout
 // serves the normal Cargo target path. No dependency on root URL.
 const local=["localhost","127.0.0.1","[::1]"].includes(location.hostname);
 const path=local&&!query.has("packaged")?"./target/wasm32-unknown-unknown/release/strata_a02.wasm":"./strata_a02.wasm";
 const resp=await fetch(options.wasmUrl??path);
 if(!resp.ok)throw Error("Build WASM first: HTTP "+resp.status);
 wasm=(await WebAssembly.instantiate(await resp.arrayBuffer(),{})).instance.exports;
 if(fixture){
 const len=wasm.mesh_len(),ptr=wasm.mesh_ptr();
 if(len<=0||len>2000000||len%21||ptr%4)throw Error("Invalid mesh boundary");
 verts=new Float32Array(wasm.memory.buffer,ptr,len).slice();
 if(!verts.every(Number.isFinite))throw Error("Nonfinite mesh");
 const n=wasm.chunk_count(),rp=wasm.chunk_ranges_ptr();
 if(n<1||n>64||rp%4)throw Error("Invalid chunk table");
 const ranges=new Float32Array(wasm.memory.buffer,rp,n*10).slice();
 let next=0;
 for(let i=0;i<n;i++){
  const [first,count,ox,oz,...bounds]=ranges.slice(i*10,i*10+10);
  if(first!==next||!Number.isInteger(count)||count<=0||count%3||!bounds.every(Number.isFinite)||![ox,oz].every(Number.isFinite)||bounds.slice(0,3).some((v,j)=>v>bounds[j+3]))throw Error("Invalid chunk range");
  next+=count;
  chunks.push({slot:i,first,count,ox,oz,min:bounds.slice(0,3),max:bounds.slice(3)});
 }
 if(next!==verts.length/7)throw Error("Chunk table does not cover mesh");
 }else{
  const projected=await projectScene(wasm,options.scene);
  ({manifest,verts,chunks,atlas,sourceHashes:sceneHashes}=projected);
  setCamera(options.camera);
 }
 sky=wasm.sky_gray();
 if(query.get("backend")!=="webgl"){
  try{backend=await webgpu();}catch(e){if(query.get("backend")==="webgpu")throw e;fallback(String(e));return;}
 }else backend=webgl();
 state.backend=backend.name;state.ready=true;report(backend.name+" | Rust/WASM geometry and camera | "+(fixture?"fixture only":manifest.domain?"DEV-CITY-v1 "+manifest.contextId:manifest.worldId));
 raf=requestAnimationFrame(frame);
 if(fixture&&query.has("loss-test")&&backend.name==="WebGPU")window.STRATA_A02_LOSE=()=>backend?.loseForTest?.();
}
function setCamera(pose){
 if(fixture)throw Error("External camera not available in fixture");
 if(!pose||pose.worldId!==manifest.worldId||!Array.isArray(pose.eyeCm)||pose.eyeCm.length!==3||
    !Number.isInteger(pose.yawCd)||pose.yawCd < -18000||pose.yawCd>=18000||
    !Number.isInteger(pose.pitchCd)||pose.pitchCd < -9000||pose.pitchCd>9000)throw Error("Camera world/angles");
 const cm=pose.eyeCm.map(v=>{
  if(typeof v==="bigint")return v;
  if(typeof v==="number"&&Number.isSafeInteger(v))return BigInt(v);
  if(typeof v==="string"&&/^-?[0-9]{1,14}$/.test(v))return BigInt(v);
  throw Error("Camera must use integer cm");
 });
 if(cm.some((v,i)=>{const lim=i===1?manifest.h:manifest.l;return v < -lim||v>=lim;}))throw Error("Camera bounds");
 externalCamera={worldId:manifest.worldId,eyeCm:cm,yawCd:pose.yawCd,pitchCd:pose.pitchCd};
}
// Readback evidence is constructed from either active or prepared GPU buffers.
async function describeGpu(raw,projection,revision,backendName){
  const snapshot=projection.chunks,worldId=projection.manifest.worldId,expectedAtlas=projection.atlas,expectedVerts=projection.verts;
  const batches=[];
  for(const c of snapshot){
   const bytes=raw.data.subarray(c.first*28,(c.first+c.count)*28);
   const hash=await sha(bytes);
   const materials={};
   const dv=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
   for(let i=24;i<bytes.length;i+=28){
    const material=dv.getFloat32(i,true);
    if(!Number.isInteger(material)||material<1||material>6)throw Error("GPU material ID");
    materials[material]=(materials[material]??0)+1;
   }
   batches.push({kind:c.kind,sourceHash:c.sourceHash,origin:c.origin.map(String),count:c.count,sha256:hash,materials,...(c.schema===2?{schema:2,domain:"DEV-CITY-v1",meshHash:c.meshHash,chunk:c.chunk,part:c.part,materialPage:c.materialPage}:c.kind==="road"?{domain:c.domain,terrainHash:c.terrainHash,materialPage:0}:{} )});
  }
  const albedoSha256=await sha(raw.albedo),roughnessSha256=await sha(raw.roughness);
  if(albedoSha256!==await sha(expectedAtlas.albedo)||roughnessSha256!==await sha(expectedAtlas.roughness)||
     await sha(raw.data)!==await sha(new Uint8Array(expectedVerts.buffer)))throw Error("GPU readback differs from upload");
  const pageAudits=[];
  const pages=expectedAtlas.pages??[];
  if((raw.pages??[]).length!==pages.length)throw Error("GPU material page count");
  for(let i=0;i<pages.length;i++){
   const a=await sha(raw.pages[i].albedo),r=await sha(raw.pages[i].roughness);
   if(a!==await sha(pages[i].albedo)||r!==await sha(pages[i].roughness))throw Error("GPU material page digest");
   pageAudits.push({page:i+1,albedoSha256:a,roughnessSha256:r});
  }
  const catalog=rows=>{
   const planHashes=[...new Set(rows.filter(b=>b.kind===4).map(b=>b.sourceHash))].sort();
   const tileHashes={};
   for(const b of rows.filter(b=>b.kind===10)){
    const [x,y,z]=b.origin.map(BigInt);
    if(y!==0n||x%10000n||z%10000n)throw Error("GPU terrain origin");
    const key=(x/10000n)+","+(z/10000n);
    if(key in tileHashes)throw Error("Duplicate GPU terrain tile");tileHashes[key]=b.sourceHash;
   }
   if(!Object.keys(tileHashes).length)throw Error("GPU terrain missing");
   const m=projection.manifest;
   return m.domain?{domain:m.domain,canonicalWorld:false,contextId:m.contextId,terrainWorldId:m.terrainWorldId,planHashes,tileHashes}:planHashes.length===1?{worldId,planHash:planHashes[0],tileHashes}:{worldId,planHashes,tileHashes};
  };
  const nearBatches=batches.filter((_,i)=>snapshot[i].near!==false);
  const identity=projection.manifest.domain?{domain:"DEV-CITY-v1",canonicalWorld:false,contextId:projection.manifest.contextId,terrainWorldId:projection.manifest.terrainWorldId}:{worldId};
  return {...identity,backend:backendName,revision,meshBytes:raw.data.length,batches,albedoSha256,roughnessSha256,materialPages:pageAudits,roadMeshBytes:batches.filter(b=>b.kind==="road").reduce((n,b)=>n+b.count*28,0),
          sourceCatalog:catalog(batches),nearSourceCatalog:catalog(nearBatches),nearBatches};
}
function sameCatalog(a,b){
 if(!a||!b||a.worldId!==b.worldId||a.domain!==b.domain||a.contextId!==b.contextId||a.terrainWorldId!==b.terrainWorldId||a.canonicalWorld!==b.canonicalWorld)return false;
 const plans=c=>{const p=c.planHashes??(typeof c.planHash==="string"?[c.planHash]:null);return Array.isArray(p)&&p.every(h=>typeof h==="string"&&/^[a-f0-9]{64}$/.test(h))&&new Set(p).size===p.length?JSON.stringify([...p].sort()):null;};
 const tiles=c=>JSON.stringify(Object.entries(c.tileHashes??{}).sort(([a],[b])=>a.localeCompare(b)));
 return plans(a)!==null&&plans(a)===plans(b)&&tiles(a)===tiles(b);
}

const currentProjection=()=>({manifest,verts,chunks,atlas});
const install=next=>{
 ({manifest,verts,chunks,atlas,sourceHashes:sceneHashes}=next);
 cachedDraws=null;
 state.sceneRevision=(state.sceneRevision??0)+1;
};
async function verifyVisualReadback(projection,gpu,expected,raw){
 const proof=[];
 const v=new Uint8Array(projection.verts.buffer);
 if(await sha(raw.data)!==await sha(v))throw Error("Visual GPU vertex bytes differ");
 // The same exact GL texture object may serve many terrain buffers. A
 // cached proof comes only from actual readPixels of that object, never CPU.
 const pageProof=raw.albedo?{albedo:await sha(raw.albedo),roughness:await sha(raw.roughness)}:gpu.texture.proof;
 if(!pageProof||pageProof.albedo!==gpu.atlas.albedoSha256||pageProof.roughness!==gpu.atlas.roughnessSha256)throw Error("Visual GPU texture bytes differ");
 gpu.texture.proof=pageProof;
 const by=new Map(expected.map(x=>[x.hash,x]));
 for(const c of projection.chunks){
  const hash=await sha(raw.data.subarray(c.first*28,(c.first+c.count)*28));
  if(c.kind===4){
   const e=by.get(c.meshHash);
   if(!e||e.part!=="exterior"||e.sourceHash!==c.sourceHash||e.count!==c.count||e.gpuSha256!==hash||JSON.stringify(e.origin)!==JSON.stringify(c.origin.map(String))||e.chunk!==c.chunk.join(","))throw Error("Independent exterior GPU range mismatch");
   const materials={};const d=new DataView(raw.data.buffer,raw.data.byteOffset+c.first*28,c.count*28);
   for(let j=24;j<d.byteLength;j+=28){const m=d.getFloat32(j,true);materials[m]=(materials[m]??0)+1;}
   if(JSON.stringify(Object.entries(materials).sort())!==JSON.stringify(Object.entries(e.materials).sort()))throw Error("Exterior material histogram mismatch");
   by.delete(c.meshHash);
  }
  proof.push({kind:c.kind,sourceHash:c.sourceHash,meshHash:c.meshHash??null,terrainHash:c.terrainHash??null,origin:c.origin.map(String),count:c.count,sha256:hash,part:c.part??null,lod:c.kind===4?"exterior-only":"source-terrain"});
 }
 if(by.size)throw Error("Missing exterior GPU range");
 return proof;
}
const api={
 get canvas(){return canvas;},
 getStats(){return structuredClone(state);},
 // A10 supplies exact source records and its independently verified A05
 // range catalogue. Never call this API to admit collisions or player poses.
 async putVisual(key,spec,expected=[],signal){
  if(!horizonEnabled||!manifest?.domain||!backend?.uploadVisual||disposed||!state.ready)throw Error("Visual DEV layer unavailable");
  if(typeof key!=="string"||key.length>100||visual.has(key)||visualPending.size||!Array.isArray(expected)||spec.records.length>16||spec.records.some(r=>r.near!==false||(r.kind!==10&&!(r.kind===6&&r.schema===2&&r.part==="exterior"))))throw Error("Invalid visual resource");
  const target=backend;visualPending.add(key);let gpu;
  const guard=()=>{signal?.throwIfAborted();if(disposed||target!==backend||!state.ready)throw Error("Visual backend changed");};
  try{
   guard();
   const projection=await projectScene(wasm,spec);guard();
   if(projection.manifest.contextId!==manifest.contextId||projection.manifest.terrainWorldId!==manifest.terrainWorldId||projection.chunks.some(c=>c.near!==false))throw Error("Visual context mismatch");
   const page=projection.atlas.pages?.[0]??projection.atlas;
   if((projection.atlas.pages?.length??0)>1||visual.size>=VISUAL_COUNT||visualBytes+target.visualTextureBytes()+target.visualAdditionalBytes(page)+projection.verts.byteLength>VISUAL_LIMIT)throw Error("Visual residency budget");
   gpu=target.uploadVisual(projection,page);
   await target.waitVisualUpload(signal);guard();
   const proof=await verifyVisualReadback(projection,gpu,expected,target.readback(gpu,!!gpu.texture.proof));guard();
   const resident={gpu,chunks:projection.chunks,proof,meshBytes:projection.verts.byteLength,atlasSha256:[page.albedoSha256,page.roughnessSha256]};
   visual.set(key,resident);visualBytes+=resident.meshBytes;visualLoads++;gpu=null;
   visualPeakBytes=Math.max(visualPeakBytes,visualBytes+target.visualTextureBytes());cachedDraws=null;
   return structuredClone(proof);
  }finally{if(gpu)target.releaseVisual(gpu);visualPending.delete(key);}
 },
 evictVisual(key){
  const r=visual.get(key);if(!r)return false;
  backend.releaseVisual(r.gpu);visual.delete(key);visualBytes-=r.meshBytes;visualEvictions++;cachedDraws=null;return true;
 },
 visualStats,
 // Readback the live visual resources, with their own noncanonical catalogue.
 async auditVisual(){
  if(!horizonEnabled||!backend?.readback||disposed)throw Error("Visual audit unavailable");
  const target=backend,rows=[...visual.entries()],out=[],textureProofs=new Map();
  for(const [key,r] of rows){
   const tex=r.gpu.texture,prior=textureProofs.get(tex),raw=target.readback(r.gpu,!!prior);
   const proof=prior??[await sha(raw.albedo),await sha(raw.roughness)];textureProofs.set(tex,proof);
   if(proof[0]!==r.atlasSha256[0]||proof[1]!==r.atlasSha256[1])throw Error("Resident visual texture changed");
   for(const [i,c] of r.chunks.entries())if(await sha(raw.data.subarray(c.first*28,(c.first+c.count)*28))!==r.proof[i].sha256)throw Error("Resident visual range changed");
   if(visual.get(key)!==r||target!==backend)throw Error("Stale visual audit");
   out.push({key,ranges:structuredClone(r.proof),atlasSha256:r.atlasSha256.slice()});
  }
  if(rows.length!==visual.size)throw Error("Stale visual audit");
  return {domain:"DEV-CITY-v1-visual-only",contextId:manifest.contextId,terrainWorldId:manifest.terrainWorldId,...visualStats(),actualTextureReadbacks:textureProofs.size,resources:out};
 },
 async auditGpu(){
  if(fixture||disposed||updating||!state.ready||!backend?.readback)throw Error("Actual GPU audit unavailable on this backend");
  const target=backend, revision=state.sceneRevision??0;
  const audit=await describeGpu(target.readback(),currentProjection(),revision,target.name);
  if(disposed||updating||backend!==target||(state.sceneRevision??0)!==revision)throw Error("Stale GPU audit");
  return audit;
 },
 // A10 transaction: stage a complete source-verified GPU working set while
 // the old scene remains drawable. No physics mutation or implicit commit.
 async prepareScene(spec,{generation,expectedCatalog,expectedNearCatalog,signal}={}){
  if(fixture||disposed||updating||preparing||staged||!state.ready||!backend?.prepare)
   throw Error("Transactional WebGL2 scene preparation unavailable");
  if(!Number.isSafeInteger(generation)||generation<=newestGeneration||!expectedCatalog)
   throw Error("Invalid or stale working-set generation");
  newestGeneration=generation;preparing=true;
  const target=backend,revision=(state.sceneRevision??0)+1;
  let gpu;
  const guard=()=>{
   if(signal?.aborted)throw new DOMException("Stale scene","AbortError");
   if(disposed||target!==backend||!state.ready)throw Error("Backend changed during preparation");
  };
  try{
   guard();
   const next=await projectScene(wasm,spec);
   if(next.manifest.worldId!==manifest.worldId||next.manifest.domain!==manifest.domain||next.manifest.terrainWorldId!==manifest.terrainWorldId)throw Error("Scene world change requires new renderer");
   guard();gpu=target.prepare(next.verts,next.chunks,next.atlas);
   const audit=await describeGpu(target.readback(gpu),next,revision,target.name);
   guard();
   if(!sameCatalog(audit.sourceCatalog,expectedCatalog))throw Error("Prepared GPU source catalog mismatch");
   if((next.manifest.domain||expectedNearCatalog)&&!sameCatalog(audit.nearSourceCatalog,expectedNearCatalog))throw Error("Prepared near GPU catalog mismatch");
   staged={generation,target,gpu,next,audit};gpu=null;
   return {generation,audit:structuredClone(audit)};
  }finally{if(gpu)target.abort(gpu);preparing=false;}
 },
 commitScene(generation){
  if(!staged||staged.generation!==generation||disposed||staged.target!==backend||!state.ready)
   throw Error("Stale or unavailable working-set commit");
  const s=staged;s.target.commit(s.gpu);install(s.next);staged=null;
  return structuredClone(s.audit);
 },
 abortScene(generation){
  if(!staged||staged.generation!==generation)throw Error("Stale working-set abort");
  staged.target.abort(staged.gpu);staged=null;
 },
 setCamera,
 setQuality(width){
  if(![320,640].includes(width)||disposed)throw Error("Unsupported quality");
  canvas.width=width;canvas.height=width*9/16;backend?.resize();
 },
 pause(value=true){
  if(disposed)return;stopped=Boolean(value);cancelAnimationFrame(raf);previous=undefined;
  if(!stopped&&!updating&&state.ready)raf=requestAnimationFrame(frame);
 },
 async replaceScene(spec,signal){
  if(fixture||disposed||updating||preparing||staged||!state.ready)throw Error("Scene update unavailable");
  updating=true;cancelAnimationFrame(raf);
  try{
   const next=await projectScene(wasm,spec);
   if(signal?.aborted)throw new DOMException("Stale scene","AbortError");
   if(next.manifest.worldId!==manifest.worldId)throw Error("Scene world change requires a new renderer");
   if(disposed)throw Error("Renderer disposed");
   const target=backend;
   await target.replace(next.verts,next.chunks,next.atlas);
   if(disposed||target!==backend)throw Error("Backend changed during scene replacement");
   install(next);
  }finally{updating=false;previous=undefined;if(!stopped&&!disposed&&state.ready)raf=requestAnimationFrame(frame);}
 },
 dispose(){
  if(disposed)return;disposed=true;stopped=true;state.ready=false;cancelAnimationFrame(raf);listeners.abort();if(staged){staged.target.abort(staged.gpu);staged=null;}for(const r of visual.values())backend?.releaseVisual(r.gpu);visual.clear();visualBytes=0;backend?.dispose();backend=null;
 }
};
try{await start();if(!state.ready)throw Error(state.error??"Renderer unavailable");return api;}
catch(e){fail(e);api.dispose();throw e;}
}

