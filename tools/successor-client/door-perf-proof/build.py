"""Generate isolated reproducible renderer diff; never patch a shipment in place."""
from pathlib import Path
import hashlib,sys
source,dest=map(Path,sys.argv[1:]);s=source.read_text()
assert hashlib.sha256(source.read_bytes()).hexdigest()=='58b30d3dd86f4c80d8427d9a522a02fa6696195bd2582b109021e5a0098f0e9d'
def rep(a,b):
 global s
 assert s.count(a)==1,a;s=s.replace(a,b)
rep(' function upload(data){',''' // A provisional vertex buffer is separate even when only one leaf changed.
 function upload(data,leaf=null){''')
rep('  gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);','''  if(leaf){
   const prevR=gl.getParameter(gl.COPY_READ_BUFFER_BINDING),prevW=gl.getParameter(gl.COPY_WRITE_BUFFER_BINDING);
   gl.bufferData(gl.ARRAY_BUFFER,data.byteLength,gl.STATIC_DRAW);
   try{
    gl.bindBuffer(gl.COPY_READ_BUFFER,batch.buf);gl.bindBuffer(gl.COPY_WRITE_BUFFER,buf);
    gl.copyBufferSubData(gl.COPY_READ_BUFFER,gl.COPY_WRITE_BUFFER,0,0,data.byteLength);
    gl.bufferSubData(gl.ARRAY_BUFFER,leaf.first*28,data.subarray(leaf.first*7,(leaf.first+leaf.count)*7));
   }finally{gl.bindBuffer(gl.COPY_READ_BUFFER,prevR);gl.bindBuffer(gl.COPY_WRITE_BUFFER,prevW);}
  }else gl.bufferData(gl.ARRAY_BUFFER,data,gl.STATIC_DRAW);''')
rep(' function prepare(data,nextChunks,nextAtlas){\n  const next=upload(data), pages=[];',''' function prepare(data,nextChunks,nextAtlas,leaf=null){
  const next=upload(data,leaf), pages=[];''')
rep('function equalPage(a,b){return !!a&&!!b&&a.row===b.row&&a.albedo.every((v,i)=>v===b.albedo[i])&&a.roughness.every((v,i)=>v===b.roughness[i]);}', '''function equalBytes(a,b){
  if(!a||!b||a.byteLength!==b.byteLength)return false;
  if(a===b)return true;
  for(let i=0;i<a.length;i++)if(a[i]!==b[i])return false;
  return true;
 }
 function equalPage(a,b){return !!a&&!!b&&a.row===b.row&&equalBytes(a.albedo,b.albedo)&&equalBytes(a.roughness,b.roughness);}''')
rep(' return {name:"WebGL2",draw,replace,prepare,commit,retain,restore,releaseRetained:release,abort:release,readback,uploadVisual,', ''' // Each slice restores every touched binding before yielding; the old world can keep drawing.
 // No cached CPU hashes: fresh GPU data for every byte of every atlas and the entire new VBO.
 async function readbackDoor(stage,guard){
  const {data}=readback(stage,true),raw=[];
  for(let index=0;index<stage.pages.length;index++){
   guard();if(gl.isContextLost())throw Error("Door GPU audit context lost");
   const previous=gl.getParameter(gl.FRAMEBUFFER_BINDING),fbo=gl.createFramebuffer();
   try{
    gl.bindFramebuffer(gl.FRAMEBUFFER,fbo);
    for(let i=0;i<2;i++){
     gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,stage.pages[index][i],0);
     if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw Error("Door atlas readback framebuffer incomplete");
     const rgba=new Uint8Array(408*204*4);
     gl.readPixels(0,0,408,204,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
     if(!i){raw.push(rgba);continue;}
     const red=new Uint8Array(408*204);for(let n=0;n<red.length;n++)red[n]=rgba[4*n];
     raw.push(red);
    }
    if(gl.getError()!==gl.NO_ERROR)throw Error("Door GPU readback failed");
   }finally{gl.bindFramebuffer(gl.FRAMEBUFFER,previous);gl.deleteFramebuffer(fbo);}
   if(index%3===2&&index+1<stage.pages.length)await new Promise(r=>setTimeout(r,0));
  }
  guard();return {data,albedo:raw[0],roughness:raw[1],pages:stage.pages.slice(1).map((_,i)=>({albedo:raw[2+i*2],roughness:raw[3+i*2]}))};
 }
 return {name:"WebGL2",draw,replace,prepare,commit,retain,restore,releaseRetained:release,abort:release,readback,readbackDoor,uploadVisual,''')
rep('const currentProjection=()=>({manifest,verts,chunks,atlas});','''// This optimization admits only a source-backed, existing door slot with an unchanged packed layout.
function changedLeaf(next){
 if(!next.manifest.domain||next.manifest.contextId!==manifest.contextId||next.verts.byteLength!==verts.byteLength||next.chunks.length!==chunks.length)return null;
 let leaf=null;
 for(let i=0;i<chunks.length;i++){
  const a=chunks[i],b=next.chunks[i];
  if(a.kind!==b.kind||a.first!==b.first||a.count!==b.count||a.doorId!==b.doorId||
     a.sourceOverlaySha256!==b.sourceOverlaySha256||a.materialPage!==b.materialPage||
     a.origin?.some((v,j)=>v!==b.origin?.[j]))return null;
  if(a.sourceHash===b.sourceHash&&a.doorState===b.doorState)continue;
  if(leaf||b.kind!=="successor-interior-leaf"||!b.doorId||!b.sourceOverlaySha256||
     !["open","closed"].includes(b.doorState)||a.doorState===b.doorState||a.sourceHash===b.sourceHash)return null;
  leaf=b;
 }
 return leaf;
}
const currentProjection=()=>({manifest,verts,chunks,atlas});''')
rep('guard();gpu=target.prepare(next.verts,next.chunks,next.atlas);\n   const audit=await describeGpu(target.readback(gpu),next,revision,target.name);','''guard();const leaf=spec.westUnified&&target.readbackDoor?changedLeaf(next):null;
   gpu=target.prepare(next.verts,next.chunks,next.atlas,leaf);
   const audit=await describeGpu(leaf?await target.readbackDoor(gpu,guard):target.readback(gpu),next,revision,target.name);''')
dest.write_text(s)
