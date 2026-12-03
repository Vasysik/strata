"""Compose only two frozen, independently browser/Windows-accepted packages. Offline, no publishing."""
import argparse,ast,hashlib,re,zipfile
from pathlib import Path,PurePosixPath
POND='7ff375c8ddee2c44b0e59ece9e526608bdb17b9473f03ed7a638f5cee3641478'
FINISH='2e50b52e8d241e273a0c6f916edafce6d8f0e09b5286f1b71199e876f96bdc5f'
sha=lambda b:hashlib.sha256(b).hexdigest()
def one(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
def read(z,prefix):
 d={}
 for i in z.infolist():
  if i.is_dir():continue
  name=i.filename.removeprefix(prefix)
  assert i.filename.startswith(prefix) and name and not PurePosixPath(name).is_absolute() and '..' not in PurePosixPath(name).parts and '\\' not in name and name not in d
  d[name]=z.read(i)
 return d
def compose(visual,pond,out):
 assert sha(visual.read_bytes())==FINISH and sha(pond.read_bytes())==POND
 with zipfile.ZipFile(visual) as z:base=read(z,'STRATA-AGW2-local-dev/')
 with zipfile.ZipFile(pond) as z:agp=read(z,'STRATA-AGP1-city-to-pond/')
 old=base.copy();p='unified/player/'
 for n in ('pond-handoffs.mjs','pond-bridge.mjs','west-pond-projection.mjs','successor-input/agp1.wasm','successor-input/west-pond.json','west-source-v2.mjs','successor-agc2-runtime.mjs'):
  base[p+n]=agp['player/'+n]
 # Keep the original AGW2/viz entry B at 08da (entry enum 3) in every packet.
 def edit(f,changes):
  s=base[p+f].decode()
  for a,b in changes:s=one(s,a,b)
  base[p+f]=s.encode()
 edit('pond-bridge.mjs',[('unifiedPacket(body,r,states,1)','unifiedPacket(body,r,states,3)'),('verifyWestActive(read,body.west,st,w,1)','verifyWestActive(read,body.west,st,w,3)'),('seven authentic records emit no water faces','an empty source batch adds no draw')])
 for f in ('s1-app.mjs','runtime.mjs','city-runtime.mjs'):edit(f,[('dev-city-successor-agw2','dev-city-successor-agp1-finish')])
 edit('west-runtime-v2.mjs',[
 ("import {candidate,inTransferRange} from './west-handoffs-v2.mjs';","import {candidate,inTransferRange,nearSeam,waitPair,atNewGate} from './pond-handoffs.mjs';\nimport {SHA,DATA,mixedSource,pondPacket,verifyActive} from './pond-bridge.mjs';"),
 ('dev-city-successor-agw2','dev-city-successor-agp1-finish'),('const [source,physics,engine,streets]','const [drySource,physics,engine,streets,pondRaw]'),
 ("'./successor-input/agw2.wasm',16*1024*1024,AGW2_WASM","'./successor-input/agp1.wasm',16*1024*1024,SHA"),
 ('westPaving(url,fetchAsset)]);',"westPaving(url,fetchAsset),fetchExact('./successor-input/west-pond.json',22128,DATA)]);\n const source=mixedSource(drySource,pondRaw);"),
 ("prefix:'a07_unified2_',startWest:-11","prefix:'a07_pond_handoff_',startWest:-11"),
 ('   candidate,inTransferRange,','   candidate,inTransferRange,nearSeam,waitPair,atNewGate,'),
 ('packet:unifiedPacket,assertActive:(r,b,s)=>verifyWestActive(r,b.west,s)','packet:pondPacket,assertActive:verifyActive'),
 ('frameEvidence:r=>({','frameEvidence:r=>({mixedRecords:r(26),standingFaces:r(27),')])
 edit('west-projection-v2.mjs',[(" return attach(heavyToken?await projectInterior(base,{token:heavyToken,west:input.west,generation}):base,finish);"," const finishedDry=attach(heavyToken?await projectInterior(base,{token:heavyToken,west:input.west,generation}):base,finish);\n if(!input.pond)return finishedDry;\n NEED(input.west===-10&&finishedDry.chunks.length===132,'AGP1 mixed extension requires exact finished dry C before mixed');\n const full=await (await import('./pond-bridge.mjs')).combinePond(w,finishedDry,input,project);\n NEED(full.chunks.length===148&&full.verts.byteLength<=8*1024*1024&&full.atlas.pages.length<=32,'Final bounded 132+16 view');return full;")])
 edit('render/renderer.js',[('c.kind===10||c.kind==="hillside-cut"','c.kind===10||c.kind==="hillside-cut"||c.kind==="pond-natural"||c.kind==="pond-water"')])
 # Surface the already-existing loading HUD instead of a silent pause on a cold signed seam.
 edit('successor-agc2-runtime.mjs',[('if(wanted!==null&&profile.atNewGate(active.west,x,sample.x,z,fn.read(23),fn.read(3),sample.z))return read();','if(wanted!==null&&profile.atNewGate(active.west,x,sample.x,z,fn.read(23),fn.read(3),sample.z))return null;')])
 f='unified/START_UNIFIED.py';s=base[f].decode();match=re.search(r'^PINS=(.*)$',s,flags=re.M);pins=ast.literal_eval(match[1])
 for k,data in base.items():
  if k.startswith(p):pins[k.removeprefix('unified/')]=sha(data)
 base[f]=(s[:match.start()]+'PINS='+repr(dict(sorted(pins.items())))+s[match.end():]).encode()
 base['ПРОЧТИ.txt']=('STRATA · отдельная локальная сборка: западный район и пруд\n\nРаспакуйте ZIP полностью. В Windows в этой папке: py -3 START.py\nВ macOS/Linux: python3 START.py\nОткройте первую ссылку «Единый западный район» из терминала. Это обычный\nвход у исторического подъезда 08da, не отдельный старт на берегу. Нужны\nPython 3.10+ и браузер с WebGL2; установка пакетов и сеть не нужны.\nЧетыре прежних отдельных старта оставлены без изменений.\n\nWASD — ходьба, мышь — обзор, E — доступная дверь. Город и сухой\nберег пруда доступны одному персонажу. Пруд не река, плавания нет.\nКарта, визуальные указатели к пруду и полный мир пока не готовы.\nВыход: Ctrl+C в терминале.\n').encode()
 assert base['START.py']==old['START.py'] and all(base[k]==b for k,b in old.items() if k.startswith('STRATA-HEN3-local-dev/'))
 if out.exists():raise ValueError('fresh output required')
 out.mkdir(parents=True)
 for name,b in base.items():
  t=out/name;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(b)
def pack(root,dest):
 with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for path in sorted(root.rglob('*')):
   if not path.is_file():continue
   name=path.relative_to(root).as_posix()
   assert '__pycache__' not in name and name.endswith(('.mjs','.json','.js','.bin','.wasm','.txt','.tsv','.zip','.py','.html','.md','.toml','.css','.sh','.glsl','.vert','.frag')),name
   i=zipfile.ZipInfo('STRATA-West-and-Pond-local-dev/'+name,(2026,12,3,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,path.read_bytes())
 print(sha(dest.read_bytes()),dest.stat().st_size)
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('visual',type=Path);p.add_argument('pond',type=Path);p.add_argument('out',type=Path);p.add_argument('--pack',type=Path);a=p.parse_args();compose(a.visual,a.pond,a.out)
 if a.pack:pack(a.out,a.pack)
