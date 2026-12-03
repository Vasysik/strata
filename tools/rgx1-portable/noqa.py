"""Independently unpack final RGX1 ZIP and use ordinary launcher and game. No QA switch or mutation."""
import os,subprocess,sys,math,io,zipfile,hashlib,time,queue,threading,signal,re,json,tempfile
from pathlib import Path
from PIL import Image,ImageStat,ImageChops
from playwright.sync_api import sync_playwright
pack,out=map(Path,sys.argv[1:]);out.mkdir(exist_ok=True,parents=True);out=out.resolve()
assert hashlib.sha256(pack.read_bytes()).hexdigest()=='452e091276d1327463f721ccbc5e5299f329e09ba117e954ec224af147ed365f'
with tempfile.TemporaryDirectory(prefix='STRATA долина ') as td,zipfile.ZipFile(pack) as z:
 z.extractall(td);root=Path(td)/'STRATA-RGX1'
 with (out/'server.log').open('wb') as log:
  args=(['py','-3'] if os.name=='nt' else [sys.executable])+['START_UNIFIED.py']
  proc=subprocess.Popen(args,cwd=root,stdout=subprocess.PIPE,stderr=log,env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'},start_new_session=os.name!='nt')
  q=queue.Queue();threading.Thread(target=lambda:q.put(proc.stdout.readline().decode('utf-8').strip()),daemon=True).start()
  try:
   line=q.get(timeout=90);url=re.fullmatch(r'STRATA — весь маршрут: (http://127\.0\.0\.1:[0-9]+/\?world=dev-successor)',line)[1];errors=[];badhttp=[]
   with sync_playwright() as pw:
    br=pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
    try:
     pg=br.new_page(viewport={'width':1024,'height':640});pg.on('pageerror',lambda e:errors.append(str(e)));pg.on('response',lambda r:badhttp.append([r.status,r.url]) if r.status>=400 else None)
     pg.goto(url);pg.locator('#regional').click(timeout=90000);pg.wait_for_function("!document.querySelector('#play').disabled||!!document.querySelector('#error').textContent",timeout=90000)
     assert pg.url.endswith('?world=dev-region') and not pg.locator('#error').text_content()
     assert pg.evaluate("typeof STRATA_S1_QA==='undefined' && typeof STRATA_S1_TRACE==='undefined'")
     pg.locator('[data-tab=settings]').click();pg.locator('#dragLook').check();pg.locator('#settings-form button:not([type])').last.click();pg.locator('#play').click()
     caption=pg.locator('#objective');caption.wait_for()
     pg.wait_for_function("document.querySelector('#objective').textContent.includes('СЗ')")
     def shot(n):
      b=pg.screenshot(path=str(out/(n+'.png')));return Image.open(io.BytesIO(b)).convert('RGB').crop((80,115,920,510))
     one=shot('cold-west');pg.wait_for_timeout(300);two=shot('idle');pg.keyboard.down('w')
     try:pg.wait_for_timeout(1400)
     finally:pg.keyboard.up('w')
     three=shot('after-W');diff=lambda a,b:sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3
     idle=diff(one,two);move=diff(two,three);assert move>max(.35,idle*1.35),(idle,move)
     # Default -1.05 radians → east; positive mouse drag rotates east through north.
     for dx in (300,300,300,36):
      pg.mouse.move(380,280);pg.mouse.down();pg.mouse.move(380+dx,280,steps=3);pg.mouse.up();pg.wait_for_timeout(100)
     pg.wait_for_function("document.querySelector('#objective').textContent.startsWith('В ·')")
     pg.keyboard.down('w')
     try:pg.wait_for_function("document.querySelector('#objective').textContent.includes('сектор 4:4')",timeout=145000,polling=200)
     finally:pg.keyboard.up('w')
     shot('across-boundary');east=caption.inner_text()
     pg.keyboard.down('s')
     try:pg.wait_for_function("document.querySelector('#objective').textContent.includes('сектор 3:4')",timeout=30000,polling=200)
     finally:pg.keyboard.up('s')
     assert not pg.locator('#error').text_content() and not errors and not badhttp,(errors,badhttp)
     (out/'proof.json').write_text(json.dumps({'zipSha256':hashlib.sha256(pack.read_bytes()).hexdigest(),'os':sys.platform,'browser':br.version,'launcher':args,'link':url,'coldUrl':pg.url,'ordinaryHudEast':east,'ordinaryHudBack':caption.inner_text(),'idleMeanAbs':idle,'walkingMeanAbs':move,'errors':errors,'badHttp':badhttp},ensure_ascii=False,indent=2),encoding='utf-8')
    finally:br.close()
  finally:
   if os.name=='nt':subprocess.run(['taskkill','/F','/T','/PID',str(proc.pid)],capture_output=True,timeout=20)
   elif proc.poll() is None:os.killpg(proc.pid,signal.SIGTERM)
   proc.wait(timeout=15)

