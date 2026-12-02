"""Use the exact ordinary S1 app/gpu path to stage a distinct local, fixed East test."""
from pathlib import Path,PurePosixPath
from zipfile import ZipFile
import argparse,base64,hashlib,json,shutil
def digest(b):return hashlib.sha256(b).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
p=argparse.ArgumentParser(description=__doc__)
for n in ('app_zip','terrain','reserve','wide','wasm','out'):p.add_argument(n,type=Path)
a=p.parse_args()
assert digest(a.app_zip.read_bytes())=='2f6b00670b0fac77146004cccf41b9965cb890e7184b3d57c990930af311c61f'
a.out.mkdir()
prefix='STRATA-AGW1-local-dev/unified/player/'
with ZipFile(a.app_zip) as z:
 for entry in z.infolist():
  if not entry.filename.startswith(prefix) or entry.is_dir():continue
  name=entry.filename.removeprefix(prefix);path=PurePosixPath(name)
  assert not path.is_absolute() and '..' not in path.parts
  if name.startswith('successor-input/'):continue
  dest=a.out/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(entry))
sub=a.out/'successor-input';sub.mkdir()
c=json.loads(a.terrain.read_text(encoding='utf-8'))
b={
 'east-manifest.bin':(base64.b64decode(c['manifest_b64'],validate=True),'f026669b1dc69ca7508b66bad4386914f3fdf8edcbe5045f5ba5af9ae42b76f1'),
 'east-5-3.bin':(base64.b64decode(next(x for x in c['chunks'] if x['chunk']==[5,3])['record_b64'],validate=True),'1c03da2486e25d12a3b7733ab18381f4d932e18cf5affbf59c960de6ee76c717'),
 'east-reserve.json':(a.reserve.read_bytes(),'d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83'),
 'east-wide.json':(a.wide.read_bytes().removesuffix(b'\n'),'2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a'),
 'east-live.wasm':(a.wasm.read_bytes(),'11c863dd9f4f667cf57e8a5e3cef748fe8bd2f5dd576308269e66c6ab00c4af4'),
}
for n,(data,sha) in b.items():
 assert digest(data)==sha,(n,digest(data))
 (sub/n).write_bytes(data)
for n in ('east-large-runtime.mjs','east-large-source.mjs','east-large-projection.mjs'):
 shutil.copyfile(Path(__file__).with_name(n),a.out/n)
def edit(n,fn):
 p=a.out/n;p.write_text(fn(p.read_text(encoding='utf-8')),encoding='utf-8')
edit('successor-entry.mjs',lambda s:once(s,"const {makeWestUnifiedEntry}=await import('./west-unified-runtime.mjs');\n  return makeWestUnifiedEntry({pageURL,fetchAsset});","const {makeEastEntry}=await import('./east-large-runtime.mjs');\n  return makeEastEntry({pageURL,fetchAsset});"))
edit('render/records.mjs',lambda s:once(s,'export async function projectScene(w, spec) {','''export async function projectScene(w, spec) {
    if(spec?.eastLarge){
        const {projectEast}=await import("../east-large-projection.mjs");
        return projectEast(w,spec.eastLarge,projectScene);
    }'''))
for n in ('s1-app.mjs','city-runtime.mjs','runtime.mjs'):
 edit(n,lambda s:once(s,'dev-city-successor-agw1','dev-city-successor-east-elv2'))
edit('s1-app.mjs',lambda s:s.replace('Единый западный район','Два подъезда · восточный участок'))
edit('index.html',lambda s:s.replace('0.1.0-preview.4','Восточный участок · 2 подъезда'))
