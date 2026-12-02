"""Start the two exact loopback instances without network, installation, or browser automation."""
import argparse,re,subprocess,sys,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--qa',action='store_true');a=p.parse_args()
root=Path(__file__).resolve().parent
children=[]
def start(name):
    proc=subprocess.Popen([sys.executable,'-u',str(root/name),*(['--qa'] if a.qa else [])],stdout=subprocess.PIPE,text=True)
    children.append(proc)
    u=proc.stdout.readline().strip()
    if not re.fullmatch(r'http://127\.0\.0\.1:[0-9]+/(?:\?.*)?',u):
        raise RuntimeError('Не удалось запустить локальную игру: '+name)
    return u.split('?')[0]
try:
    apt=start('STRATA-AGC4-local-dev/START.py')
    hill=start('hillside/START_HILLSIDE.py')
    print('Квартал и квартиры: '+apt+'?world=dev-successor&approach=tower',flush=True)
    print('Дом на склоне и подвал: '+hill+'?world=dev-successor',flush=True)
    if a.qa:
        print('APARTMENT_BASE='+apt,flush=True);print('HILLSIDE_BASE='+hill,flush=True)
    while all(proc.poll() is None for proc in children):time.sleep(.3)
except KeyboardInterrupt:pass
finally:
    for proc in children:
        if proc.poll() is None:proc.terminate()
    for proc in children:
        try:proc.wait(timeout=3)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
