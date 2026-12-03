"""HTTP test of actual worker: no pre-exported TSV/JSON or app state served."""
import argparse,functools,hashlib,http.server,json,os,threading
from pathlib import Path
from playwright.sync_api import sync_playwright
ap=argparse.ArgumentParser();ap.add_argument('stage',type=Path);ap.add_argument('browser',choices=['firefox','chromium']);ap.add_argument('report',type=Path);a=ap.parse_args()
class Handler(http.server.SimpleHTTPRequestHandler):
    urls=[]
    def do_GET(self):
        type(self).urls.append(self.path)
        if self.path=='/':
            self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(b'<!doctype html><meta charset=utf-8><title>RHP1 worker verification</title>');return
        if self.path.lstrip('/') not in {'regional-history.mjs','history-worker.mjs','region-ground.mjs','nature-regions.mjs','rhp1.wasm','nature_wasm.wasm'}:self.send_error(404);return
        return super().do_GET()
    def log_message(self,*a):pass
server=http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Handler,directory=str(a.stage)));threading.Thread(target=server.serve_forever,daemon=True).start()
try:
 with sync_playwright() as pw:
    br=getattr(pw,a.browser).launch(executable_path=os.getenv(a.browser.upper()),headless=True); pg=br.new_page();pg.goto('http://127.0.0.1:%s/'%server.server_port)
    report=pg.evaluate("""async()=>{
      const W=()=>new Worker('./history-worker.mjs',{type:'module'}),ask=(w,rx,rz,natureSha256)=>new Promise((resolve,reject)=>{w.onmessage=e=>e.data.error?reject(Error(e.data.error)):resolve(e.data.page);w.onerror=e=>reject(Error(e.message));w.postMessage({id:42,rx,rz,natureSha256});});
      const {joinFrontier}=await import('./regional-history.mjs');
      const coords=[[-1,0],[-2,0],[-2,1],[3,4],[4,4]],fps=[],seen={};let t=0; const interval=setInterval(()=>++t,20);
      let w=W();for(const [x,z] of coords){let before=t;let p=await ask(w,x,z);fps.push(t-before);seen[[x,z]]=p;} w.terminate();
      w=W(); let repeat=0;
      for(const [x,z] of coords.toReversed()){
         const got=await ask(w,x,z);if(JSON.stringify(got)!==JSON.stringify(seen[[x,z]]))throw Error("second cold worker differs");repeat++;}
      let rejects=0;
      for(const c of [[0,2500],[-2501,0],[1.5,0],[1,2,"0".repeat(64)]]){try{await ask(w,...c);}catch(e){rejects++;}}
      if(rejects!==4)throw Error('wrong coordinate or source accepted');w.terminate();clearInterval(interval);
      const pages=coords.map(c=>{const p=seen[c];return {region:c,ledger:p.source.regionLedgerSha256,nature:p.source.natureSha256,streets:p.streets.length,parcels:p.briefs.length,uses:p.briefs.reduce((o,b)=>(o[b.purpose]=(o[b.purpose]||0)+1,o),{}),epochs:p.districts.map(d=>d.frames.length)};});
      const seam=(a,b)=>{const s=joinFrontier(seen[a],seen[b]),r=joinFrontier(seen[b],seen[a]);if(JSON.stringify(s)!==JSON.stringify(r))throw Error('frontier order');return s;};
      return {pages,seams:[seam(coords[1],coords[2]),seam(coords[3],coords[4]),seam(coords[0],coords[1])],repeat,rejects,mainThreadTimerTicksPerRequest:fps};
    }""")
    br.close()
finally:server.shutdown()
expected={'-1,0':(458,635,'5b6b970241b4eb082e6ca44c848d4464acda678a003d485c9af26d6ee8ad39f4'),'-2,0':(0,0,'a42fafdd5b19513015ee029fb1840a466f2ef8c02eec17af65343c12b1fd2c29'),'-2,1':(212,408,'e6faaafbe0c5ee5ef8c9df3fbb77f6c3716c1c89dd41a721c485512ba5916c3f'),'3,4':(48,51,'80fe33a5ac0c7ba87e7ea9c94247d4b012fd806c21a6c1c0aabb47989b362bb7'),'4,4':(0,0,'e83642990cb1bbfab7f6c42221148c8e6be6989ed037ffe5974b1a4bdd76d698')}
for p in report['pages']:
 assert (p['parcels'],p['streets'],p['ledger'])==expected[','.join(map(str,p['region']))]
assert all(x>0 for x in report['mainThreadTimerTicksPerRequest'])
assert all(not s['physicallyOpen'] for s in report['seams'])
report.update(browser=a.browser,urls=sorted(set(Handler.urls)));a.report.write_text(json.dumps(report,indent=2)+'\n');print(a.browser,'PASS',report['mainThreadTimerTicksPerRequest'])
