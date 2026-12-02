"""Pack only observed player files and pinned generators; no baked parcels or apartment meshes."""
import argparse, ast, hashlib, json, shutil
from pathlib import Path
from urllib.parse import urlsplit
p=argparse.ArgumentParser()
for n in ('game','project','street','apartments','archive','assignments','evidence','output'):
 p.add_argument(n,type=lambda x:Path(x).resolve())
a=p.parse_args()
pack=a.output/'STRATA-AGC4-local-dev'; player=pack/'player'; data=pack/'source'; metro=data/'tools/metro'
metro.mkdir(parents=True)
def copy(src,dst):
 dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(src,dst)
sha=lambda b:hashlib.sha256(b).hexdigest()
sources=[a.project/'tools/metro',a.street/'tools/metro',a.apartments/'tools/metro']
local={v.stem for root in sources for v in root.glob('*.py')}
todo=['export_dev_heavy_ensemble','export_dev_rational_street','export_dev_heavy_apartments']
while todo:
 n=todo.pop();final=metro/(n+'.py')
 if final.exists():continue
 available=[(r/final.name).read_bytes() for r in sources if (r/final.name).is_file()]
 assert available and all(b==available[0] for b in available),'Conflicting exact producer dependency '+n
 source=available[0]
 final.write_bytes(source)
 for x in ast.walk(ast.parse(source)):
  if isinstance(x,ast.ImportFrom) and x.module in local:todo.append(x.module)
  if isinstance(x,ast.Import):todo.extend(a.name for a in x.names if a.name in local)
copy(sources[0]/'agc2-cluster-index.json',metro/'agc2-cluster-index.json')
copy(a.archive,data/'source47.zip')
copy(a.assignments,data/'assignments.tsv')
paths={'index.html'}
for v in ('open','closed'):
 assert (a.evidence/v/'route.json').exists()
 for path in map(urlsplit,json.loads((a.evidence/v/'requests.json').read_text())):
  if path.scheme!='http' or path.path=='/':continue
  f=path.path.removeprefix('/')
  if f.startswith('successor-input/agc3/') or f in ('successor-input/authored-interiors.json','successor-input/street-rational.json'):continue
  paths.add(f)
for f in sorted(paths):
 assert not f.startswith(('city-buildings/','history.json','city-catalog.json')) and not f.endswith('/agc3.wasm')
 copy(a.game/f,player/f)
server=Path(__file__).with_name('serve_ensemble.py').read_text().replace('import subprocess\n','import hashlib\n')
server=server.replace('from serve_raw_successor import sha, read_bounded, require, one_id','''ROOT=Path(__file__).resolve().parent

def sha(x): return hashlib.sha256(x).hexdigest()
def require(x,m):
    if not x: raise ValueError(m)
def read_bounded(p,n):
    require(0<p.stat().st_size<=n,f"Invalid file size: {p.name}")
    return p.read_bytes()
def one_id(x): return isinstance(x,str) and re.fullmatch(r"[a-f0-9]{64}",x) is not None

PINS=__HASHES__

def verify_tree():
    for rel,h in PINS.items():
        p=ROOT/rel
        require(not p.is_symlink() and p.resolve()==p and p.is_file() and sha(read_bounded(p,4*1024*1024))==h,
                "Archive source digest mismatch: "+rel)
    files={p.relative_to(ROOT).as_posix() for p in (ROOT/"source/tools/metro").iterdir()}
    require(files=={p for p in PINS if p.startswith("source/tools/metro/")},"Unexpected generator file")
''')
for marker in ('    metro=checkout/', '    metro=checkout/', '    raw=read_bounded'):
 start=server.index('    def git(*args):')
 stop=server.index(marker,start)
 server=server[:start]+server[stop:]
start=server.index('    for n in ("root",');stop=server.index('    class Handler',start)
server=server[:start]+'''    p.add_argument("--port",type=int,default=0)
    p.add_argument("--qa",action="store_true")
    a=p.parse_args()
    verify_tree()
    root=ROOT/"player"
    d=ROOT/"source"
    get=open_source(d,d/"source47.zip",d/"assignments.tsv",root/"successor-input/agc3-ensemble-index.json")
    street=open_street(d,d/"source47.zip",d/"assignments.tsv")
    interior=open_interior(d,d/"source47.zip",d/"assignments.tsv")

'''+server[stop:]
start=server.index('                elif head:');stop=server.index('                return\n',start)
server=server[:start]+'''                elif url.path in ("/","/index.html"):
                    allowed={"world=dev-successor"}|{"world=dev-successor&approach="+x for x in ("core","tower","civic")}
                    if a.qa:
                        allowed|={"world=dev-successor&qa=1&approach=tower&fixedDoors="+x for x in ("open","closed")}
                    if url.query not in allowed:
                        self.send_response(303);self.send_header("Location","/?world=dev-successor&approach=tower")
                        self.end_headers();return
                    self.path="/index.html"
                    (super().do_HEAD if head else super().do_GET)()
                elif ("player"+url.path) in PINS and not url.query:
                    (super().do_HEAD if head else super().do_GET)()
                else:
                    self.send_error(404,"File not in this loopback AGC4 package")
'''+server[stop:]
server=server.replace('        print(f"http://127.0.0.1:{server.server_port}/",flush=True);server.serve_forever()', '''        print(f"http://127.0.0.1:{server.server_port}/",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass''')
pins={f.relative_to(pack).as_posix():sha(f.read_bytes()) for f in sorted(pack.rglob('*')) if f.is_file()}
(pack/'START.py').write_text(server.replace('__HASHES__',json.dumps(pins,sort_keys=True,indent=2)),encoding='utf-8')
(pack/'ПРОЧТИ.txt').write_text('''STRATA AGC4: локальная проверка квартала и одного дома

Распакуй весь ZIP. В Windows открой в папке терминал и запусти: py -3 START.py
В macOS/Linux: python3 START.py
Нужны Python 3.10+ и браузер с WebGL2. Ничего качать или ставить через pip не надо.
Открой ссылку из терминала и нажми «ВОЙТИ В МИР». По умолчанию начнёшь у входа восьмиэтажки.
WASD — ходьба, мышь — взгляд, F — осмотреть доступное наблюдение.
Ctrl+C останавливает локальный сервер.

Подъезды, комнаты и дверные полотна связаны с теми же проверенными коллизиями.
Это фиксированный сценарий с открытыми дверями, без переключателя двери на лету.
События и тексты относятся к смоделированной истории игры, а не к реальному дому.
Здания, дорожное покрытие и комнаты вычисляются по запросу из исходных данных.
В архив не положены готовые меши. Сервер работает только на 127.0.0.1.
Это проверочный DEV-квартал, не публичный релиз и не весь мир STRATA.
''',encoding='utf-8')
shutil.make_archive(str(pack),'zip',root_dir=pack.parent,base_dir=pack.name)
print(sha(pack.with_suffix('.zip').read_bytes()),pack.with_suffix('.zip'))
