"""Produce one source-only AGW2 portable, only after complete ordinary browser path receipts."""
import argparse,hashlib,json,zipfile
from pathlib import Path
def sha(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser(description=__doc__)
for n in ['stage','current','firefox','chromium','out']:p.add_argument(n,type=Path)
a=p.parse_args()
assert sha(a.current.read_bytes())=='673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984'
bands=[(-11,-12),(-12,-11),(-11,-10),(-10,-11),(-11,-10),(-10,-9),(-9,-10),(-10,-11)]
for lane,run in [('firefox',a.firefox),('chromium',a.chromium)]:
 v=json.loads((run/'route.json').read_text())
 assert v['exactTravelOneAvatar'] and [s['house'] for s in v['visits']]==['b481','736c'] and v['cellar']['feet'][1]<76600
 assert [(t['from'],t['to']) for t in v['moves']]==bands
 assert all(x['exactPose'] and x['poseBefore']==x['poseAfter'] and x['latches']==[1,2,1,2] for x in v['moves'])
 assert v['end']['engine']['recoveries']=='0' and v['end']['engine']['historicalLatch']==2
 assert (run/'08da-approach-regression.json').is_file() and json.loads((run/'08da-approach-regression.json').read_text())['noNeighborGLChurn']
root=a.stage/'STRATA-AGW1-local-dev'
sub=root/'unified'
assert (root/'START.py').is_file() and (sub/'START_UNIFIED.py').is_file()
assert sha((sub/'player/successor-input/agw2.wasm').read_bytes())=='c89a485de0b31435cec52042265f6472ee9f25124cfc86368b396bfef5ad5f73'
assert not list(sub.glob('**/agw2-house-*.json')) and not list(sub.glob('**/agc3/*.json'))
preamble="""STRATA: единый западный район, расширенная локальная сборка

Распакуйте архив целиком. В Windows откройте PowerShell в этой папке:
py -3 START.py
В macOS/Linux: python3 START.py
Откройте первую ссылку «Единый западный район» из терминала. Не открывайте index.html.
Python 3.10+ и браузер с WebGL2. Интернет и pip не нужны.

WASD — ходьба, мышь — обзор. E взаимодействует с дверью стартового подъезда при
подходе сбоку. Два дополнительных пятиэтажных дома доступны в том же районе,
у них входные двери открыты в этой сборке. В обоих можно подняться на первый
жилой этаж. Прежний подвал остаётся доступен без перезапуска. Четыре старые
отдельные ссылки сохранены. Ctrl+C закрывает сервер.

На переключении большого участка и при некоторых операциях с дверью
возможны задержки. В этой сборке нет пруда, другой городской зоны или
дополнительного визуального пакета для окон. Это локальный район, не весь мир.
"""
prefix='STRATA-AGW2-local-dev/'
with zipfile.ZipFile(a.current) as old:
 for path in old.namelist():
  if path.endswith('/') or 'STRATA-HEN3-local-dev/' not in path:continue
  assert (root/path.removeprefix('STRATA-AGW1-local-dev/')).read_bytes()==old.read(path),path
with zipfile.ZipFile(a.out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for f in sorted(root.rglob('*')):
  if not f.is_file():continue
  rel=f.relative_to(root).as_posix()
  assert f.resolve()==f.absolute() and not any(q in rel for q in ('__pycache__','-expected.json'))
  entry=zipfile.ZipInfo(prefix+rel,date_time=(2026,12,2,0,0,0));entry.compress_type=zipfile.ZIP_DEFLATED
  z.writestr(entry,preamble.encode('utf-8') if rel=='ПРОЧТИ.txt' else f.read_bytes())
print(sha(a.out.read_bytes()),a.out,a.out.stat().st_size)
