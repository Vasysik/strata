"""Pure public-controls browser acceptance against the ZIP used by the user. No QA flag or state injection."""
import sys,os,subprocess,re,json,threading,queue,signal,hashlib,zipfile,secrets,math
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(sys.argv[1]).resolve();BROWSER=sys.argv[2];OUT=Path(sys.argv[3]).resolve();EXE=sys.argv[4] if len(sys.argv)>4 else None
OUT.mkdir(exist_ok=True,parents=True)
os.environ['PYTHONUTF8']='1';os.environ.setdefault('LIBGL_ALWAYS_SOFTWARE','1');os.environ.setdefault('MOZ_WEBRENDER','1')
server=subprocess.Popen([sys.executable,'-u','START.py'],cwd=ROOT,stdout=subprocess.PIPE,stderr=open(OUT/'server.log','wb'),text=True,start_new_session=os.name!='nt')
q=queue.Queue()
def pump():
 for line in server.stdout:q.put(line.strip())
threading.Thread(target=pump,daemon=True).start()
try:
 links=[q.get(timeout=60) for _ in range(5)];print(links[0],flush=True);u=re.fullmatch(r'Единый западный район: (http://127\.0\.0\.1:[0-9]+/\?world=dev-successor)',links[0])[1]
 with sync_playwright() as pw:
  prefs={'webgl.force-enabled':True,'webgl.disabled':False,'gfx.webrender.software':True,'media.hardware-video-decoding.enabled':False}
  options=({'args':['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage']} if BROWSER=='chromium' else {'firefox_user_prefs':prefs,'headless':False})
  if EXE:options['executable_path']=EXE
  b=getattr(pw,BROWSER).launch(**options);p=b.new_page(viewport={'width':1360,'height':910},device_scale_factor=1);p.set_default_timeout(60000)
  errs=[];urls=[];p.on('pageerror',lambda e:errs.append(str(e)));p.on('response',lambda r:urls.append(r.url))
  p.goto(u,wait_until='domcontentloaded');p.wait_for_function("!document.querySelector('#play').disabled||!!document.querySelector('#error').textContent",timeout=120000)
  assert p.evaluate("typeof globalThis.STRATA_S1_QA==='undefined'") and p.locator('#play').is_enabled(),p.locator('#error').text_content()
  assert 'от жилого района к пруду' in p.locator('#release-notice').inner_text()
  assert 'M' in p.locator('[data-tab=atlas]').inner_text()
  p.screenshot(path=str(OUT/'first-start-menu.png'))
  p.locator('[data-tab=settings]').click();p.locator('#dragLook').check();p.locator('#settings-form button:not([type]),#settings-form button[type=submit]').first.click()
  def resume():
   p.locator('#play').click();p.wait_for_function("!document.querySelector('#hud').hidden && !!document.querySelector('#objective').textContent && !document.querySelector('#objective').textContent.includes('Подгрузка')")
  def show(button=False):
   if button:p.locator('#hud-map').click()
   else:p.keyboard.press('m')
   p.locator('#west-bound-map').wait_for();f=p.frame_locator('#west-bound-map');f.locator('#west-status[data-state=verified]').wait_for();f.locator('#west-player[data-feet]').wait_for();return f
  resume();p.wait_for_timeout(350);f=show()
  def feet():return list(map(int,f.locator('#west-player').get_attribute('data-feet').split(',')))
  initial=feet(); assert -100001<=initial[0]<-98500 and 51000<initial[2]<51500,initial
  def recenter():
   f.locator('#west-player').click()
   f.locator(f'#center[data-x="{feet()[0]}"][data-z="{feet()[2]}"]').wait_for(state='attached')
  recenter();f.locator('#west-fit').click();p.screenshot(path=str(OUT/'map-in-game.png'))
  f.locator('#rx').fill('-1');f.locator('#rz').fill('1');f.locator('#locate button').click()
  f.locator('#center[data-x="-200000"][data-z="600000"]').wait_for(state='attached')
  for _ in range(12):
   f.locator('#west').click()
   if int(f.locator('#center').get_attribute('data-x')) < -410000:break
  at=[int(f.locator('#center').get_attribute('data-'+k)) for k in ['x','z']]; assert -800000<at[0]<-400000 and at[1]==600000,at
  f.locator('#map').focus();p.keyboard.press('Enter')
  read=f.locator('#reading[data-rx="-2"][data-rz="1"][data-height-cm]');read.wait_for(state='attached')
  cityfree=read.evaluate('e=>({...e.dataset})')
  assert cityfree['nature']=='2aaeaff215abd6e03078481658fea2171d00f9e78839c131c83578902f9f9932' and cityfree['hydro']=='dec9bfec8050a7a6d6a8101eca069bbfabd039da10bc5c1d2210a901d33d632b',cityfree
  assert [int(cityfree[k]) for k in ['x','z']]==at and feet()==initial
  assert abs(float(cityfree['heightCm']))>0;recenter();assert any(x.endswith('/terrain/nature_wasm.wasm') for x in urls)
  resume();p.keyboard.down('w');p.wait_for_timeout(2000);p.keyboard.up('w');p.wait_for_timeout(200);f=show(button=True)
  # The same iframe persists across close/open. Wait for the new host postMessage to commit; merely seeing any marker may sample the old open.
  old=','.join(map(str,initial));f.locator(f'#west-player[data-feet]:not([data-feet=\"{old}\"])').wait_for(timeout=15000);second=feet()
  assert math.dist(initial,second)>30 and math.dist(initial,second)<3000,(initial,second)
  recenter();resume();assert not errs,errs
  receipt={'scope':'real gold first start, no QA, no simulated position or extra player', 'engine':BROWSER,'version':b.version,'initialFeetCm':initial,'walkFeetCm':second,'movementCm':round(math.dist(initial,second),1),'samePausedFeetAfterPan':True,'sampledNonExportedRegion':cityfree,'parentGold':'bc4aab31fd714f9af0225d53588f226b53bef5b19a050d2cf696b8e91d68ac3a','delta':'3 UI assets + launcher pins + readme; original simulation intact; not another city gameplay route','ordinaryLinks':len(links)}
  (OUT/'receipt.json').write_text(json.dumps(receipt,indent=2,ensure_ascii=False)+'\n');print(json.dumps(receipt),flush=True);b.close()
finally:
 if os.name=='nt':subprocess.run(['taskkill','/F','/T','/PID',str(server.pid)],capture_output=True)
 elif server.poll() is None:os.killpg(server.pid,signal.SIGTERM)
 try:server.wait(8)
 except subprocess.TimeoutExpired:server.kill()
