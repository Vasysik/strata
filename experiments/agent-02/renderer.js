// Browser API glue only: Rust owns fixture vertices and perspective/view matrix.
const $=id=>document.getElementById(id);
let canvas=$("view"), backend, wasm, verts, sky, raf, paused=false, elapsed=0, previous, chunks=[];
let free=false, eye=[0,5,45], yaw=0, pitch=0, drag=null;
const keys=new Set();
const query=new URLSearchParams(location.search);
const state=window.STRATA_A02={ready:false,backend:null,frames:0,drawCalls:0,triangles:0,frameMs:null,cpuSubmitMs:null,error:null,depthTest:null,frameSamples:[],adapter:null};
const report=s=>$("status").textContent=s;
const fail=e=>{state.ready=false;state.error=String(e);report("Renderer unavailable: "+e);cancelAnimationFrame(raf);};
// Conservative homogeneous clip-space AABB test. Reject only if every
// corner is outside the SAME plane (OpenGL clip depth, before WGSL conversion).
function chunkMatrix(m,c){
 const n=new Float32Array(m);
 for(let row=0;row<4;row++)n[12+row]=m[12+row]+m[row]*c.ox+m[8+row]*c.oz;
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
  if(query.get("cull")==="off"||visible(matrix,c))list.push({...c,matrix});
 }
 return list;
}
const glVS=`#version 300 es
layout(location=0) in vec3 p;
layout(location=1) in vec3 n;
layout(location=2) in float a;
uniform mat4 vp;
out float gray;out float distanceZ;
void main(){
  gl_Position=vp*vec4(p,1.);
  distanceZ=gl_Position.w;
  gray=a*(.59+.41*max(0.,dot(normalize(n),normalize(vec3(-.4,.85,.35)))));
}`;
const glFS=`#version 300 es
precision highp float;
in float gray;in float distanceZ;uniform float sky;
out vec4 color;
void main(){
 float f=1.-exp(-max(0.,distanceZ)*.012);
 float g=floor(mix(gray,sky,f)*31.+.5)/31.;
 color=vec4(g,g,g,1.);
}`;
const wgsl=`
struct Uniforms { vp:mat4x4<f32>, sky:vec4<f32> }
@group(0) @binding(0) var<uniform> u:Uniforms;
struct Out { @builtin(position) pos:vec4<f32>, @location(0) gray:f32, @location(1) distanceZ:f32 }
@vertex fn vs(@location(0) p:vec3<f32>,@location(1) n:vec3<f32>,@location(2) a:f32)->Out {
 var o:Out;
 let clip=u.vp*vec4<f32>(p,1.);
 o.pos=vec4<f32>(clip.xy,(clip.z+clip.w)*0.5,clip.w);
 o.distanceZ=clip.w;
 o.gray=a*(0.59+0.41*max(0.,dot(normalize(n),normalize(vec3<f32>(-0.4,0.85,0.35)))));
 return o;
}
@fragment fn fs(o:Out)->@location(0) vec4<f32>{
 let f=1.-exp(-max(0.,o.distanceZ)*0.012);
 let g=floor(mix(o.gray,u.sky.x,f)*31.+0.5)/31.;
 return vec4<f32>(g,g,g,1.);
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
 gl.useProgram(prog);const vp=gl.getUniformLocation(prog,"vp");
 gl.uniform1f(gl.getUniformLocation(prog,"sky"),sky);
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
 const batch=upload(verts);
 function draw(m,b=null){
  gl.viewport(0,0,canvas.width,canvas.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
  if(b){
   gl.uniformMatrix4fv(vp,false,m);gl.bindVertexArray(b.vao);gl.drawArrays(gl.TRIANGLES,0,b.count);
   return;
  }
  gl.bindVertexArray(batch.vao);
  for(const c of drawList(m)){
   gl.uniformMatrix4fv(vp,false,c.matrix);gl.drawArrays(gl.TRIANGLES,c.first,c.count);
  }
 }
 // Actual GPU depth test, same program: near white triangle vs far dark triangle,
 // rendered in both submission orders. Sample the center before compositing.
 const triangle=(z,g)=>[-.8,-.8,z,0,1,0,g,.8,-.8,z,0,1,0,g,0,.8,z,0,1,0,g];
 const ident=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]);
 const samples=[];
 for(const a of [[...triangle(-.5,1),...triangle(.5,.1)],[...triangle(.5,.1),...triangle(-.5,1)]]){
  const b=upload(new Float32Array(a));draw(ident,b);
  const px=new Uint8Array(4);gl.readPixels(canvas.width>>1,canvas.height>>1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);
  samples.push(px[0]);gl.deleteBuffer(b.buf);gl.deleteVertexArray(b.vao);
 }
 state.depthTest={passed:samples[0]>180&&samples[0]===samples[1],samples};
 if(!state.depthTest.passed)throw Error("WebGL2 depth self-test failed");
 canvas.addEventListener("webglcontextlost",e=>{e.preventDefault();fail("WebGL2 context lost; reload to retry");});
 return {name:"WebGL2",draw,resize(){},dispose(){gl.deleteBuffer(batch.buf);gl.deleteVertexArray(batch.vao);gl.deleteProgram(prog);}};
}
async function webgpu(){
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
 const buffer=device.createBuffer({size:verts.byteLength,usage:GPUBufferUsage.VERTEX|GPUBufferUsage.COPY_DST});
 device.queue.writeBuffer(buffer,0,verts);
 // Separate aligned uniform slots/bindings prevent write-after-write aliasing
 // between draws. One finite static vertex allocation, no per-frame mesh uploads.
 const alignment=device.limits.minUniformBufferOffsetAlignment;
 const stride=Math.ceil(80/alignment)*alignment;
 const uniforms=device.createBuffer({size:stride*chunks.length,usage:GPUBufferUsage.UNIFORM|GPUBufferUsage.COPY_DST});
 const binds=chunks.map((_,i)=>device.createBindGroup({layout:pipeline.getBindGroupLayout(0),entries:[{binding:0,resource:{buffer:uniforms,offset:i*stride,size:80}}]}));
 let depth;
 function resize(){depth?.destroy();depth=device.createTexture({size:[canvas.width,canvas.height],format:"depth24plus",usage:GPUTextureUsage.RENDER_ATTACHMENT});}
 resize();
 function draw(m){
  const list=drawList(m);
  const data=new Float32Array(20);data[16]=sky;
  for(const c of list){
   data.set(c.matrix);device.queue.writeBuffer(uniforms,c.slot*stride,data);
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
  const ident=new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1,sky,0,0,0]);
  const samples=[];
  try{
   device.queue.writeBuffer(uniforms,0,ident);
   for(const v of [[...triangle(-.5,1),...triangle(.5,.1)],[...triangle(.5,.1),...triangle(-.5,1)]]){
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
 return {name:"WebGPU",draw,resize,loseForTest(){if(query.has("loss-test"))device.destroy();},dispose(){disposed=true;depth.destroy();buffer.destroy();uniforms.destroy();context.unconfigure();device.destroy();}};
 }catch(e){device.destroy();throw e;}
}
function fallback(reason){
 try{
  cancelAnimationFrame(raf);backend?.dispose();backend=null;
  // Context types cannot be switched on one canvas.
  const next=canvas.cloneNode(false);canvas.replaceWith(next);canvas=next;attachCanvas();
  backend=webgl();state.backend=backend.name;state.ready=true;state.error=null;
  report(reason+"; WebGL2 fallback (Rust/WASM mesh).");previous=undefined;raf=requestAnimationFrame(frame);
 }catch(e){fail(reason+"; "+e);}
}
function frame(now){
 if(!state.ready)return;
 try{
  if(previous!==undefined){
   state.frameMs=now-previous;
   const dt=Math.min(.1,(now-previous)/1000);
   if(!paused&&!free)elapsed+=dt;
   if(free){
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
  const ptr=free?wasm.free_camera_ptr(...eye,yaw,pitch,aspect):wasm.camera_ptr(elapsed,aspect);
  const matrix=new Float32Array(wasm.memory.buffer,ptr,16);
  backend.draw(matrix);
  state.cpuSubmitMs=performance.now()-start;
  if(state.frameMs!==null){
   state.frameSamples.push([state.frameMs,state.cpuSubmitMs]);
   if(state.frameSamples.length>300)state.frameSamples.shift();
  }
  const visible=drawList(matrix);
  state.frames++;state.drawCalls=visible.length;
  state.triangles=visible.reduce((n,c)=>n+c.count/3,0);
  state.totalChunks=chunks.length;state.culledChunks=chunks.length-visible.length;
  state.gpuMeshBytes=verts.byteLength;state.camera=free?[...eye]:null;
  $("metrics").textContent=state.backend+" | "+canvas.width+"×"+canvas.height+" | "+state.triangles+" triangles | "+state.drawCalls+"/"+state.totalChunks+" draws | rAF Δ "+(state.frameMs?.toFixed(2)??"—")+" ms | CPU submit "+state.cpuSubmitMs.toFixed(2)+" ms";
  raf=requestAnimationFrame(frame);
 }catch(e){if(backend?.name==="WebGPU"&&query.get("backend")!=="webgpu")fallback(String(e));else fail(e);}
}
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
});
addEventListener("keyup",e=>keys.delete(e.code));
addEventListener("blur",()=>{keys.clear();drag=null;});
document.addEventListener("visibilitychange",()=>{if(document.hidden){keys.clear();drag=null;}});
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
attachCanvas();
async function start(){
 if(query.get("backend")==="unsupported")throw Error("Capability negative-test mode; no renderer selected");
 // Pages packaging copies the WASM next to index.html; source checkout
 // serves the normal Cargo target path. No dependency on root URL.
 const local=["localhost","127.0.0.1","[::1]"].includes(location.hostname);
 const path=local&&!query.has("packaged")?"./target/wasm32-unknown-unknown/release/strata_a02.wasm":"./strata_a02.wasm";
 const resp=await fetch(path);
 if(!resp.ok)throw Error("Build WASM first: HTTP "+resp.status);
 wasm=(await WebAssembly.instantiate(await resp.arrayBuffer(),{})).instance.exports;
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
 sky=wasm.sky_gray();
 if(query.get("backend")!=="webgl"){
  try{backend=await webgpu();}catch(e){if(query.get("backend")==="webgpu")throw e;fallback(String(e));return;}
 }else backend=webgl();
 state.backend=backend.name;state.ready=true;report(backend.name+" | Rust/WASM geometry and camera | fixture only");
 raf=requestAnimationFrame(frame);
 if(query.has("loss-test")&&backend.name==="WebGPU")window.STRATA_A02_LOSE=()=>backend?.loseForTest?.();
}
start().catch(fail);
