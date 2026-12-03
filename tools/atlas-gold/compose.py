"""AW3. Put the ten admitted, pinned AW2 geography assets into the exact playable gold candidate. No runtime simulation mutation."""
from pathlib import Path,PurePosixPath
import json,re,hashlib,ast,zipfile,sys
sha=lambda b:hashlib.sha256(b).hexdigest()
root=Path(__file__).parent
base,donor,dest,pkg=map(Path,sys.argv[1:])
assert sha(base.read_bytes())=='bc4aab31fd714f9af0225d53588f226b53bef5b19a050d2cf696b8e91d68ac3a'
def one(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b)
assert not dest.exists() and not pkg.exists()
prefix='STRATA-West-and-Pond-local-dev/'
with zipfile.ZipFile(base) as z:
 old={}
 for item in z.infolist():
  p=item.filename.removeprefix(prefix)
  assert item.filename.startswith(prefix) and p and p not in old and '..' not in PurePosixPath(p).parts and not PurePosixPath(p).is_absolute() and '\\' not in p
  old[p]=z.read(item)
new=old.copy(); player='unified/player/'
names=json.loads((root/'aw2-inputs.json').read_text())
for name,digest in names.items():
 b=(donor/name).read_bytes();assert sha(b)==digest and player+'terrain/'+name not in old
 new[player+'terrain/'+name]=b
def edit(path,*pairs):
 s=new[path].decode()
 for a,b in pairs:s=one(s,a,b)
 new[path]=s.encode()
app=player+'west-runtime-v2.mjs'
edit(app,("import {candidate,", "import {createWestMapHost} from './terrain/west-atlas/west-host.mjs';\nimport {candidate,"),('showMap:()=>false','showMap:createWestMapHost(scene,SHA)'))
local=player+'terrain/west-atlas/'
edit(local+'west-source.mjs',('stage:"dev-city-successor-agp1"', 'stage:"dev-city-successor-agp1-finish"'),('STRATA-AGP1-ATLAS/AW2','STRATA-AGP1-FINISH-ATLAS/AW3'))
edit(local+'index.html',('AGP1 · сверенная карта местности.','Жилой район и пруд · карта местности.'), ('<title>STRATA • Западный район</title>', '<title>STRATA • Карта местности</title>'),('Западный район</h1>', 'Карта местности</h1>'))
page=player+'index.html';shell=player+'s1-app.mjs'
edit(page,('<strong>STRATA</strong><button id="pause">','<strong>STRATA</strong><button id="hud-map" aria-keyshortcuts="M">Карта · M</button><button id="pause">'),('data-tab="atlas">Карта</button>','data-tab="atlas">Карта · M</button>'),('M/N · Esc.','M (карта) · N (блокнот) · Esc.'))
edit(shell,("doorButton.onclick=tryPhysicalDoor;", "doorButton.onclick=tryPhysicalDoor;\n$('hud-map').onclick=()=>{if(playing)safePause('atlas')};"),("Локальный DEV-режим нового мира. Старый город не загружается.","Новая карта: от жилого района к пруду. Нажмите M или «Карта». Пунктир ведёт от башни к берегу."))
edit(local+'west-host.mjs',('{padding:12px}', '{padding:12px;width:min(96vw,1280px);max-width:96vw}'))
edit(local+'index.html',('>Весь подход</button>', '>Показать путь к пруду</button>'))
edit('ПРОЧТИ.txt',('Карта, визуальные указатели к пруду и полный мир пока не готовы.', 'M — карта: положение при открытии, подход от башни к пруду и рельеф. Вне подсвеченных клеток карта показывает природу, а не новые игровые районы.'))
f='unified/START_UNIFIED.py';s=old[f].decode(); m=re.search(r'^PINS=(.*)$',s,re.M);pins=ast.literal_eval(m[1])
assert all(sha(old['unified/'+k])==v for k,v in pins.items())
for k in [app,page,shell]+[player+'terrain/'+n for n in names]:pins[k.removeprefix('unified/')]=sha(new[k])
new[f]=(s[:m.start()]+'PINS='+repr(dict(sorted(pins.items())))+s[m.end():]).encode()
assert set(k for k in old if new[k]!=old[k])=={app,page,shell,f,'ПРОЧТИ.txt'} and len(new)==len(old)+10
dest.mkdir(parents=True)
with zipfile.ZipFile(pkg,'x') as out:
 for k,b in sorted(new.items()):
  target=dest/k;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(b)
  info=zipfile.ZipInfo('STRATA-West-Pond-Atlas/'+k,(2026,12,3,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;out.writestr(info,b)
print(sha(pkg.read_bytes()),pkg.stat().st_size)
