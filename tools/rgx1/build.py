"""Integrate opt-in off-archive regional route into exact A10 AGW2. Existing world remains default."""
from pathlib import Path
import hashlib,sys,ast,re,zipfile,shutil
archive,nature,wasm,src,out=map(Path,sys.argv[1:]);here=Path(__file__).parent
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(archive.read_bytes())=='8779d1a9e773b36f7a93a3f7e79fa8562170ed4c28f739ebbcbe4370c260e161'
assert sha(nature.read_bytes())=='80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5'
assert sha(wasm.read_bytes())=='136536872b2837631870014817c0abc1670604c93fd66897cd34b93d50c29360'
pref='STRATA-AGW2-local-dev/unified/'
with zipfile.ZipFile(archive) as z:
 for k in z.namelist():
  if not k.startswith(pref) or k.endswith('/'):continue
  t=out/k[len(pref):];t.parent.mkdir(parents=True,exist_ok=True); t.write_bytes(z.read(k))
pp=out/'player';r=pp/'region';r.mkdir(exist_ok=True)
for f in ['region-worker.mjs','region-runtime.mjs','region-render.mjs']:shutil.copyfile(here/f,r/f)
shutil.copyfile(wasm,r/'controller.wasm');shutil.copyfile(nature,r/'nature.wasm')
a3=src/'experiments/agent-03/nature-successor';a7=src/'experiments/agent-07/integration/region-walk-v1'
for f in ['region-ground.mjs','nature-regions.mjs']:shutil.copyfile(a3/f,r/f)
ad=(a7/'admission.mjs').read_text();assert ad.count('../../../agent-03/nature-successor/region-ground.mjs')==1
(r/'admission.mjs').write_text(ad.replace('../../../agent-03/nature-successor/region-ground.mjs','./region-ground.mjs')+'\nexport {compile as compileTrustedPair};\n')
def edit(path,a,b):
 s=path.read_text();assert s.count(a)==1,(path,a,s.count(a));path.write_text(s.replace(a,b))
app=pp/'s1-app.mjs'
edit(app,'let successorEntry=null,prismPilot=false;',"""const regionalRequested=new URLSearchParams(location.search).get('world')==='dev-region';
let successorEntry=null,prismPilot=false;""")
edit(app,'if(!successorRequested)installReleaseMusic();','if(!successorRequested&&!regionalRequested)installReleaseMusic();')
edit(app,'function showMap(){if(successorRequested){',"""function showMap(){if(regionalRequested){$('map').replaceChildren();$('map-info').textContent='Отдельный район за пределами городского архива. '+(runtime?.regionCaption()??'');return;}if(successorRequested){""")
edit(app,"if(successorRequested){\n   $('release-notice')","""if(regionalRequested){scene={stage:'dev-regional-ground'};prismPilot=true;
   document.title='STRATA / Дальний рельеф';$('regional').textContent='Вернуться в городской архив';$('regional').href='/?world=dev-successor';
   $('release-notice').textContent='Дальний район · отдельный вход, не переход из города. Две области рельефа по 4 км, пеший коридор 600 × 100 м; городских объектов здесь пока нет.';
  }else if(successorRequested){
   $('release-notice')""")
edit(app,'runtime=await openS1({canvas,scene,successor:successorEntry});','runtime=regionalRequested?await (await import("./region/region-runtime.mjs")).openRegion({canvas}):await openS1({canvas,scene,successor:successorEntry});')
edit(app,"  if(successorRequested){\n   if(actual.stage", """  if(regionalRequested){
   if(actual.stage!==scene.stage||actual.canonicalWorld!==false||runtime.evidence().loads.length!==1||runtime.auditGpu().pages.length!==1)throw Error('Неверный старт из одной области');
   const {cityModel}=await import('./city-exploration.mjs');model=cityModel;run=model.newRun();bound=actual;exploration=(await import('./region/region-runtime.mjs')).regionExplore;
  }else if(successorRequested){
   if(actual.stage""")
edit(app,"status(prismPilot?'Локальный DEV","status(regionalRequested?'Склон готов · WASD и мышь · соседняя область рассчитывается при подходе':prismPilot?'Локальный DEV")
edit(app,"$('objective').textContent=canDiscover()?", "$('objective').textContent=regionalRequested?runtime.regionCaption():canDiscover()?")
edit(app,"$('route-status').textContent='Исследуйте город", "$('route-status').textContent=regionalRequested?'Повернитесь на восток (В на компасе) и поднимайтесь по естественному склону. Вне сухого коридора движение ограничено.':'Исследуйте город")
edit(app,"status('Единый западный район не запустился.')","status(regionalRequested?'Дальний рельеф не запустился.':'Единый западный район не запустился.')")
edit(pp/'index.html','<p id="status"', '<a id="regional" style="color:inherit;display:inline-block;margin:8px" href="/?world=dev-region">Пешком по дальнему рельефу ↗</a><p id="status"')
launch=out/'START_UNIFIED.py'
edit(launch,"allowed={'world=dev-successor'}|({'world=dev-successor&qa=1'} if a.qa else set())","allowed={'world=dev-successor','world=dev-region'}|({'world=dev-successor&qa=1','world=dev-region&qa=1'} if a.qa else set())")
# Static mode changes should not queue behind an unrelated expensive old-city source
# emission. Keep all existing mutable source generator calls serialized as before.
edit(launch,'from http.server import HTTPServer,SimpleHTTPRequestHandler','from http.server import ThreadingHTTPServer as HTTPServer,SimpleHTTPRequestHandler\nfrom threading import Lock')
edit(launch,'verify();lot=get_sources();asset=generated_assets()', 'verify();lot=get_sources();asset=generated_assets();source_lock=Lock()')
edit(launch,'if match:self.body(lot(match.group(1)),head);return', 'if match:\n     with source_lock: data=lot(match.group(1))\n     self.body(data,head);return')
edit(launch,"if u.path=='/successor-input/'+tag and tag in ROLES:self.body(asset(tag),head);return", "if u.path=='/successor-input/'+tag and tag in ROLES:\n     with source_lock: data=asset(tag)\n     self.body(data,head);return")
s=launch.read_text();m=re.search(r'^PINS=(.*)$',s,flags=re.M);pins=ast.literal_eval(m[1])
for k in sorted(pp.rglob('*')):
 if k.is_file():pins[k.relative_to(out).as_posix()]=sha(k.read_bytes())
launch.write_text(s[:m.start()]+'PINS='+repr(dict(sorted(pins.items())))+s[m.end():])

