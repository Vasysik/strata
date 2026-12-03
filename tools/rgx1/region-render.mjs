import {cameraFromA07} from '../render/camera.mjs';
const need=(v,m)=>{if(!v)throw Error(m)};
const hash=async b=>[...new Uint8Array(await crypto.subtle.digest('SHA-256',b))].map(x=>x.toString(16).padStart(2,'0')).join('');
export const C='79dca800f5b26597ecb39b7cc487d525a1154a1d662cb798856e8cb0e8b7c17d';
const O=[1600000,0,1690000];
export async function makeView(canvas){
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:false,preserveDrawingBuffer:false});need(gl,'WebGL2 required');
 let lost=false;canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();lost=true});
 const code=new Uint8Array(await (await fetch(new URL('../render/strata_a02.wasm',import.meta.url))).arrayBuffer());
 need(await hash(code)==='1a415ad2a8f9609faf2bd31c2708df1de2027a9e40f2f7a50554086da6b2c118','A02 camera WASM');
 const a=(await WebAssembly.instantiate(code,{})).instance.exports;
 function prog(v,f){const p=gl.createProgram();for(const [type,src] of [[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){
 const sh=gl.createShader(type);gl.shaderSource(sh,src);gl.compileShader(sh);need(gl.getShaderParameter(sh,gl.COMPILE_STATUS),gl.getShaderInfoLog(sh));gl.attachShader(p,sh);gl.deleteShader(sh)}
 gl.linkProgram(p);need(gl.getProgramParameter(p,gl.LINK_STATUS),gl.getProgramInfoLog(p));return p}
 const h='#version 300 es\n';
 const land=prog(h+`layout(location=0) in ivec3 p;
 uniform vec3 delta,origin;uniform mat4 vp;out vec3 local;out vec3 ray;
 void main(){local=vec3(p)*.01+origin;ray=vec3(p)*.01+delta;gl_Position=vp*vec4(ray,1.);
 // Keep original A02 eye, FOV, pitch and yaw. City camera clips at 750 m;
 // replace DEPTH ONLY with 0.2..6000 m, enough for both 4 km source pages.
 gl_Position.z=((6000.+.2)/(6000.-.2))*gl_Position.w-2.*6000.*.2/(6000.-.2);}`,
 h+`precision highp float;in vec3 local;in vec3 ray;out vec4 col;
 float noise2(vec2 x){vec2 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);vec4 h=fract(sin(mod(vec4(dot(i,vec2(17.31,41.73)))+vec4(0.,17.31,41.73,59.04),433.))*4571.17);return mix(mix(h.x,h.y,f.x),mix(h.z,h.w,f.x),f.y);}
 void main(){vec3 n=normalize(cross(dFdx(ray),dFdy(ray)));if(n.y<0.)n=-n;
 float shade=.68+.27*dot(n,normalize(vec3(-.72,.59,.22)));
 vec2 x=local.xz;
 float a=noise2(x*.12),b=noise2(x*.43),c=noise2(x*1.7);
 float lod=clamp(1.-length(ray)/100.,0.,1.);float fine=noise2(x*vec2(4.0,6.7));
 float strata=.5+.5*sin(local.y*.21+a*3.);float rock=smoothstep(.018,.19,1.-n.y);
 float tuft=smoothstep(.48,.77,c*.54+b*.28+fine*.18);
 float shale=smoothstep(.67,.84,noise2(x*1.3+.7)*.4+b*.38+a*.22);
 vec3 heath=mix(vec3(.186,.203,.171),vec3(.445,.429,.299),smoothstep(.20,.80,a*.45+b*.35+c*.20));
 heath=mix(heath,vec3(.375,.355,.235),tuft*lod*.65);
 vec3 stone=mix(vec3(.244,.252,.234),vec3(.48,.466,.407),strata*.4+b*.36+c*.24);
 heath=mix(heath,stone,shale*.8);heath+=(fine-.5)*.064*lod;
 stone+=(fine-.5)*.084*lod;
 vec3 base=mix(heath,stone,rock)*shade;float fog=1.-exp(-length(ray)*.00073);
 col=vec4(mix(base,vec3(.608,.644,.635),fog),1.);}`);
 const sky=prog(h+`out vec2 uv;void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p*2.-1.;gl_Position=vec4(uv,1.,1.);}`,
 h+`precision highp float;in vec2 uv;uniform float pitch,yaw;out vec4 col;
 void main(){float y=clamp(uv.y*.57+pitch,0.,1.);float grain=.006*sin(uv.y*29.+sin(uv.x*2.7+yaw)*1.3);
 vec3 c=mix(vec3(.608,.644,.635),vec3(.337,.389,.405),sqrt(y));col=vec4(c+grain*y,1.);}`);
 const U=(p,n)=>gl.getUniformLocation(p,n),ul={vp:U(land,'vp'),origin:U(land,'origin'),delta:U(land,'delta'),yaw:U(sky,'yaw'),pitch:U(sky,'pitch')};let active=[],draws=0,frames=0;
 function live(){need(!lost&&!gl.isContextLost(),'Lost regional GPU context');}
 return {async stage(page){live();need(page.heights instanceof Int32Array&&page.heights.length===5043&&page.indices instanceof Uint16Array&&page.indices.length===9600,'Wrong ground arrays');
 const vao=gl.createVertexArray();gl.bindVertexArray(vao);const bufs=[];const sums=[];
 try{for(const [target,typed] of [[gl.ARRAY_BUFFER,page.heights],[gl.ELEMENT_ARRAY_BUFFER,page.indices]]){
 gl.bindVertexArray(vao);const buf=gl.createBuffer();bufs.push(buf);gl.bindBuffer(target,buf);gl.bufferData(target,typed,gl.STATIC_DRAW);
 const raw=new Uint8Array(typed.buffer,typed.byteOffset,typed.byteLength),back=new Uint8Array(raw.length);gl.getBufferSubData(target,0,back);
 need(gl.getError()===gl.NO_ERROR&&raw.every((x,i)=>x===back[i]),'GPU ground byte mismatch');sums.push(await hash(back));
 }gl.bindVertexArray(vao);gl.bindBuffer(gl.ARRAY_BUFFER,bufs[0]);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,bufs[1]);gl.vertexAttribIPointer(0,3,gl.INT,0,0);gl.enableVertexAttribArray(0);live();need(gl.getError()===gl.NO_ERROR,'GPU attach');
 return {vao,bufs,origin:[page.origin[0],0,page.origin[1]],rx:page.rx,rz:page.rz,hash:page.nature,water:page.water,readback:sums,bytes:page.heights.byteLength+page.indices.byteLength};}
 catch(e){for(const b of bufs)gl.deleteBuffer(b);gl.deleteVertexArray(vao);throw e;}
 },commit(item){active.push(item)},drop(item){for(const b of item.bufs)gl.deleteBuffer(b);gl.deleteVertexArray(item.vao)},quality(q){canvas.width=q;canvas.height=q*9/16},
 draw(eye,yaw,pitch){live();const yy=((Math.round(yaw*18000/Math.PI)+18000+36000)%36000)-18000,pp=Math.round(pitch*18000/Math.PI),cam=cameraFromA07(C,O,{eye},yy,pp),origin=cam.eyeCm.map(Number);
 const ptr=a.city_camera_ptr(yy*Math.PI/18000,pp*Math.PI/18000,canvas.width/canvas.height),vp=new Float32Array(a.memory.buffer,ptr,16);
 gl.viewport(0,0,canvas.width,canvas.height);gl.clear(gl.DEPTH_BUFFER_BIT);gl.disable(gl.DEPTH_TEST);gl.disable(gl.CULL_FACE);gl.useProgram(sky);gl.uniform1f(ul.pitch,pitch);gl.uniform1f(ul.yaw,yaw);gl.bindVertexArray(null);gl.drawArrays(gl.TRIANGLES,0,3);
 gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LESS);gl.useProgram(land);gl.uniformMatrix4fv(ul.vp,false,vp);
 for(const p of active){gl.uniform3fv(ul.origin,p.origin.map((v,i)=>(v-O[i])*.01));gl.uniform3fv(ul.delta,p.origin.map((v,i)=>(v-origin[i])*.01));gl.bindVertexArray(p.vao);gl.drawElements(gl.TRIANGLES,9600,gl.UNSIGNED_SHORT,0);draws++}
 live();need(gl.getError()===gl.NO_ERROR,'GPU regional draw');frames++;
 },audit:()=>({backend:'WebGL2',camera:'A02 city WASM / A07 body eye',frames,draws,pages:active.map(({rx,rz,hash,water,readback,bytes})=>({rx,rz,hash,water,readback,bytes,triangles:3200}))})}
}
