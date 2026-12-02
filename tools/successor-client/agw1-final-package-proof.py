"""Exact public offline START with UTF8 paths and no player QA switch; WebGL and diagnostics evidence."""
from pathlib import Path
from zipfile import ZipFile
from urllib.parse import urlsplit,parse_qs
from playwright.sync_api import sync_playwright
from tempfile import gettempdir
import json,sys,subprocess,os,re,hashlib,threading,queue,time,io
src,out=map(Path,sys.argv[1:3]);mode=sys.argv[3];out=out.resolve();out.mkdir(parents=True,exist_ok=True)
tmp=Path(gettempdir())/'STRATA проверка Windows'/'Василий и игры'/('Новая папка (2) '+mode)
assert src.name=='STRATA-AGW1-Windows-start.zip' and mode=='package'
with ZipFile(src) as z:z.extractall(tmp)
root=tmp/'STRATA-AGW1-local-dev'

with (out/'terminal-errors.txt').open('w',encoding='utf-8') as err:
 process=subprocess.Popen([sys.executable,'-u','START.py'],cwd=root,stdout=subprocess.PIPE,stderr=err,encoding='utf-8',errors='replace')
 lines=queue.Queue()
 threading.Thread(target=lambda:[lines.put(line) for line in process.stdout],daemon=True).start()
 try:
  line=lines.get(timeout=120);matches=re.findall(r'http://[^ ]+',line.strip());assert len(matches)==1,line
  url=matches[0];assert parse_qs(urlsplit(url).query)=={'world':['dev-successor']},url
  more=[lines.get(timeout=120) for _ in range(4)]
  hillside=re.findall(r'http://[^ ]+',more[-1].strip())[0]
  (out/'terminal-start.txt').write_text(''.join([line,*more]),encoding='utf-8')
  with sync_playwright() as pw:
   profiles=[('default',[]),('software',['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']),('no-webgl',['--disable-webgl'])]
   summary={}
   for label,flags in profiles:
    browser=pw.chromium.launch(args=flags)
    page=browser.new_page(viewport={'width':1280,'height':800},device_scale_factor=1)
    errors=[];req=[];console=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda e:console.append([e.type,e.text]) if e.type in ('warning','error') else None)
    page.on('response',lambda r:req.append([r.status,r.url,r.headers.get('content-type')]))
    webgl=page.evaluate("()=>Boolean(document.createElement('canvas').getContext('webgl2'))")
    page.goto(url,wait_until='domcontentloaded')
    page.wait_for_function("!document.querySelector('#play').disabled||!!document.querySelector('#error').textContent",timeout=120000)
    text=lambda k:page.locator('#'+k).text_content()
    current={'webgl2':webgl,'status':text('status'),'error':text('error'),'pageErrors':errors,'console':console,'requests':req,
      'noQa':page.evaluate("typeof globalThis.STRATA_S1_QA==='undefined'"),'url':page.url,'enabled':page.locator('#play').is_enabled()}
    summary[label]=current
    if current['enabled']:
     page.locator('#play').click()
     page.wait_for_function("!document.querySelector('#hud').hidden && document.querySelector('#objective').textContent.length>0")
     page.screenshot(path=str(out/(label+'-before.png')))
     page.keyboard.down('w');page.wait_for_timeout(1100);page.keyboard.up('w')
     page.wait_for_timeout(200)
     page.screenshot(path=str(out/(label+'-after.png')))
     current['played']=page.locator('#hud').is_visible() and not text('error')
     current['frameChanged']=hashlib.sha256((out/(label+'-before.png')).read_bytes()).digest()!=hashlib.sha256((out/(label+'-after.png')).read_bytes()).digest()
    else:page.screenshot(path=str(out/(label+'-blocked.png')))
    browser.close()
   browser=pw.chromium.launch(args=profiles[1][1])
   page=browser.new_page()
   hreq=[]
   page.on('response',lambda r:hreq.append([r.status,r.url]))
   page.goto(hillside);page.wait_for_function("!document.querySelector('#play').disabled||!!document.querySelector('#error').textContent",timeout=120000)
   herror=page.locator('#error').text_content();assert page.locator('#play').is_enabled(),(herror,hreq)
   page.locator('#play').click()
   page.wait_for_function("!document.querySelector('#hud').hidden && document.querySelector('#objective').textContent.length>0")
   assert page.evaluate("typeof globalThis.STRATA_S1_QA==='undefined'") and not page.locator('#error').text_content()
   assert any(status==200 and u.endswith('.wasm') for status,u in hreq)
   assert not [status for status,u in hreq if status>=400],hreq
   summary['hillside']={'publicPlayed':True,'noQa':True,'requests':hreq}
   browser.close()
   (out/'public-result.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
   assert all(x['noQa'] for x in summary.values()),'Actual public proof must never expose pose/QA control'
   assert not summary['no-webgl']['enabled'] and summary['no-webgl']['error'],summary['no-webgl']
   assert summary['software'].get('played') and summary['software'].get('frameChanged'),summary['software']
   assert any(status==200 and u.endswith('/successor-input/agw1.wasm') and mt=='application/wasm' for status,u,mt in summary['software']['requests']),summary['software']
   assert not [status for status,u,_ in summary['software']['requests'] if status>=400],summary['software']
   assert 'WebGL2' in summary['no-webgl']['error'],summary['no-webgl']
 finally:
  if os.name=='nt':subprocess.run(['taskkill','/F','/T','/PID',str(process.pid)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  else:process.terminate()
  try:process.wait(timeout=4)
  except subprocess.TimeoutExpired:process.kill();process.wait()
