"""PRIVATE TEST ONLY: TLS at loopback forwards the exact unauthenticated local launcher bytes.
No network deployment. Trust only the ephemeral test leaf's locally derived SPKI in this browser."""
import base64,contextlib,hashlib,http.client,http.server,importlib.util,json,ssl,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from playwright.sync_api import BrowserType
gate_mod, archive, expected, out=sys.argv[1:]; out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
spec=importlib.util.spec_from_file_location('portable_gate',gate_mod); gate=importlib.util.module_from_spec(spec);spec.loader.exec_module(gate)
assert hashlib.sha256(Path(archive).read_bytes()).hexdigest()==expected
with tempfile.TemporaryDirectory() as td:
 home=Path(td); cert=home/'local.pem';key=home/'local-key.pem'
 subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-sha256','-nodes','-days','1','-subj','/CN=localhost','-addext','subjectAltName=IP:127.0.0.1','-keyout',str(key),'-out',str(cert)],check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
 pub=subprocess.check_output(['openssl','x509','-in',str(cert),'-pubkey','-noout']);der=subprocess.check_output(['openssl','pkey','-pubin','-outform','DER'],input=pub)
 spki=base64.b64encode(hashlib.sha256(der).digest()).decode()
 with zipfile.ZipFile(archive) as z:z.extractall(home/'game')
 with gate.launcher(home/'game'/'STRATA-AGW2-local-dev',out) as link:
  port=urlsplit(link).port
  class LocalRelay(http.server.BaseHTTPRequestHandler):
   def do_GET(self):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=90)
    try:
     c.request('GET',self.path);r=c.getresponse();b=r.read();self.send_response(r.status)
     for k,v in r.getheaders():
      if k.lower() not in ('server','date','connection','transfer-encoding','content-length'):self.send_header(k,v)
     self.send_header('Content-Length',str(len(b)));self.end_headers()
     try:self.wfile.write(b)
     except (ConnectionAbortedError,ConnectionResetError,BrokenPipeError,ssl.SSLError):pass
    finally:c.close()
   def log_message(self,*a):pass
  server=http.server.ThreadingHTTPServer(('127.0.0.1',0),LocalRelay);ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.load_cert_chain(cert,key)
  server.socket=ctx.wrap_socket(server.socket,server_side=True)
  thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  try:
   url='https://127.0.0.1:%s/?world=dev-successor'%server.server_port
   orig=BrowserType.launch
   def trusted_once(self,*args,**kw):
    kw['args']=[*kw.get('args',[]),'--ignore-certificate-errors-spki-list='+spki];return orig(self,*args,**kw)
   with patch.object(BrowserType,'launch',trusted_once):result=gate.browser_gate(url,'agw2',out,None)
   manifest=gate.inventory(link,'agw2')
   assert all(p.removeprefix('/successor-input/') in manifest for p in result['post200CancelledJSON'])
   assert result['ordinaryURL']==url and result['W_MAE']>result['idle_MAE']
   (out/'https-result.json').write_text(json.dumps({'publicHosting':False,'track':'loopback-TLS','archiveSHA256':expected,'result':result},ensure_ascii=False,indent=2),encoding='utf-8')
  finally:server.shutdown();server.server_close()
