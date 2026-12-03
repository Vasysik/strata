"""Pack only the opt-in device-local app and a plain-language entry. No public deploy."""
from pathlib import Path
import sys,hashlib,zipfile,ast,re
root,dest=map(Path,sys.argv[1:]); sha=lambda b:hashlib.sha256(b).hexdigest()
pins=ast.literal_eval(re.search(r'^PINS=(.*)$',(root/'START_UNIFIED.py').read_text(),re.M)[1]);allowed=set(pins)
assert all((root/k).is_file() and sha((root/k).read_bytes())==v for k,v in pins.items())
assert sha((root/'player/successor-input/agp1.wasm').read_bytes())=='e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b'
assert all(root.joinpath(k).is_file() for k in ('START_UNIFIED.py','source/source47.zip'))
readme="""STRATA · отдельная локальная сборка AGP1 · город и пруд

Распакуйте ZIP в новую папку. Из этой папки в Windows выполните:
    py -3 START_UNIFIED.py
В Linux/macOS:
    python3 START_UNIFIED.py
Откройте показанную ссылку 127.0.0.1 в Chromium или Firefox с WebGL2; нажмите
«Войти в мир». Python 3.10+; pip, аккаунт, сеть и установка игры не нужны.
Ctrl+C в терминале останавливает локальный сервер. Не открывайте index.html.

Старт у западной башни, а не телепорт на берег. Между башней и прудом
вы всё время управляете одним персонажем. WASD — ходьба, мышь — обзор;
E — действие с доступной дверью. По дороге к пруду движок подгружает
соседний участок. Дождитесь его, если движение кратко замедлилось.
Последний отрезок улицы подходит к узкой сухой тропе вдоль берега.
Пруд можно увидеть, но нельзя в него зайти. Это стоячая вода, не река.
До воды есть другие кварталы исследуемого западного района, в том числе
дома и подвал; это не весь процедурный мир. Дороги здесь не везде замощены.
Берег пока слабо оформлен; большой водоём не подменяет гидрологию региона.

Эта необязательная сборка не заменяет AGW2. Публичная сеть отключена.
"""
with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 def write(name,data):
  i=zipfile.ZipInfo('STRATA-AGP1-city-to-pond/'+name,(2026,12,3,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,data)
 for name in sorted(allowed|{'START_UNIFIED.py'}):write(name,(root/name).read_bytes())
 write('ПРОЧТИ.txt',readme.encode('utf-8'))
print(sha(dest.read_bytes()),dest.stat().st_size)
