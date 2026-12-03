"""Isolated A10 browser candidate off exact delivered archive. No edits to AGW2."""
import argparse,hashlib,zipfile,shutil,re,ast
from pathlib import Path
p=argparse.ArgumentParser()
for n in ('agw2','pond_shader','pond_raw','physics','out'):p.add_argument(n,type=Path)
a=p.parse_args()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
root=a.out;here=Path(__file__).parent
assert sha(a.agw2)=='8779d1a9e773b36f7a93a3f7e79fa8562170ed4c28f739ebbcbe4370c260e161'
assert sha(a.pond_raw)=='e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03'
assert sha(a.physics)=='e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b'
assert sha(a.pond_shader)=='a6c9dbffc42033daada095194759a59131d1bcadb455398b3466ac0cf9673d8d'
with zipfile.ZipFile(a.agw2) as z:
 for k in z.namelist():
  if not k.startswith('STRATA-AGW2-local-dev/unified/') or k.endswith('/'):continue
  t=root/k.removeprefix('STRATA-AGW2-local-dev/unified/');t.parent.mkdir(parents=True,exist_ok=True); t.write_bytes(z.read(k))
pp=root/'player'
def alter(file,a,b,expected=1):
 t=pp/file;s=t.read_text();assert s.count(a)==expected,(file,a,s.count(a));t.write_text(s.replace(a,b))
for f in ['pond-handoffs.mjs','pond-bridge.mjs']:shutil.copyfile(here/f,pp/f)
shutil.copyfile(a.pond_raw,pp/'successor-input/west-pond.json')
shutil.copyfile(a.physics,pp/'successor-input/agp1.wasm')
shutil.copyfile(a.pond_shader,pp/'west-pond-projection.mjs')
alter('west-pond-projection.mjs',"import {POND_WORLD,POND_CONTEXT} from './west-pond-source.mjs';","import {PILOT_WORLD as POND_WORLD,PILOT_CONTEXT as POND_CONTEXT} from './render/successor-prism-render.mjs';")
F='west-runtime-v2.mjs'
alter(F,"import {candidate,inTransferRange} from './west-handoffs-v2.mjs';","import {candidate,inTransferRange,nearSeam,waitPair,atNewGate} from './pond-handoffs.mjs';\nimport {SHA,DATA,mixedSource,pondPacket,verifyActive} from './pond-bridge.mjs';")
alter(F,'dev-city-successor-agw2','dev-city-successor-agp1')
alter(F,'const [source,physics,engine,streets]','const [drySource,physics,engine,streets,pondRaw]')
alter(F,"'./successor-input/agw2.wasm',16*1024*1024,AGW2_WASM","'./successor-input/agp1.wasm',16*1024*1024,SHA")
alter(F,'westPaving(url,fetchAsset)]);','westPaving(url,fetchAsset),fetchExact(\'./successor-input/west-pond.json\',22128,DATA)]);\n const source=mixedSource(drySource,pondRaw);')
alter(F,'firstWindowParcels:13','firstWindowParcels:15')
alter(F,"prefix:'a07_unified2_',startWest:-11,spawnCm:[-100000,76805,51249]", "prefix:'a07_pond_handoff_',startWest:-10,spawnCm:[-96250,76534,45340]")
alter(F,"   candidate,inTransferRange,","   candidate,inTransferRange,nearSeam,waitPair,atNewGate,")
alter(F,"packet:unifiedPacket,assertActive:(r,b,s)=>verifyWestActive(r,b.west,s)", "packet:pondPacket,assertActive:verifyActive")
alter(F,'frameEvidence:r=>({','frameEvidence:r=>({mixedRecords:r(26),standingFaces:r(27),')
for f in ('s1-app.mjs','runtime.mjs','city-runtime.mjs'):alter(f,'dev-city-successor-agw2','dev-city-successor-agp1')
alter('west-source-v2.mjs','verifyWestActive(read,w,states,entry=3)','verifyWestActive(read,w,states,physicalWest=w,entry=3)')
alter('west-source-v2.mjs','[9,w],[10,c.near],[11,entry]','[9,physicalWest],[10,c.near],[11,entry]')
f='west-projection-v2.mjs'
alter(f,' return heavyToken?projectInterior(base,{token:heavyToken,west:input.west,generation}):base;',' const full=heavyToken?await projectInterior(base,{token:heavyToken,west:input.west,generation}):base;\n return input.pond?(await import(\'./pond-bridge.mjs\')).combinePond(w,full,input,project):full;')
alter('render/renderer.js','c.kind===10||c.kind==="hillside-cut"','c.kind===10||c.kind==="hillside-cut"||c.kind==="pond-natural"||c.kind==="pond-water"')
f='successor-agc2-runtime.mjs'
alter(f,'''    const status=fn.advance(BigInt(sample.ns),sample.x,sample.z,flags);
    need(status===0||(status===1&&fn.read(7)===1),'AGC2 rejected input without edge proof');
    tryTransfer(feet()[0],sample.x,sample.z);return read();''','''    let rem=sample.ns,first=true;
    do{
     const x=fn.read(0),z=fn.read(2);
     if(profile?.atNewGate?.(active.west,x,sample.x,z,fn.read(23),fn.read(3),sample.z)){
      tryTransfer(x,sample.x,sample.z);
      const wanted=candidateFor(x,sample.x,sample.z);
      // Do not advance past the certified seam while the sole GPU neighbor
      // is pending. No body edits: gravity, input and ticks resume after seal.
      if(wanted!==null&&profile.atNewGate(active.west,x,sample.x,z,fn.read(23),fn.read(3),sample.z))return read();
     }
     const slice=profile?.nearSeam?.(active.west,x,z,sample.x,sample.z)?Math.min(rem,8333333):rem;
     const status=fn.advance(BigInt(slice),sample.x,sample.z,first?flags:flags&~4);
     need(status===0||(status===1&&fn.read(7)===1),'AGC2 rejected input without edge proof');
     tryTransfer(fn.read(0),sample.x,sample.z);first=false;rem-=slice;
    }while(rem>0);return read();''')
launch=root/'START_UNIFIED.py';s=launch.read_text();mat=re.search(r'^PINS=(.*)$',s,flags=re.M);pins=ast.literal_eval(mat[1])
for k in sorted(pp.rglob('*')):
 if k.is_file(): pins[k.relative_to(root).as_posix()]=sha(k)
s=s[:mat.start()]+'PINS='+repr(dict(sorted(pins.items())))+s[mat.end():];launch.write_text(s)
