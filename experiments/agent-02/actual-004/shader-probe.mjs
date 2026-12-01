// Independent readback probe of the *exact existing* A02 GLSL fragment shader
// using actual A06 texture bytes, not a second scene renderer.
export async function probeAtlas(){
 const get=async p=>{const r=await fetch(p);if(!r.ok)throw Error(p);return r;};
 const text=await (await get("./renderer.js")).text(), fs=text.match(/const glFS=`([\s\S]*?)`;/)[1];
 const meta=await (await get("./scene.json")).json();
 const albedo=new Uint8Array(await (await get(meta.atlas.albedo)).arrayBuffer());
 const rough=new Uint8Array(await (await get(meta.atlas.roughness)).arrayBuffer());
 const canvas=document.createElement("canvas");canvas.width=1;canvas.height=1;
 const gl=canvas.getContext("webgl2",{antialias:false,preserveDrawingBuffer:true});if(!gl)throw Error("probe GL unavailable");
 const compile=(type,source)=>{let s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s;};
 const vs=compile(gl.VERTEX_SHADER,`#version 300 es
 uniform vec2 point;uniform int id;uniform float lightValue;uniform float distValue;
 out float gray;out float distanceZ;out vec2 uv;out float light;flat out int material;
 void main(){vec2 p=gl_VertexID==0?vec2(-1.,-1.):gl_VertexID==1?vec2(3.,-1.):vec2(-1.,3.);gl_Position=vec4(p,0.,1.);gray=0.;distanceZ=distValue;uv=point;light=lightValue;material=id;}`);
 const frag=compile(gl.FRAGMENT_SHADER,fs),prog=gl.createProgram();gl.attachShader(prog,vs);gl.attachShader(prog,frag);gl.linkProgram(prog);if(!gl.getProgramParameter(prog,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(prog));gl.useProgram(prog);
 gl.bindVertexArray(gl.createVertexArray());gl.pixelStorei(gl.UNPACK_ALIGNMENT,1);gl.disable(gl.DITHER);
 for(const [unit,name,internal,fmt,bytes] of [[0,"albedo",gl.RGBA8,gl.RGBA,albedo],[1,"roughness",gl.R8,gl.RED,rough]]){
  const t=gl.createTexture();gl.activeTexture(gl.TEXTURE0+unit);gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,internal,408,204,0,fmt,gl.UNSIGNED_BYTE,bytes);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);gl.uniform1i(gl.getUniformLocation(prog,name),unit);
 }
 const loc=n=>gl.getUniformLocation(prog,n), sky=.55, light=.83, distance=12;
 gl.uniform1f(loc("sky"),sky);gl.uniform1f(loc("lightValue"),light);gl.uniform1f(loc("distValue"),distance);gl.uniform1i(loc("atlasRow"),meta.atlas.row);
 const dec=x=>x<=.04045?x/12.92:((x+.055)/1.055)**2.4;
 const enc=x=>x<=.0031308?12.92*x:1.055*x**(1/2.4)-.055;
 const fog=1-Math.exp(-distance*.012), results=[];
 for(let id=1;id<=6;id++)for(const [x,y] of [[0,0],[11,29],[31,47],[63,63]]){
  const index=(meta.atlas.row*68+2+y)*408+(id-1)*68+2+x;
  const expected=[0,1,2].map(c=>Math.round(Math.round(enc(dec(albedo[index*4+c]/255)*light*(1-.1*rough[index]/255)*(1-fog)+dec(sky)*fog)*31)/31*255));
  let seen=[];
  for(const [u,v] of [[(x+.5)/64,(y+.5)/64],[(x+.5)/64-17,(y+.5)/64+23]]){
   gl.uniform1i(loc("id"),id);gl.uniform2f(loc("point"),u,v);gl.drawArrays(gl.TRIANGLES,0,3);const raw=new Uint8Array(4);gl.readPixels(0,0,1,1,gl.RGBA,gl.UNSIGNED_BYTE,raw);seen.push(Array.from(raw));
  }
  if(seen[0].some((v,i)=>v!==seen[1][i])||expected.some((v,i)=>Math.abs(v-seen[0][i])>1))throw Error("actual shader transfer/UV periodic mismatch "+JSON.stringify({id,x,y,expected,seen}));
  results.push({id,x,y,expected,observed:seen[0],periodicObserved:seen[1]});
 }
 if(gl.getError()!==gl.NO_ERROR)throw Error("shader probe GL error");
 return {scope:"exact A02 GLSL fragment source and actual A06 atlas; software WebGL2; no hardware claim; 24 texel pairs",samples:results.length,results};
}
