from pathlib import Path
import zipfile,hashlib,sys,ast,re
root,dest=map(Path,sys.argv[1:]);s=(root/'START_UNIFIED.py').read_text();p=ast.literal_eval(re.search(r'^PINS=(.*)$',s,flags=re.M)[1]);sha=lambda b:hashlib.sha256(b).hexdigest()
info="""STRATA / Дальний рельеф. Локальная игровая сборка RGX1.

Распакуйте архив целиком. В терминале из этой папки:
Windows: py -3 START_UNIFIED.py
Linux/macOS: python3 START_UNIFIED.py

Откройте показанный локальный адрес. Главная кнопка по-прежнему ведёт в городской район.
В меню рядом с ней нажмите «Пешком по дальнему рельефу», затем «Войти в мир».
WASD, мышь для обзора, Esc для паузы. Западный городской архив и дальний район — два
разных входа. Прямой дороги из города пока нет. Башни, дома и подземелья в дальнем
районе не реализованы. На старте видна долина на северо-западе. Повернитесь на восток (В на компасе)
и пройдите вверх по склону:
соседняя область рассчитывается на устройстве только при приближении. У западной
кромки видимая даль временно ограничена, пока вторая область ещё не построена.
Из одного края сухого коридора (600 × 100 м) можно дойти в другой и вернуться.
Остальная видимая земля не объявляется проходимой. Нет подмены пола, летания или
телепорта при переходе границы. Региональные данные получаются из генератора A03
локально. Контроллер A07. Для запуска нужен Python 3.10+ и браузер с WebGL2, службы
аккаунтов и внешний сервер не нужны. Сеть E1 отключена. Ctrl+C завершает сервер.
"""
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 def write(k,b):
  i=zipfile.ZipInfo('STRATA-RGX1/'+k,date_time=(2026,12,3,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;z.writestr(i,b)
 for k in sorted(set(p)|{'START_UNIFIED.py'}):
  b=(root/k).read_bytes()
  if k in p:assert sha(b)==p[k]
  write(k,b)
 write('ПРОЧТИ.txt',info.encode())
print(sha(dest.read_bytes()),dest.stat().st_size)

