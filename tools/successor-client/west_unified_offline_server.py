"""One exact local city player on 127.0.0.1. All architecture and paving are materialized on demand."""
import argparse,hashlib,json,re,subprocess,sys
from http.server import HTTPServer,SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlsplit
PINS=__FILE_PINS__
ROLES=__GENERATED_ROLES__
HOME=Path(__file__).resolve().parent;PLAYER=HOME/'player';SOURCE=HOME/'source'
PARCEL=re.compile(r'^/successor-input/agc3/([a-f0-9]{64})\.json$')
def need(x,m):
 if not x:raise ValueError(m)
def sha(data):return hashlib.sha256(data).hexdigest()
def compact(x):return json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
def verify():
 for rel,h in PINS.items():
  p=HOME/rel
  need(p.is_file() and not p.is_symlink() and p.resolve()==p and 0<p.stat().st_size<=4*1024*1024 and sha(p.read_bytes())==h,
       'Exact AGW1 source archive hash: '+rel)
 need({p.relative_to(HOME).as_posix() for p in SOURCE.rglob('*') if p.is_file()}=={p for p in PINS if p.startswith('source/')},'Unexpected local source file')
def get_sources():
 sys.dont_write_bytecode=True
 sys.path.insert(0,str(SOURCE/'city'))
 from export_dev_heavy_ensemble import open_ensemble
 data=(SOURCE/'source47.zip').read_bytes();assign=(SOURCE/'assignments.tsv').read_bytes()
 _,_,_,gen=open_ensemble(data,assign,(SOURCE/'city/agc2-cluster-index.json').read_bytes())
 idx=json.loads((PLAYER/'successor-input/agc3-ensemble-index.json').read_text())
 rows={p['parcel_id']:p for p in idx['parcels']}
 need(len(rows)==37,'Exact unified native 37-source registry required')
 def lot(parcel):
  q=rows[parcel];record,kind=gen(parcel);b=compact(record)
  need(0<len(b)<=512*1024 and sha(b)==q['raw_sha256'],'Generated parcel differs from independent renderer/physics commitment')
  return b
 return lot
def generated_assets():
 cache={}
 def make(name):
  if name in cache:return cache[name]
  file,digest,arguments,select=ROLES[name]
  a=[sys.executable,'-B',str(SOURCE/file),*[str(HOME/x) for x in arguments]]
  raw=subprocess.run(a,cwd=SOURCE,check=True,stdout=subprocess.PIPE,timeout=50).stdout
  need(0<len(raw)<=2*1024*1024,'Exact generated overlay invalid')
  if select is not None:
   if isinstance(select,int):
    raw=compact(json.loads(raw)[select])
   else:
    rows=[h for h in json.loads(raw)['houses'] if h['parcel_id']==select]
    need(len(rows)==1,'Expected one exact historic overlay range');raw=compact(rows[0])
  else:raw=raw.removesuffix(b'\n')
  need(sha(raw)==digest,'Same source physics/render exact bytes refused')
  cache[name]=raw
  return raw
 return make
def main():
 p=argparse.ArgumentParser();p.add_argument('--qa',action='store_true');p.add_argument('--bare-url',action='store_true');a=p.parse_args()
 verify();lot=get_sources();asset=generated_assets()
 class Handler(SimpleHTTPRequestHandler):
  extensions_map={**SimpleHTTPRequestHandler.extensions_map,'.mjs':'text/javascript','.js':'text/javascript','.wasm':'application/wasm'}
  def __init__(self,*a,**k):super().__init__(*a,directory=str(PLAYER),**k)
  def body(self,b,head):
   self.send_response(200);self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)));self.send_header('Cache-Control','no-store')
   self.end_headers()
   if not head:self.wfile.write(b)
  def response(self,head=False):
   if self.headers.get('Host','').lower() not in {f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'}:
    self.send_error(403,'Matching loopback Host required');return
   u=urlsplit(self.path)
   if u.path in ('/','/index.html'):
    allowed={'world=dev-successor'}|({'world=dev-successor&qa=1'} if a.qa else set())
    if u.query not in allowed:
     self.send_response(303);self.send_header('Location','/?world=dev-successor');self.end_headers();return
    self.path='/index.html';(super().do_HEAD if head else super().do_GET)();return
   if u.query:self.send_error(404,'Unknown local source path');return
   match=PARCEL.match(u.path)
   tag=u.path.removeprefix('/successor-input/')
   try:
    if match:self.body(lot(match.group(1)),head);return
    if u.path=='/successor-input/'+tag and tag in ROLES:self.body(asset(tag),head);return
   except KeyError:
    self.send_error(404,'No source parcel in this exact world');return
   except (ValueError,subprocess.SubprocessError) as e:
    self.log_error('Exact AGW1 source reconstruct failed: %s',e);self.send_error(409,'Source record failed exact admission');return
   if ('player'+u.path) in PINS:
    (super().do_HEAD if head else super().do_GET)();return
   self.send_error(404,'Path not in this verified local player')
  def do_GET(self):self.response()
  def do_HEAD(self):self.response(True)
 with HTTPServer(('127.0.0.1',0),Handler) as s:
  uri=f'http://127.0.0.1:{s.server_port}/'
  print(uri if a.qa or a.bare_url else 'STRATA — весь маршрут: '+uri+'?world=dev-successor',flush=True)
  try:s.serve_forever()
  except KeyboardInterrupt:pass
if __name__=='__main__':main()
