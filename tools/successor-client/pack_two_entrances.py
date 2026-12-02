"""Pack the exact AGC4 ZIP and on-demand hillside as two local entrances."""
import argparse,ast,hashlib,json,shutil,zipfile
from pathlib import Path
from urllib.parse import urlsplit
p=argparse.ArgumentParser(description=__doc__)
for n in ('game','cut','upper','source','assignments','existing','proof','out'):
 p.add_argument(n,type=lambda q:Path(q).resolve())
a=p.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(a.existing.read_bytes())=='f5bc208ca9bd13218fa60343207dc537ee19de406e99a2a75da2ac8b773ebcac'
root=a.out/'STRATA-AGC4-plus-hillside'; root.mkdir(parents=True)
with zipfile.ZipFile(a.existing) as z:
 for n in z.namelist():
  x=Path(n)
  assert x.parts and x.parts[0]=='STRATA-AGC4-local-dev' and not x.is_absolute() and '..' not in x.parts
 z.extractall(root)
home=root/'hillside';site=home/'player';data=home/'source';data.mkdir(parents=True)
def copy(x,y):y.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(x,y)
copy(a.source,data/'source47.zip');copy(a.assignments,data/'assignments.tsv')
for checkout,dst,entries in ((a.cut,data/'cut',['export_dev_hillside_excavation','export_dev_hillside_podval']),
 (a.upper,data/'upper',['export_dev_hillside_living_floor'])):
 orig=checkout/'tools/metro'
 scope={f.stem for f in orig.glob('*.py')}
 while entries:
  n=entries.pop();t=dst/(n+'.py')
  if t.exists():continue
  src=(orig/(n+'.py')).read_bytes();copy(orig/(n+'.py'),t)
  for v in ast.walk(ast.parse(src)):
   if isinstance(v,ast.ImportFrom) and v.module in scope:entries.append(v.module)
   if isinstance(v,ast.Import):entries.extend(q.name for q in v.names if q.name in scope)
assert json.loads((a.proof/'route.json').read_text())['actualTerrainReplacement']
tree={'index.html'}
for url in map(urlsplit,json.loads((a.proof/'requests.json').read_text())):
 if url.scheme!='http' or url.path=='/':continue
 n=url.path.removeprefix('/')
 if n not in ('successor-input/hillside-cut.json','successor-input/hillside-lower.json','successor-input/hillside-upper.json'):
  assert n not in ('scene.json','city-catalog.json','history.json') and not n.startswith('city-buildings/')
  tree.add(n)
for n in tree:copy(a.game/n,site/n)
starter=Path(__file__).with_name('hillside_offline_server.py').read_text()
pins={f.relative_to(home).as_posix():sha(f.read_bytes()) for f in sorted(home.rglob('*')) if f.is_file()}
(home/'START_HILLSIDE.py').write_text(starter.replace('__FILE_PINS__',json.dumps(pins,sort_keys=True,indent=2)),encoding='utf-8')
copy(Path(__file__).with_name('two_entrance_project_start.py'),root/'START.py')
(root/'ПРОЧТИ.txt').write_text('''STRATA: две локальные точки входа

Распакуй ZIP целиком. В Windows запусти в этой папке: py -3 START.py
В Linux/macOS: python3 START.py
Нужны Python 3.10+ и браузер с WebGL2, без установки модулей и без Интернета.
Терминал напечатает две ссылки:
1. Квартал с квартирами. Восьмиэтажка; от улицы иди к входу, затем к 00А.
2. Дом на склоне. Прямо через вход: верхние комнаты справа, ступени в подвал по прямой.
Это две отдельные точки входа в одну игру, не соединённые улицей или переходом.
WASD — ходить, мышь — смотреть, F — читать доступные наблюдения.
Ctrl+C остановит оба локальных сайта. Ничего не опубликовано.
Склон, помещения и подвал вычисляются по запросу из исходных данных.
''',encoding='utf-8')
shutil.make_archive(str(root),'zip',root_dir=root.parent,base_dir=root.name)
z=root.with_suffix('.zip');print(z.name,sha(z.read_bytes()),z.stat().st_size)
