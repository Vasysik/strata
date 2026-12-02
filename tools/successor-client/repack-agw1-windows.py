"""Create a surgical portable Windows start fix from the exact verified AGW1 ZIP."""
import ast,hashlib,sys,zipfile
from pathlib import Path
ROOT='STRATA-AGW1-local-dev/'
ORIGINAL='2f6b00670b0fac77146004cccf41b9965cb890e7184b3d57c990930af311c61f'
HILLSIDE='STRATA-HEN3-local-dev/STRATA-AGD5-local-dev/STRATA-AGC4-plus-hillside/hillside/START_HILLSIDE.py'
def digest(b):return hashlib.sha256(b).hexdigest()
def once(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
def patch(src,dest):
 assert digest(src.read_bytes())==ORIGINAL
 with zipfile.ZipFile(src) as original:
  def text(rel):return original.read(ROOT+rel).decode('utf-8')
  landing='unified/player/index.html'
  app='unified/player/s1-app.mjs'
  launch='unified/START_UNIFIED.py'
  changes={
    landing: text(landing).replace('0.1.0-preview.4','Единый западный район / локальная версия').encode(),
    app: once(text(app),"status('S1 недоступен: отсутствует или несовместима обязательная подсистема.');error(e.code?e.code+': '+e.message:e.message);",'''status('Единый западный район не запустился.');
  const detail=e.code?e.code+': '+e.message:e.message;
  const advice=location.protocol==='file:'?'Не открывайте index.html напрямую. Распакуйте архив целиком, запустите START.py и откройте ссылку 127.0.0.1 из терминала.':
   /WebGL|GPU|graphics/i.test(detail)?'Проверьте, что в браузере доступен WebGL2; попробуйте другой браузер с аппаратным ускорением.':
   /409|source record|admission/i.test(detail)?'Локальные данные не прошли проверку. Оставьте окно запуска открытым и проверьте последнюю строку ошибки в терминале.':
   'Проверьте, что открыта первая ссылка из работающего START.py и архив распакован целиком.';
  error(detail+' · '+advice);''').encode(),
  }
  # The two servers accept precisely one optional stdout line ending before normal SHA checks.
  def framing(s,local):
   return once(s,local,local.replace(".removesuffix(b'\\n')","")+"\n"+("  " if local.startswith("  ") else "")+"raw=raw[:-2] if raw.endswith(b'\\r\\n') else raw.removesuffix(b'\\n')")
  h=text(HILLSIDE)
  a="   str(PLAYER/'successor-input/dev-terrain.json')],cwd=SRC,check=True,stdout=subprocess.PIPE,timeout=40).stdout.removesuffix(b'\\n')"
  changes[HILLSIDE]=framing(h,a).encode()
  s=once(text(launch),"  else:raw=raw.removesuffix(b'\\n')","  else:raw=raw[:-2] if raw.endswith(b'\\r\\n') else raw.removesuffix(b'\\n')")
  for asset in (landing,app):s=once(s,digest(original.read(ROOT+asset)),digest(changes[asset]))
  changes[launch]=s.encode()
  for path in [launch,HILLSIDE]:ast.parse(changes[path])
  assert all(changes[x]!=original.read(ROOT+x) for x in changes)
  with zipfile.ZipFile(dest,'w') as out:
   for row in original.infolist():
    b=changes[row.filename.removeprefix(ROOT)] if row.filename.startswith(ROOT) and row.filename.removeprefix(ROOT) in changes else original.read(row)
    out.writestr(row,b)
 with zipfile.ZipFile(src) as a,zipfile.ZipFile(dest) as b:
  assert a.namelist()==b.namelist()
  assert {s for s in a.namelist() if a.read(s)!=b.read(s)}=={ROOT+s for s in changes}
 print(digest(dest.read_bytes()),dest,len(changes))
if __name__=='__main__':patch(*map(Path,sys.argv[1:]))
