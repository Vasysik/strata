"""Real shared game HCL1 loopback route with ordinary keyboard and an invalid-cut boot control."""
import argparse, json, math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
CUT='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9'
ORIGINAL='3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae'
p=argparse.ArgumentParser(description=__doc__);p.add_argument('url');p.add_argument('out',type=Path);p.add_argument('--browser',required=True,choices=('chromium','firefox'));a=p.parse_args()
a.out.mkdir(parents=True,exist_ok=True)
url=urlsplit(a.url);assert url.hostname=='127.0.0.1' and url.scheme=='http' and not url.query
def save(k,v):(a.out/k).write_text(json.dumps(v,ensure_ascii=False,indent=2))
with sync_playwright() as pw:
 opts={'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium' else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}}
 browser=getattr(pw,a.browser).launch(**opts)
 page=browser.new_page(viewport={'width':1280,'height':800})
 errors=[];requests=[];bad=[]
 page.on('pageerror',lambda x:errors.append(str(x)))
 page.on('request',lambda x:requests.append(x.url))
 page.on('response',lambda x:bad.append([x.status,x.url]) if x.status>=400 else None)
 snap=lambda:page.evaluate('STRATA_S1_QA()')
 photo=lambda n:page.screenshot(path=str(a.out/(n+'.png')))
 def hold(key,expr):
  page.keyboard.down(key)
  try:page.wait_for_function(expr,timeout=20000)
  finally:page.keyboard.up(key)
 def go(axis,target,tol=9):
  for _ in range(14):
   value=snap()['feet'][axis]
   if abs(value-target)<=tol:return
   pos=target>value
   key=(('s' if pos else 'w') if axis==0 else ('a' if pos else 'd'))
   if abs(value-target)<65:
    page.keyboard.press(key,delay=22);page.wait_for_timeout(35);continue
   cmp='>=' if pos else '<='
   hold(key,f'STRATA_S1_QA().feet?.[{axis}] {cmp} {target+(-5 if pos else 5)}')
  raise AssertionError((axis,target,snap()['feet']))
 try:
  page.goto(a.url+'?world=dev-successor&qa=1')
  page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=120000)
  assert snap()['ready'],page.locator('#error').inner_text()
  proof=page.evaluate('STRATA_S1_GPU_AUDIT()');save('actual-gpu.json',proof)
  assert proof['backend']=='WebGL2'
  assert set(proof['sourceCatalog']['tileHashes'])=={'-10,5','-9,4','-8,5'}
  assert not any(x['sourceHash']==ORIGINAL for x in proof['batches'])
  cut=[x for x in proof['batches'] if x['kind']=='hillside-cut']
  assert len(cut)==1 and cut[0]['sourceHash']==CUT and cut[0]['count']==816
  assert cut[0]['materials']=={'1':690,'2':42,'5':84}
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check()
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click()
  page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine?.frames>1",timeout=20000)
  street=snap();photo('street-approach')
  assert street['engine']['cutActive'] and street['engine']['originalTargetColumns']==0
  go(0,-88725)
  foyer=snap()
  assert foyer['engine']['grounded'] and abs(foyer['feet'][1]-76800)<=8
  go(2,51550);go(0,-88985);go(2,51800)
  room=snap();photo('actual-upper-room')
  assert room['engine']['grounded'] and abs(room['feet'][1]-76800)<=8
  go(2,51550);go(0,-88725);go(2,51250)
  hold('w','STRATA_S1_QA().feet?.[0] < -89435 && STRATA_S1_QA().feet?.[1]<76555')
  cellar=snap();photo('actual-cellar')
  assert cellar['engine']['grounded'] and abs(cellar['feet'][1]-76540)<=8
  page.mouse.move(70,370);page.mouse.down()
  try:page.mouse.move(1192,370,steps=16)
  finally:page.mouse.up()
  page.wait_for_function('Math.abs(STRATA_S1_QA().engine?.yawCd-9000)<18')
  photo('stairs-up-from-cellar')
  hold('w','STRATA_S1_QA().feet?.[0]>-87590 && STRATA_S1_QA().feet?.[1]>76770')
  out=snap();photo('returned-to-natural-street')
  assert out['engine']['grounded'] and out['engine']['recoveries']=='0'
  assert out['engine']['supportMaterial']==1 and cellar['engine']['supportMaterial']==2
  trail=page.evaluate('STRATA_S1_TRACE(20000)')['samples']
  assert len(trail)>50 and not errors and not bad,(errors,bad)
  assert all(abs(b['feet'][1]-c['feet'][1])<=22*(c['tick']-b['tick']) for b,c in zip(trail,trail[1:]))
  assert all(u.startswith(a.url) or u.startswith('blob:') for u in requests)
  assert not any(urlsplit(u).path.endswith(('/agc3.wasm','/agc4.wasm','/city-catalog.json','/scene.json')) for u in requests)
  save('route.json',{'browser':a.browser,'street':street,'foyer':foyer,'room':room,'cellar':cellar,'returned':out,
    'routeMeters':sum(math.dist(b['feet'],c['feet']) for b,c in zip(trail,trail[1:]))/100,'actualTerrainReplacement':True})
  save('trail.json',trail)
  neg=browser.new_page()
  neg.route('**/hillside-cut.json',lambda route:route.fulfill(status=200,content_type='application/json',body='{}'))
  neg.goto(a.url+'?world=dev-successor&qa=1')
  neg.wait_for_function("document.querySelector('#error').textContent.length>0")
  assert not neg.evaluate('STRATA_S1_QA().ready')
  save('negative.json',{'invalidCutBlocked':True,'error':neg.locator('#error').text_content()})
  print('PASS real browser HCL1 street, upper room, basement, and return with exact edited terrain',a.browser)
 finally:
  save('requests.json',requests);save('errors.json',{'js':errors,'http':bad})
  if not (a.out/'route.json').exists():
   photo('failed')
   try:save('failed-state.json',snap())
   except Exception:pass
  browser.close()
