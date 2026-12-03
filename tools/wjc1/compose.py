"""Reproducible opt-in WJC1 integration above the already validated 8bac12e6 candidate."""
import argparse,ast,hashlib,io,json,re,zipfile
from pathlib import Path,PurePosixPath
HERE=Path(__file__).parent
CITY='bc4aab31fd714f9af0225d53588f226b53bef5b19a050d2cf696b8e91d68ac3a'
A03='80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5'
def sha(b):return hashlib.sha256(b).hexdigest()
def one(s,p,r):
 assert s.count(p)==1,(p,s.count(p));return s.replace(p,r)
def build(base,ground,physics,output,expected):
 assert sha(base.read_bytes())==CITY
 with zipfile.ZipFile(base) as z:
  prefix='STRATA-West-and-Pond-local-dev/'
  files={t.filename.removeprefix(prefix):z.read(t) for t in z.infolist() if not t.is_dir() and t.filename.startswith(prefix)}
 assert len(files)==475 and len(z.infolist())==len(files)
 og=files.copy();p='unified/player/'
 content=physics.read_bytes();assert sha(content)==expected and len(content)>80000 and expected!='e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b'
 def edit(f,changes):
  s=files[p+f].decode()
  for a,b in changes:s=one(s,a,b)
  files[p+f]=s.encode()
 for f in ('nature.wasm','nature-regions.mjs','region-ground.mjs'):
  files[p+'frontier/'+f]=(ground/f).read_bytes()
 assert sha(files[p+'frontier/nature.wasm'])==A03
 for f in ('frontier-page-worker.mjs','frontier-bridge.mjs','frontier-projection.mjs'):files[p+'frontier/'+f]=(HERE/f).read_bytes()
 files[p+'successor-input/wtc1.wasm']=content
 edit('west-runtime-v2.mjs',[
 ("import {candidate,inTransferRange,nearSeam,waitPair,atNewGate} from './pond-handoffs.mjs';","import {candidate,inTransferRange,nearSeam,waitPair,atNewGate,frontierSource,packet,assertActive} from './frontier/frontier-bridge.mjs';"),
 ("'./successor-input/agp1.wasm',16*1024*1024,SHA","'./successor-input/wtc1.wasm',16*1024*1024,'"+expected+"'"),
 ('const source=mixedSource(drySource,pondRaw)','const source=frontierSource(mixedSource(drySource,pondRaw))'),
 ('packet:pondPacket,assertActive:verifyActive','packet,assertActive'), ('frameEvidence:r=>({','frameEvidence:r=>({exteriorSourceCells:r(28),exteriorSourceTriangles:r(29),')])
 edit('west-projection-v2.mjs',[(' if(!input.pond)return finishedDry;',""" if(input.regional){
  NEED(!input.pond&&input.west===-12&&finishedDry.chunks.length===55,'Only complete original far-west city closure');
  return (await import('./frontier/frontier-projection.mjs')).combineFrontier(finishedDry,input);
 }
 if(!input.pond)return finishedDry;""")])
 edit('render/renderer.js',[('c.kind==="pond-natural"','c.kind==="frontier-natural"||c.kind==="pond-natural"')])
 for f in ('s1-app.mjs','runtime.mjs','city-runtime.mjs','west-runtime-v2.mjs'):edit(f,[('dev-city-successor-agp1-finish','dev-city-successor-wjc1')])
 name='unified/START_UNIFIED.py';s=files[name].decode();match=re.search(r'^PINS=(.*)$',s,flags=re.M);pins=ast.literal_eval(match[1]);
 for k,b in files.items():
  if k.startswith(p):pins[k.removeprefix('unified/')]=sha(b)
 files[name]=(s[:match.start()]+'PINS='+repr(dict(sorted(pins.items())))+s[match.end():]).encode()
 files['ПРОЧТИ.txt']=files['ПРОЧТИ.txt']+('\nДополнительно: от исторического подъезда и двух пятиэтажек по западной улице можно выйти за прежний край города. На подходе STRATA вычисляет исходный рельеф, без перехода на другую карту. В этой версии доступна первая полоса примерно 300 × 200 м, а не неограниченный город.\n').encode()
 assert files['START.py']==og['START.py'] and all(og[k]==b for k,b in files.items() if k.startswith('STRATA-HEN3-local-dev/'))
 output.mkdir(parents=True,exist_ok=True)
 for k,b in files.items():
  path=PurePosixPath(k);assert not path.is_absolute() and '..' not in path.parts and '\\' not in k
  dest=output/k;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
 with zipfile.ZipFile(output.parent/'STRATA-west-frontier.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for k,b in sorted(files.items()):
   info=zipfile.ZipInfo('STRATA-west-frontier/'+k,(2026,12,3,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;z.writestr(info,b)
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for k in ('city','region','physics','out'):p.add_argument(k,type=Path)
 p.add_argument('wasm_pin');args=p.parse_args();build(args.city,args.region,args.physics,args.out,args.wasm_pin)
