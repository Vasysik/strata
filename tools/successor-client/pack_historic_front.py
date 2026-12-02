"""Include one historic street start plus all exact unchanged previous playable entries."""
import argparse,ast,hashlib,json,re,shutil,zipfile
from pathlib import Path,PurePosixPath
from urllib.parse import urlsplit
PREVIOUS='edd723c0e1430851f8de1c959ad847d9a21d799834dbd9c814d40e88ae3edc82'
DYNAMIC='cd7b1ca797b76e8f1e8121649360f79164b7f879152adfa57daf6615db442aad'
FIXED='705af64bed354328d819d0f816349c4aea72d9dd353628c3da99d318398dd358'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
def need(x,m):
 if not x:raise ValueError(m)
def cp(a,b):b.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,b)
def replace(s,a,b):
 need(s.count(a)==1,'Prior exact player launcher shape changed');return s.replace(a,b)
def build(a):
 here=Path(__file__).parent
 need(sha(a.previous)==PREVIOUS,'Prior exact live apartment/slope kit required')
 fixed=a.fixed
 name='STRATA-HEN2-plus-entrances' if fixed else 'STRATA-HEN3-local-dev'
 archive=a.out/name;archive.mkdir(parents=True)
 original='STRATA-AGD5-local-dev'
 with zipfile.ZipFile(a.previous) as z:
  for n in z.namelist():
   p=PurePosixPath(n)
   need(p.parts and p.parts[0]==original and not p.is_absolute() and '..' not in p.parts,'Prior exact archive has invalid paths')
  z.extractall(archive)
 historic=archive/'historic-front';site=historic/'player';src=historic/'source';metro=src/'metro'
 inputs={'successor-input/historic-base.json','successor-input/historic-08da.json'}
 good=json.loads((a.proof/'browser/route.json').read_text())
 need((('open' in good and 'closed' in good) if fixed else ('openedOutside' in good and 'openedInside' in good and 'kitchen' in good)),
      'Actual corresponding browser route is required before packing')
 assets={'index.html'}
 for target in re.findall(r'"GET ([^ ]+) HTTP/1\.[01]" 200', (a.proof/'server.log').read_text()):
  u=urlsplit(target);n=u.path.removeprefix('/')
  if not n or n in inputs:continue
  p=PurePosixPath(n)
  need(not p.is_absolute() and '..' not in p.parts and not n.startswith(('city-buildings/','history.json','scene.json','city-catalog.json')) and (a.game/n).is_file(),
      'Non-game asset read in real historical route: '+n)
  assets.add(n)
 for n in sorted(assets):cp(a.game/n,site/n)
 physics='successor-input/'+('hen2.wasm' if fixed else 'hen3.wasm')
 need(sha(site/physics)==(FIXED if fixed else DYNAMIC),'Wrong historical admission WASM')
 cp(a.archive,src/'source47.zip');cp(a.assignments,src/'assignments.tsv')
 orig=a.generator/'tools/metro';cp(orig/'agc2-cluster-index.json',metro/'agc2-cluster-index.json')
 cp(here/'export_bound_historic_entry.py',metro/'export_bound_historic_entry.py')
 todo=['export_dev_historic_houses'];known={p.stem for p in orig.glob('*.py')}
 while todo:
  n=todo.pop();p=orig/(n+'.py');dest=metro/p.name
  if dest.exists():continue
  cp(p,dest)
  for item in ast.walk(ast.parse(p.read_text())):
   if isinstance(item,ast.ImportFrom) and item.module in known:todo.append(item.module)
   if isinstance(item,ast.Import):todo.extend(q.name for q in item.names if q.name in known)
 pins={f.relative_to(historic).as_posix():sha(f) for f in sorted(historic.rglob('*')) if f.is_file()}
 (historic/'START_HISTORIC.py').write_text((here/'historic_offline_server.py').read_text().replace('__FILE_PINS__',json.dumps(pins,sort_keys=True,indent=2)).replace('__FIXED__',str(fixed)),encoding='utf-8')
 wrapper=(archive/original/'START.py').read_text(encoding='utf-8')
 wrapper=replace(wrapper,'Start the two exact loopback instances','Start four exact loopback entrances')
 for old in ('interaction/START.py','STRATA-AGC4-plus-hillside/STRATA-AGC4-local-dev/START.py','STRATA-AGC4-plus-hillside/hillside/START_HILLSIDE.py'):
  wrapper=replace(wrapper,"start('"+old+"')","start('"+original+'/'+old+"')")
 wrapper=replace(wrapper,"    dynamic=start(","    front=start('historic-front/START_HISTORIC.py')\n    dynamic=start(")
 label='Подъезд с улицы: дверь на E, затем лестница' if not fixed else 'Подъезд с улицы: дверь открыта, затем лестница'
 wrapper=replace(wrapper,"    print('Квартира 00А:","    print("+repr(label+": ")+"+front+'?world=dev-successor',flush=True)\n    print('Квартира 00А:")
 wrapper=replace(wrapper,"        print('DYNAMIC_BASE='","        print('FRONT_BASE='+front,flush=True)\n        print('DYNAMIC_BASE='")
 (archive/'START.py').write_text(wrapper,encoding='utf-8')
 text='Распакуй архив целиком. В Windows в этой папке запусти: py -3 START.py\nВ Linux/macOS: python3 START.py\n\n'
 text+='Выбери первую ссылку и нажми «ВОЙТИ В МИР». Держи W к подъезду. '
 text+=('Дверь уже открыта. ' if fixed else 'Перед закрытой дверью отступи и сместись вправо на крыльце. Посмотри на дверь и нажми E. Полотно меняет положение без анимации. ')
 text+='В подъезде сверни к лестнице, поднимись к квартире наверху и пройди на кухню.\n\n'
 text+='Это один проверенный дом, не все типы домов и не единый связанный город. Три предыдущие ссылки остались без изменений.\nНужен Python 3.10+ и браузер с WebGL2, без установки пакетов или интернета.\nCtrl+C остановит локальные серверы.\n'
 (archive/'ПРОЧТИ.txt').write_text(text,encoding='utf-8')
 zip_path=Path(shutil.make_archive(str(a.out/name),'zip',root_dir=a.out,base_dir=name))
 print(sha(zip_path),zip_path.stat().st_size,zip_path)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for k in ('game','generator','archive','assignments','previous','proof','out'):
  p.add_argument(k,type=lambda s:Path(s).resolve())
 p.add_argument('--fixed',action='store_true');build(p.parse_args())
