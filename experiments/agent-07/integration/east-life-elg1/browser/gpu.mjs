import {sha} from './scene.mjs';
const V=`#version 300 es
precision highp float;layout(location=0)in vec3 position;layout(location=1)in vec3 n;
layout(location=2)in float kind;layout(location=3)in float id;
uniform vec3 eye;uniform vec3 front;uniform vec3 right;uniform vec3 up;uniform vec2 foc;
out vec3 p;out vec3 norm;flat out int material;flat out int owner;out float dist;
void main(){p=position;norm=n;material=int(kind);owner=int(id);vec3 q=p-eye;float z=dot(q,front);
gl_Position=vec4(dot(q,right)*foc.x,dot(q,up)*foc.y,z*1.00030-0.06001,z);dist=length(q);}`;
const F=`#version 300 es
precision highp float;precision highp int;in vec3 p;in vec3 norm;in float dist;
flat in int material;flat in int owner;layout(location=0) out vec4 paint;layout(location=1) out vec4 pick;
float noise2(vec2 a){vec2 b=floor(a),t=fract(a);t=t*t*(3.-2.*t);return mix(mix(fract(sin(dot(b,vec2(57.7,125.3)))*3797.32),fract(sin(dot(b+vec2(1,0),vec2(57.7,125.3)))*3797.32),t.x),mix(fract(sin(dot(b+vec2(0,1),vec2(57.7,125.3)))*3797.32),fract(sin(dot(b+1.,vec2(57.7,125.3)))*3797.32),t.x),t.y);}
const vec3 base[10]=vec3[10](vec3(.31,.33,.27),vec3(.53,.53,.45),vec3(.49,.48,.43),vec3(.25,.26,.25),vec3(.42,.43,.40),vec3(.40,.50,.49),vec3(.42,.43,.41),vec3(.44,.45,.43),vec3(.43,.45,.43),vec3(.48,.33,.25));
void main(){vec3 n=normalize(norm);vec2 uv=abs(n.y)>.65?p.xz:(abs(n.x)>.65?p.zy:p.xy);int m=material;
 float coarse=noise2(uv*.37),grain=noise2(uv*10.0);vec3 col=base[m]*(.88+.20*coarse+.10*(grain-.5));
 if((m==1||m==2)&&abs(n.y)<.65){
 vec2 panel=abs(fract((uv+vec2(.55,.02))/vec2(3.2,2.1))-.5)*vec2(3.2,2.1);float seam=1.-smoothstep(.007,.03,min(panel.x,panel.y));col*=1.-.24*seam;
 float damp=1.-smoothstep(0.,2.2,p.y);col*=1.-damp*(.13+.16*noise2(vec2(uv.x*1.4,p.y*.4)));}
 if(m==6||m==8||m==9){float ridge=sin(uv.x*34.);col*=.91+.09*ridge;col=mix(col,vec3(.39,.27,.20),.24*noise2(vec2(uv.x*.8,uv.y*.19)));}
 if(m==0)col=mix(col,vec3(.36,.34,.29),.35*noise2(uv*.10));if(m==5)col*=.7+.3*coarse;
 float lit=.67+.29*max(dot(n,normalize(vec3(.33,.86,-.34))),0.)+.06*max(n.y,0.);
 col*=lit;col=mix(col,vec3(.64,.68,.67),1.-exp(-dist*.004));paint=vec4(col,1);pick=vec4(float(owner)/255.,0.,0.,1.);}`;
