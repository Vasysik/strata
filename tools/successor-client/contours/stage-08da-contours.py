"""Render-only opaque comparison in exact prior Windows archive HEN3 standalone."""
import argparse,ast,hashlib,shutil
from pathlib import Path
from zipfile import ZipFile
def sha(b):return hashlib.sha256(b).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b,1)
p=argparse.ArgumentParser(description=__doc__)
for a in ('zip','raw','out'):p.add_argument(a,type=Path)
a=p.parse_args()
assert sha(a.zip.read_bytes())=='673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984'
b=a.raw.read_bytes();assert sha(b)=='48c3df1672971ab26e6b450452985ed78a689c4782f3a793e38f5af3b2fdd906'
base='STRATA-AGW1-local-dev/STRATA-HEN3-local-dev/historic-front/'
a.out.mkdir()
with ZipFile(a.zip) as z:
 for row in z.infolist():
  if row.is_dir() or not row.filename.startswith(base):continue
  n=Path(row.filename.removeprefix(base));assert not n.is_absolute() and '..' not in n.parts
  q=a.out/n;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.read(row))
player=a.out/'player'
shutil.copyfile(Path(__file__).with_name('contour-layer.mjs'),player/'contour-layer.mjs')
(player/'successor-input/08da-interior-contour.json').write_bytes(b)
def patch(name,fun):
 f=player/name;f.write_text(fun(f.read_text(encoding='utf-8')),encoding='utf-8')
def runtime(s):
 s="import {openContour} from './contour-layer.mjs';\n"+s
 s=once(s,' const url=new URL(pageURL),variant=2;',' const url=new URL(pageURL),variant=2,contour=await openContour(url,fetchAsset);')
 return once(s,'input:{...p,variant},generation:revision}','input:{...p,variant},generation:revision,contour}')
def projection(s):
 s="import {appendContour} from './contour-layer.mjs';\n"+s
 s=once(s,'{input,generation},project','{input,generation,contour},project')
 s=once(s,'return {verts,chunks,atlas:{...ground.atlas,pages}','return appendContour({verts,chunks,atlas:{...ground.atlas,pages}')
 return once(s,'sourceHashes:chunks.map(x=>x.sourceHash)};','sourceHashes:chunks.map(x=>x.sourceHash)},contour);')
def renderer(s):
 s=once(s,'function drawList(m){','const contourLocation=new URLSearchParams(location.search); const contourProof=!fixture&&contourLocation.get("qa")==="1"&&contourLocation.get("contourProof")==="1";\\nfunction drawList(m){')
 s=once(s,'c.kind==="successor-interior-leaf")?2','c.kind==="successor-interior-leaf"||c.kind==="08da-interior-contour")?2')
 a=' for(const c of chunks){\n  const matrix=chunkMatrix(m,c);'
 return once(s,a,' for(const c of chunks){\n  if(c.kind==="08da-interior-contour"&&contourProof&&globalThis.__STRATA_CONTOUR_HIDE__===true)continue;\n  const matrix=chunkMatrix(m,c);')
patch('historic-entry-runtime.mjs',runtime)
patch('historic-entry-projection.mjs',projection)
patch('render/renderer.js',renderer)
# The existing local HEN Python actor validates all exact files and regenerates old historic records.
f=a.out/'START_HISTORIC.py';src=f.read_text(encoding='utf-8');tree=ast.parse(src)
n=next(x for x in tree.body if isinstance(x,ast.Assign) and any(getattr(t,'id',None)=='PINS' for t in x.targets))
prev=ast.literal_eval(n.value)
pins={q.relative_to(a.out).as_posix():sha(q.read_bytes()) for q in sorted(a.out.glob('**/*')) if q.is_file() and q!=f}
assert all(pins.get(k)==v for k,v in prev.items() if k.startswith('source/'))
lines=src.splitlines(keepends=True);src=''.join(lines[:n.lineno-1])+('PINS='+repr(pins)+'\n')+''.join(lines[n.end_lineno:])
# Explicit query may only be requested on this isolated QA server.
target="'world=dev-successor&qa=1'"
assert src.count(target)==1
src=src.replace(target,target+",'world=dev-successor&qa=1&contourProof=1'",1)
ast.parse(src);f.write_text(src,encoding='utf-8')
