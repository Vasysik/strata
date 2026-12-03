"""Stage a separate successor from the exact accepted AGW2 ZIP. No physics/legacy-start modifications."""
import argparse,ast,hashlib,json,math,shutil,zipfile
from pathlib import Path
from fractions import Fraction
BASE='8779d1a9e773b36f7a93a3f7e79fa8562170ed4c28f739ebbcbe4370c260e161'
BUNDLES={'08da':'a94e9689f2d3e88abee85416a3bf7681d236beae24aa59d8ad5e1c25ead8747a','b481':'36ebf3368c9ad07498e22f311b56de9bb6fc52555d9712e32b0cd67f7b5f1c96','736c':'77d8dd29e31b309cf951ebbe57e71a95d65d12c8ffde641237dd120620702535'}
def sha(b):return hashlib.sha256(b).hexdigest()
def patch(p,pairs):
 s=p.read_text(encoding='utf-8')
 for a,b in pairs:
  assert s.count(a)==1,a;s=s.replace(a,b)
 p.write_text(s,encoding='utf-8',newline='\n')
def stage(a):
 assert sha(a.archive.read_bytes())==BASE
 a.out.mkdir(parents=True,exist_ok=False)
 with zipfile.ZipFile(a.archive) as z:
  for i in z.infolist():
   if i.is_dir():continue
   n=Path(i.filename);assert n.parts[0]=='STRATA-AGW2-local-dev' and '..' not in n.parts
   p=a.out/Path(*n.parts[1:]);p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(i))
 u=a.out/'unified';source=u/'source/historic';player=u/'player';runner=u/'START_UNIFIED.py'
 here=Path(__file__).parent
 for n in ('export_dev_facade_relief.py','export_dev_west_block_coverage.py','export_dev_08da_interior_contours.py','export_dev_west_interior_contours.py','finish_bundle.py','emit_08da.py','emit_b481.py','emit_736c.py'):
  shutil.copyfile(here/n, source/n)
 import importlib.util
 spec=importlib.util.spec_from_file_location('offline',runner);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 pins={};args=['source/source47.zip','source/assignments.tsv','source/historic/agc2-cluster-index.json']
 receipts=[]
 for k,h in BUNDLES.items():
  role='agw2-finish-'+k+'.json'
  m.ROLES[role]=['historic/emit_'+k+'.py',h,args,None]
  b=m.generated_assets()(role)
  from no_overlap import run as disjoint
  receipts.append(disjoint(b));o=json.loads(b);i=o['interior'];f=o['facade'];assert sha(b)==h
  pts=[(x/1e6,y,z/1e6) for x,z,y in i['opaque']['vertices_xzy_mixed_cm']]+[tuple(float(Fraction(n)) for n in q) for q in f['positions_xyz_rational_cm']]
  lo,hi=[math.floor(min(p[j] for p in pts)) for j in range(3)],[math.ceil(max(p[j] for p in pts)) for j in range(3)]
  pins[k]=dict(n=len(b),bundle=h,inside=o['interior_raw_sha256'],outside=o['facade_raw_sha256'],base=i['base_raw_sha256'],house=i['house_raw_sha256'],parcel=i['parcel'],floor=i['verified_ground_top_plane_cm'],roof=i['roof_soffit_world_y_cm'],windows=len(i['measured_window_spans']),bounds=lo+hi,origin=[lo[0]//10000*10000,0,lo[2]//10000*10000],faces=[sum(len(x['triangles_with_material']) for x in [i['opaque'],i.get('service_door_reveals',{'triangles_with_material':[]})]),len(f['triangles_with_material'])])
  assert i['raw_development_collision_solids']==[] and all(x['outer_frame_overlap'] is False for x in i['measured_window_spans'])
 (player/'agw2-finish-pins.mjs').write_text('export const PINS='+json.dumps(pins,sort_keys=True,separators=(',',':'))+';\n',encoding='utf-8')
 shutil.copyfile(here/'agw2-finish.mjs',player/'agw2-finish.mjs')
 patch(player/'west-runtime-v2.mjs',[("import {candidate,","import {loader} from './agw2-finish.mjs';\nimport {candidate,"),(' const url=new URL(pageURL);',' const url=new URL(pageURL),loadFinish=loader(url,fetchAsset);'),('generation:revision,heavyToken,streets','generation:revision,heavyToken,streets,finish:await loadFinish(input)')])
 patch(player/'west-projection-v2.mjs',[("import {projectFixedHouse,","import {attach,verifyFinishGPU} from './agw2-finish.mjs';\nimport {projectFixedHouse,"),('generation,heavyToken,streets},project','generation,heavyToken,streets,finish},project'),('return heavyToken?projectInterior(base,{token:heavyToken,west:input.west,generation}):base;','return attach(heavyToken?await projectInterior(base,{token:heavyToken,west:input.west,generation}):base,finish);'),('verifyFixedGPU(a);','verifyFixedGPU(a);verifyFinishGPU(a);')])
 patch(player/'render/renderer.js',[('c.kind==="successor-interior-leaf")?2','c.kind==="successor-interior-leaf"||c.kind==="agw2-exterior-finish"||c.kind==="agw2-interior-finish")?2'),('function drawList(m){','const finishComparison=new URLSearchParams(location.search).get("qa")==="1";\nfunction drawList(m){'),(' for(const c of chunks){\n  const matrix=chunkMatrix(m,c);',' for(const c of chunks){\n  if(finishComparison&&globalThis.__STRATA_HIDE_FINISH__===true&&(c.kind==="agw2-exterior-finish"||c.kind==="agw2-interior-finish"))continue;\n  const matrix=chunkMatrix(m,c);')])
 patch(player/'render/renderer.js',[('  cachedDraws=drawList(matrix);\n  backend.draw(matrix);', '  // QA-only, read both color buffers from one camera matrix and one frame; never step or move A07.\n  let pair=null;\n  if(finishComparison&&globalThis.__STRATA_COMPARE_FRAME__===true&&backend.name==="WebGL2"){\n   globalThis.__STRATA_COMPARE_FRAME__=false;\n   globalThis.__STRATA_HIDE_FINISH__=true;\n   try{cachedDraws=drawList(matrix);backend.draw(matrix);\n    pair={before:canvas.toDataURL("image/png"),matrix:[...matrix],eyeCm:externalCamera.eyeCm.map(String),yawCd:externalCamera.yawCd,pitchCd:externalCamera.pitchCd,\n     revision:state.sceneRevision??0,beforeRanges:cachedDraws.length};}\n   finally{globalThis.__STRATA_HIDE_FINISH__=false;}\n  }\n  cachedDraws=drawList(matrix);\n  backend.draw(matrix);\n  if(pair){pair.after=canvas.toDataURL("image/png");pair.afterRanges=cachedDraws.length;globalThis.__STRATA_FINISH_PAIR__=pair;}')])
 patch(runner,[('def generated_assets():\n cache={}\n', "def generated_assets(*,prewarm_finishes=False):\n cache={}\n if prewarm_finishes:\n  # Source-only. Reconstruct the six exact records once, off the live movement path.\n  # The player still admits only the current lot after checking its own hash and source closure.\n  args=[SOURCE/'source47.zip',SOURCE/'assignments.tsv',SOURCE/'historic/agc2-cluster-index.json']\n  raw=subprocess.run([sys.executable,'-B',str(SOURCE/'historic/finish_bundle.py'),*map(str,args)],\n      check=True,cwd=SOURCE,stdout=subprocess.PIPE,timeout=80).stdout\n  need(0<len(raw)<4*1024*1024,'Invalid finish preflight result size')\n  assembled=json.loads(raw)\n  need(set(assembled)=={'agw2-finish-08da.json','agw2-finish-b481.json','agw2-finish-736c.json','historic-08da.json','agw2-house-b481.json','agw2-house-736c.json'},'Unexpected finish preflight inventory')\n  for name,record in assembled.items():\n   payload=compact(record)\n   need(0<len(payload)<=2*1024*1024 and sha(payload)==ROLES[name][1],'Source preflight hash refused: '+name)\n   cache[name]=payload\n"),('verify();lot=get_sources();asset=generated_assets()', 'verify();lot=get_sources();asset=generated_assets(prewarm_finishes=True)')])
 src=runner.read_text(encoding='utf-8');lines=src.splitlines(keepends=True)
 tree=ast.parse(src)
 for n in reversed(tree.body):
  if isinstance(n,ast.Assign) and len(n.targets)==1 and getattr(n.targets[0],'id',None) in ('ROLES','PINS'):
   key=n.targets[0].id
   out=m.ROLES if key=='ROLES' else {p.relative_to(u).as_posix():sha(p.read_bytes()) for d in (u/'player',u/'source') for p in sorted(d.rglob('*')) if p.is_file()}
   lines[n.lineno-1:n.end_lineno]=[key+'='+repr(out)+'\n']
 runner.write_text(''.join(lines),encoding='utf-8',newline='\n')
 read=a.out/'ПРОЧТИ.txt';s=read.read_text(encoding='utf-8');s=s.replace('В этой сборке нет пруда, другой городской зоны или\nдополнительного визуального пакета для окон.','В трёх жилых домах восстановлены видимые полы, потолки и оконные откосы;\nу подъездов появились козырьки и наружные обрамления. Стёкла отдельно не рисуются.\nПруда и другой городской зоны в этой сборке нет.')
 read.write_text(s,encoding='utf-8',newline='\n')
 assert sha((player/'successor-input/agw2.wasm').read_bytes())=='c89a485de0b31435cec52042265f6472ee9f25124cfc86368b396bfef5ad5f73'
 assert not list((u/'source').rglob('__pycache__'))
 print('cross-layer exact-area checks',receipts)
 print('source-only staged',pins)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('out',type=Path);stage(p.parse_args())