export async function renderer(canvas,scene){
 const gl=canvas.getContext('webgl2',{alpha:false,antialias:false,preserveDrawingBuffer:false});if(!gl)throw Error('WebGL2 unavailable');
 function shader(k,s){let a=gl.createShader(k);gl.shaderSource(a,s);gl.compileShader(a);if(!gl.getShaderParameter(a,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(a));return a}
 const program=gl.createProgram();gl.attachShader(program,shader(gl.VERTEX_SHADER,V));gl.attachShader(program,shader(gl.FRAGMENT_SHADER,F));gl.linkProgram(program);
 if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));gl.useProgram(program);
 const un=n=>gl.getUniformLocation(program,n),uniforms=Object.fromEntries(['eye','front','right','up','foc'].map(n=>[n,un(n)]));
 const buffer=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,buffer);gl.bufferData(gl.ARRAY_BUFFER,scene.data,gl.STATIC_DRAW);
 const verify=new Float32Array(scene.data.length);gl.getBufferSubData(gl.ARRAY_BUFFER,0,verify);
 const gpuSHA=await sha(new Uint8Array(verify.buffer));if(gpuSHA!==await sha(new Uint8Array(scene.data.buffer)))throw Error('GPU readback mismatch');
 [3,3,1,1].forEach((size,i)=>{gl.enableVertexAttribArray(i);gl.vertexAttribPointer(i,size,gl.FLOAT,false,32,[0,12,24,28][i]);});
 const width=canvas.width,height=canvas.height,fb=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,fb);
 for(let i=0;i<2;i++){const tex=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,tex);gl.texStorage2D(gl.TEXTURE_2D,1,gl.RGBA8,width,height);
 gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0+i,gl.TEXTURE_2D,tex,0);}
 const dep=gl.createRenderbuffer();gl.bindRenderbuffer(gl.RENDERBUFFER,dep);gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,width,height);
 gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,dep);gl.drawBuffers([gl.COLOR_ATTACHMENT0,gl.COLOR_ATTACHMENT1]);
 if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error('MRT incomplete');gl.enable(gl.DEPTH_TEST);gl.disable(gl.DITHER);
 const tri=scene.data.length/24;let frames=0;
 function draw(eye,yaw,pitch){
 const sy=Math.sin(yaw),cy=Math.cos(yaw),sp=Math.sin(pitch),cp=Math.cos(pitch);gl.bindFramebuffer(gl.FRAMEBUFFER,fb);gl.viewport(0,0,width,height);
 gl.clearBufferfv(gl.COLOR,0,[.61,.66,.68,1]);gl.clearBufferfv(gl.COLOR,1,[0,0,0,0]);gl.clearBufferfv(gl.DEPTH,0,[1]);
 gl.uniform3fv(uniforms.eye,eye.map((x,i)=>x-scene.origin[i]));gl.uniform3f(uniforms.front,sy*cp,sp,-cy*cp);gl.uniform3f(uniforms.right,cy,0,sy);gl.uniform3f(uniforms.up,-sy*sp,cp,cy*sp);
 gl.uniform2f(uniforms.foc,1.48*height/width,1.48);gl.drawArrays(gl.TRIANGLES,0,tri*3);gl.readBuffer(gl.COLOR_ATTACHMENT0);gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,null);
 gl.blitFramebuffer(0,0,width,height,0,0,width,height,gl.COLOR_BUFFER_BIT,gl.NEAREST);frames++;
 }
 function audit(withCoverage=false){gl.bindFramebuffer(gl.READ_FRAMEBUFFER,fb);gl.readBuffer(gl.COLOR_ATTACHMENT1);const px=new Uint8Array(4);gl.readPixels(width>>1,height>>1,1,1,gl.RGBA,gl.UNSIGNED_BYTE,px);const id=scene.owners[px[0]]??null;let coverage;if(withCoverage){const buf=new Uint8Array(width*height*4),counts={};gl.readPixels(0,0,width,height,gl.RGBA,gl.UNSIGNED_BYTE,buf);for(let n=0;n<buf.length;n+=4){const key=scene.owners[buf[n]],role=scene.model.world_solids[key]?.solid.role??key??'sky';counts[role]=(counts[role]??0)+1;}coverage=counts;}gl.readBuffer(gl.COLOR_ATTACHMENT0);
 if(gl.getError()!==gl.NO_ERROR)throw Error('WebGL failure');return {frames,gpuSHA,coverage,triangles:tri,center:id,role:scene.model.world_solids[id]?.solid.role??null,version:gl.getParameter(gl.VERSION)};}
 return {draw,audit};
}
