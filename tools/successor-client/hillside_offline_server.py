"""Checked loopback-only same-player HCL1 runtime with on-demand original source."""
import argparse,hashlib,re,subprocess,sys
from http.server import HTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
PINS=__FILE_PINS__
HOME=Path(__file__).resolve().parent
PLAYER=HOME/'player'
SRC=HOME/'source'
ROLES={
 'hillside-cut.json':('cut/export_dev_hillside_excavation.py','c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9'),
 'hillside-lower.json':('cut/export_dev_hillside_podval.py','0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b'),
 'hillside-upper.json':('upper/export_dev_hillside_living_floor.py','fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305')
}
def need(x,m):
 if not x:raise ValueError(m)
def digest(x):return hashlib.sha256(x).hexdigest()
def verify():
 for n,h in PINS.items():
  p=HOME/n
  need(p.is_file() and not p.is_symlink() and p.resolve()==p and 0<p.stat().st_size<4*1024*1024 and digest(p.read_bytes())==h,
       'HCL1 archive digest mismatch: '+n)
 need({x.relative_to(HOME).as_posix() for x in SRC.rglob('*') if x.is_file()}=={x for x in PINS if x.startswith('source/')},'Unexpected generator file')
memo={}
def authored(n):
 if n not in memo:
  p,h=ROLES[n]
  raw=subprocess.run([sys.executable,'-B',str(SRC/p),str(SRC/'source47.zip'),str(SRC/'assignments.tsv'),
   str(PLAYER/'successor-input/dev-terrain.json')],cwd=SRC,check=True,stdout=subprocess.PIPE,timeout=40).stdout.removesuffix(b'\n')
  need(0<len(raw)<=128*1024 and digest(raw)==h,'HCL1 generated source does not match exact admitted bytes')
  memo[n]=raw
 return memo[n]
def start():
 p=argparse.ArgumentParser();p.add_argument('--qa',action='store_true');a=p.parse_args()
 verify()
 class Handler(SimpleHTTPRequestHandler):
  extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript','.js':'text/javascript','.wasm':'application/wasm'}
  def __init__(self,*a,**kw):super().__init__(*a,directory=str(PLAYER),**kw)
  def process(self,head=False):
   if self.headers.get('Host','').lower() not in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}:
    self.send_error(403,'Matching loopback Host required');return
   u=urlsplit(self.path)
   if u.path in ('/','/index.html'):
    allowed={'world=dev-successor'}|({'world=dev-successor&qa=1'} if a.qa else set())
    if u.query not in allowed:
     self.send_response(303);self.send_header('Location','/?world=dev-successor');self.end_headers();return
    self.path='/index.html';(super().do_HEAD if head else super().do_GET)();return
   n=u.path.removeprefix('/successor-input/')
   if u.path=='/successor-input/'+n and n in ROLES and not (u.query or head):
    try:b=authored(n)
    except (ValueError,subprocess.SubprocessError) as e:
     self.log_error('Exact authored HCL1 source rejected: %s',e);self.send_error(409,'Authored source rejected');return
    self.send_response(200);self.send_header('Content-Type','application/json')
    self.send_header('Cache-Control','no-store');self.send_header('Content-Length',str(len(b)))
    self.end_headers();self.wfile.write(b);return
   if 'player'+u.path in PINS and not u.query:
    (super().do_HEAD if head else super().do_GET)();return
   self.send_error(404,'Path not in this verified player')
  def do_GET(self):self.process()
  def do_HEAD(self):self.process(True)
 with HTTPServer(('127.0.0.1',0),Handler) as s:
  print(f'http://127.0.0.1:{s.server_port}/',flush=True)
  try:s.serve_forever()
  except KeyboardInterrupt:pass
if __name__=='__main__':start()
