"""Start one actual continuous game, with the exact previous optional local starts."""
import argparse,re,signal,subprocess,sys,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--qa',action='store_true');a=p.parse_args()
ROOT=Path(__file__).resolve().parent
OLD='STRATA-HEN3-local-dev/'
child=[]
def interrupt(*_):raise KeyboardInterrupt
signal.signal(signal.SIGTERM,interrupt)
def open_local(key,name,note,query='',raw=False):
 cmd=[sys.executable,'-u',str(ROOT/name)]+(['--qa'] if a.qa else [])+(['--bare-url'] if raw else [])
 proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,text=True)
 child.append(proc);u=proc.stdout.readline().strip()
 if not re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/(?:\?.*)?',u):raise RuntimeError('Не удалось запустить локальный STRATA: '+name)
 u=u.split('?')[0]
 print(note+': '+u+'?world=dev-successor'+query,flush=True)
 if a.qa:print(key+'_BASE='+u,flush=True)
try:
 open_local('UNIFIED','unified/START_UNIFIED.py','Единый западный район',raw=True)
 open_local('FRONT',OLD+'historic-front/START_HISTORIC.py','Прежний подъезд с улицы')
 open_local('DYNAMIC',OLD+'STRATA-AGD5-local-dev/interaction/START.py','Прежняя квартира 00А: дверь на E','&approach=tower')
 open_local('APARTMENT',OLD+'STRATA-AGD5-local-dev/STRATA-AGC4-plus-hillside/STRATA-AGC4-local-dev/START.py','Прежний квартал и квартиры','&approach=tower')
 open_local('HILLSIDE',OLD+'STRATA-AGD5-local-dev/STRATA-AGC4-plus-hillside/hillside/START_HILLSIDE.py','Прежний дом на склоне и подвал')
 while all(proc.poll() is None for proc in child):time.sleep(.3)
except KeyboardInterrupt:pass
finally:
 for proc in child:
  if proc.poll() is None:proc.terminate()
 for proc in child:
  try:proc.wait(timeout=3)
  except subprocess.TimeoutExpired:proc.kill();proc.wait()
