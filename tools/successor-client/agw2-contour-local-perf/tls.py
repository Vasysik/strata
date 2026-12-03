"""PRIVATE TEST ONLY: TLS at loopback forwards the exact unauthenticated local launcher bytes.
The game is expected to REFUSE TLS even on loopback; verify that unchanged guard. No network deployment. Trust only the ephemeral test leaf's locally derived SPKI in this browser."""
import base64,contextlib,hashlib,http.client,http.server,importlib.util,json,ssl,subprocess,sys,tempfile,threading,zipfile
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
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
   with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--ignore-certificate-errors-spki-list='+spki])
    try:
     ctx=browser.new_context(service_workers='block');page=ctx.new_page();requests=[];errors=[];foreign=[]
     origin=url.split('/?')[0]
     def visit(r):
      if r.request.url.startswith(origin+'/'):r.continue_()
      else:foreign.append(r.request.url);r.abort()
     ctx.route('**/*',visit);page.on('request',lambda r:requests.append(r.url));page.on('pageerror',lambda e:errors.append(str(e)))
     page.goto(url,wait_until='domcontentloaded');page.wait_for_function("document.querySelector('#error').textContent.length>0 || !document.querySelector('#play').disabled",timeout=60000)
     msg=page.locator('#error').text_content()
     assert msg.startswith('SUCCESSOR_DEV_ONLY: Новый мир доступен только на локальном DEV-сервере.'),msg
     assert page.locator('#play').is_disabled() and page.locator('#hud').is_hidden() and page.url==url
     assert not errors and not foreign and all('/successor-input/agw2.wasm' not in u for u in requests),(errors,foreign,requests)
     assert page.evaluate("window.isSecureContext && typeof window.STRATA_S1_QA==='undefined'")
     result={'refused':True,'exactMessage':msg,'playDisabled':True,'hudHidden':True,'noAGW2Wasm':True,'external':foreign}
    finally:browser.close()
   (out/'https-result.json').write_text(json.dumps({'publicHosting':False,'track':'loopback-TLS-deny','archiveSHA256':expected,'result':result},ensure_ascii=False,indent=2),encoding='utf-8')
  finally:server.shutdown();server.server_close()
