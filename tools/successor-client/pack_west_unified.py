"""Pack one actual proved STRATA scene; never bundle regenerated meshes."""
import argparse,ast,hashlib,json,shutil,zipfile
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
HERE=Path(__file__).parent
ARCHIVE='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17'
ASSIGN='941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63'
def need(v,m):
 if not v:raise ValueError(m)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def copy(a,b):b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,b)
def closure(source,dest,entries,tables=()):
 entries=list(entries);source=source/'tools/metro'
 known={p.stem for p in source.glob('*.py')}
 for k in tables:copy(source/k,dest/k)
 while entries:
  n=entries.pop();p=source/(n+'.py');d=dest/p.name
  if d.exists():continue
  copy(p,d)
  for v in ast.walk(ast.parse(p.read_text())):
   if isinstance(v,ast.ImportFrom) and v.module in known:entries.append(v.module)
   if isinstance(v,ast.Import):entries.extend(t.name for t in v.names if t.name in known)
def build(a):
 need(sha(a.archive)==ARCHIVE and sha(a.assignments)==ASSIGN,'Original archive and assignment ledger required')
 proof=json.loads((a.proof/'route.json').read_text())
 need(proof['continuousSinglePage'] and len(proof['transfers']['transfers'])==4 and min(proof['pavingFacesByAudit'])>0,
    'Full real authored road loop and four physical swaps required, not a dry smoke')
 roles=json.loads(a.roles.read_text())
 need(isinstance(roles,dict) and len(roles)>=6,'Exact pinned generated overlay and roads required')
 whole=a.out/'STRATA-AGW1-local-dev';whole.mkdir(parents=True)
 need(sha(a.previous)=='6ca490ab628265c4d20de385ea3cc9c6b0d64a30d33eeff52373d1871a51dbbf','Previous verified fallback archive differs')
 with zipfile.ZipFile(a.previous) as z:
  for n in z.namelist():
   k=PurePosixPath(n)
   need(k.parts and k.parts[0]=='STRATA-HEN3-local-dev' and not k.is_absolute() and '..' not in k.parts,'Unsafe previous archive path')
  z.extractall(whole)
 root=whole/'unified';root.mkdir()
 source=root/'source';player=root/'player'
 copy(a.archive,source/'source47.zip');copy(a.assignments,source/'assignments.tsv')
 closure(a.city,source/'city',['export_dev_heavy_ensemble'],['agc2-cluster-index.json'])
 closure(a.historic,source/'historic',['export_dev_historic_houses'],['agc2-cluster-index.json'])
 closure(a.apartments,source/'apartments',['export_dev_heavy_apartments'],['agc2-cluster-index.json'])
 closure(a.cut,source/'cut',['export_dev_hillside_excavation','export_dev_hillside_podval'])
 closure(a.upper,source/'upper',['export_dev_hillside_living_floor'])
 for lane,items in json.loads(a.pave_sources.read_text()).items():
  closure(a.street if lane=='street' else a.paving,source/lane,items['entries'],items.get('tables',[]))
 assets={'index.html'}
 for u in map(urlsplit,json.loads((a.proof/'requests.json').read_text())):
  if u.scheme!='http' or u.path=='/':continue
  n=u.path.removeprefix('/')
  if n.startswith('successor-input/agc3/') or (n.startswith('successor-input/') and n.removeprefix('successor-input/') in roles):continue
  q=PurePosixPath(n)
  need(not q.is_absolute() and '..' not in q.parts and not n.startswith(('city-buildings/','history.json','scene.json','city-catalog.json')) and (a.game/n).is_file(),
       'Non-player resource was used: '+n)
  assets.add(n)
 for n in sorted(assets):copy(a.game/n,player/n)
 for name,(file,h,args,select) in roles.items():
  need((source/file).is_file() and len(h)==64 and all((root/x).is_file() for x in args),'Exact locked local source generator dependencies not staged')
 pins={p.relative_to(root).as_posix():sha(p) for p in sorted(root.rglob('*')) if p.is_file()}
 script=(HERE/'west_unified_offline_server.py').read_text().replace('__FILE_PINS__',repr(pins)).replace('__GENERATED_ROLES__',repr(roles))
 (root/'START_UNIFIED.py').write_text(script,encoding='utf-8')
 (whole/'START.py').write_text((HERE/'west_unified_project_start.py').read_text(encoding='utf-8'),encoding='utf-8')
 (whole/'ПРОЧТИ.txt').write_text('''STRATA: один непрерывный TEST-район

Распакуй архив целиком. В Windows открой PowerShell в этой папке и запусти:
py -3 START.py
В macOS/Linux: python3 START.py
Нужен Python 3.10+ и браузер с WebGL2. Интернет, аккаунт и pip не нужны.

Открой первую ссылку «Единый западный район» из терминала. WASD — ходьба, мышь — взгляд,
E — взаимодействие с дверью, если находишься достаточно близко и не мешаешь ей.
Между домами идёшь пешком, не выбираешь новый вход. Дверь закрывается и
сохраняет положение, даже если дом выгружен. Ctrl+C останавливает локальный сервер.

Четыре запасные ссылки ведут к прежним сценариям без изменений.
Это один проверенный район, ещё не весь мир STRATA. Пруд остаётся отдельной
проверкой, его нет в этом архиве. Исходная геометрия вычисляется при загрузке,
на стыках активных участков возможны короткие паузы.
''',encoding='utf-8')
 out=Path(shutil.make_archive(str(whole),'zip',root_dir=a.out,base_dir=whole.name))
 print(sha(out),out.stat().st_size,out)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('game','city','historic','apartments','cut','upper','street','paving','archive','assignments','proof','roles','pave_sources','previous','out'):
  p.add_argument(n,type=lambda s:Path(s).resolve())
 build(p.parse_args())
