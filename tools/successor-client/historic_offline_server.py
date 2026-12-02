"""Verified original historic house on localhost, lazily derived on first use."""
import argparse,hashlib,json,re,subprocess,sys
from http.server import HTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
PINS=__FILE_PINS__
HOME=Path(__file__).resolve().parent
SRC=HOME/'source';PLAYER=HOME/'player'
ROLES={
 'historic-base.json':'0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb',
 'historic-08da.json':'319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32',
}
FIXED=__FIXED__
def need(x,m):
 if not x:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def verify():
 for n,h in PINS.items():
  p=HOME/n
  need(p.is_file() and not p.is_symlink() and p.resolve()==p and 0<p.stat().st_size<4*1024*1024 and sha(p.read_bytes())==h,
       'Historic exact offline source mismatch: '+n)
 need({x.relative_to(HOME).as_posix() for x in SRC.rglob('*') if x.is_file()}=={x for x in PINS if x.startswith('source/')},
      'Unapproved historical producer file present')
memo={}
def generated(n):
 if n not in memo:
  data=subprocess.run([sys.executable,'-B',str(SRC/'metro/export_bound_historic_entry.py'),str(SRC/'source47.zip'),
   str(SRC/'assignments.tsv'),str(SRC/'metro/agc2-cluster-index.json')],cwd=SRC,check=True,stdout=subprocess.PIPE,timeout=40).stdout
  need(len(data)<224*1024,'Unexpected producer output cap')
  result=json.loads(data);need(isinstance(result,list) and len(result)==2,'Expected exact historical source and authored overlay')
  computed={}
  for tag,x in zip(ROLES,result):
   b=json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
   need(sha(b)==ROLES[tag],'Authored historical byte commitment mismatch')
   computed[tag]=b
  memo.update(computed)
 return memo[n]
def main():
 p=argparse.ArgumentParser();p.add_argument('--qa',action='store_true');a=p.parse_args()
 verify()
 class Handler(SimpleHTTPRequestHandler):
  extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript','.js':'text/javascript','.wasm':'application/wasm'}
  def __init__(self,*a,**k):super().__init__(*a,directory=str(PLAYER),**k)
  def process(self,head=False):
   if self.headers.get('Host','').lower() not in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}:
    self.send_error(403,'Matching loopback Host required');return
   u=urlsplit(self.path)
   if u.path in ('/','/index.html'):
    allowed={'world=dev-successor'}|({'world=dev-successor&qa=1'} if a.qa else set())
    if a.qa and FIXED:allowed.add('world=dev-successor&qa=1&fixedFrontDoor=closed')
    if u.query not in allowed:
     self.send_response(303);self.send_header('Location','/?world=dev-successor');self.end_headers();return
    self.path='/index.html';(super().do_HEAD if head else super().do_GET)();return
   n=u.path.removeprefix('/successor-input/')
   if u.path=='/successor-input/'+n and n in ROLES and not u.query:
    try:b=generated(n)
    except (ValueError,subprocess.SubprocessError) as e:
     self.log_error('Exact historical input refused: %s',e);self.send_error(409,'Historical authored source rejected');return
    self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Cache-Control','no-store')
    self.send_header('Content-Length',str(len(b)));self.end_headers()
    if not head:self.wfile.write(b)
    return
   if ('player'+u.path) in PINS and not u.query:
    (super().do_HEAD if head else super().do_GET)();return
   self.send_error(404,'Path not in this verified local player')
  def do_GET(self):self.process()
  def do_HEAD(self):self.process(True)
 with HTTPServer(('127.0.0.1',0),Handler) as http:
  print(f'http://127.0.0.1:{http.server_port}/',flush=True)
  try:http.serve_forever()
  except KeyboardInterrupt:pass
if __name__=='__main__':main()
