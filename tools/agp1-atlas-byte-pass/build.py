from pathlib import Path
import tempfile,hashlib,zipfile,sys
def sha(data): return hashlib.sha256(data).hexdigest()
SOURCE='bc4aab31fd714f9af0225d53588f226b53bef5b19a050d2cf696b8e91d68ac3a'
R='4a929e166aa9624d93d172426c639e14defac00763f22eb6d96ef4a9d81df016'
L='caed877b13aa1950540d0f64bd79c81af31954b6f27c76ff3edd2117d6a76ec9'
def sub(old,new):
 global js
 assert js.count(old)==1,old
 js=js.replace(old,new)
source,target=map(Path,sys.argv[1:]);assert sha(source.read_bytes())==SOURCE
with zipfile.ZipFile(source) as src:
 names=src.namelist();prefix=next(x for x in names if x.endswith('/unified/player/render/renderer.js')).removesuffix('player/render/renderer.js')
 jname=prefix+'player/render/renderer.js';pname=prefix+'START_UNIFIED.py'
 js=src.read(jname);py=src.read(pname)
 assert sha(js)==R and sha(py)==L
 js=js.decode()
 sub(' function equalPage(a,b){return !!a&&!!b&&a.row===b.row&&a.albedo.every((v,i)=>v===b.albedo[i])&&a.roughness.every((v,i)=>v===b.roughness[i]);}', ''' // Live mutable arrays are always compared by content, never by a stored declaration.
 function sameAtlasBytes(a,b){
  if(!(a instanceof Uint8Array)||!(b instanceof Uint8Array)||a.byteLength!==b.byteLength)return false;
  const n=a.byteLength;
  if((a.byteOffset|b.byteOffset|n)%4===0){
   const aa=new Uint32Array(a.buffer,a.byteOffset,n/4),bb=new Uint32Array(b.buffer,b.byteOffset,n/4);
   for(let i=0;i<aa.length;i++)if(aa[i]!==bb[i])return false;
  }else for(let i=0;i<n;i++)if(a[i]!==b[i])return false;
  return true;
 }
 function equalPage(a,b){return !!a&&!!b&&a.row===b.row&&sameAtlasBytes(a.albedo,b.albedo)&&sameAtlasBytes(a.roughness,b.roughness);}''')
 sub('  const raw=[];\n  try{\n   gl.bindFramebuffer', '  const raw=[],roughRgba=new Uint8Array(408*204*4);\n  try{\n   gl.bindFramebuffer')
 sub('    const rgba=new Uint8Array(408*204*4);\n    gl.readPixels(0,0,408,204,gl.RGBA,gl.UNSIGNED_BYTE,rgba);\n    raw.push(i===0?rgba:rgba.filter((_,k)=>k%4===0));','''    const rgba=i===0?new Uint8Array(408*204*4):roughRgba;
    gl.readPixels(0,0,408,204,gl.RGBA,gl.UNSIGNED_BYTE,rgba);
    if(i===0)raw.push(rgba);else {
     const rough=new Uint8Array(408*204);
     for(let q=0;q<rough.length;q++)rough[q]=rgba[q*4];
     raw.push(rough);
    }''')
 js=js.encode();assert py.count(R.encode())==1;py=py.replace(R.encode(),sha(js).encode())
 with zipfile.ZipFile(target,'w') as dst:
  for inf in src.infolist():dst.writestr(inf,js if inf.filename==jname else py if inf.filename==pname else src.read(inf.filename))
print('renderer',sha(js),'launcher',sha(py),'zip',sha(target.read_bytes()),"B",target.stat().st_size)
