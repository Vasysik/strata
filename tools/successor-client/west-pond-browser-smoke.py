"""Shared S1 route: guarded final street→original seam→dry bank, source standing-water pixels."""
import argparse,collections,io,json,math
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image
from playwright.sync_api import sync_playwright

p=argparse.ArgumentParser(description=__doc__)
p.add_argument('url');p.add_argument('out',type=Path);p.add_argument('--browser',choices=('chromium','firefox'),required=True)
a=p.parse_args();assert urlsplit(a.url).hostname in ('127.0.0.1','localhost');a.out.mkdir(parents=True,exist_ok=True)
def dump(n,v):(a.out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
def wet_pixels(data):
 im=Image.open(io.BytesIO(data)).convert('RGB').crop((100,120,1180,720))
 counts=collections.Counter((r,g,b) for r,g,b in im.getdata() if b-g>=9 and g-r>=18 and r<121 and 60<g<160 and b<188)
 return {'pixels':sum(counts.values()),'sampleColors':counts.most_common(8)}
with sync_playwright() as pw:
 opts=({'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium'
       else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}})
 browser=getattr(pw,a.browser).launch(**opts);page=browser.new_page(viewport={'width':1280,'height':800})
 errors=[];bad=[];requests=[]
 page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda h:bad.append([h.status,h.url]) if h.status>=400 else None)
 page.on('request',lambda q:requests.append(q.url))
 now=lambda:page.evaluate('STRATA_S1_QA()')
 def move(axis,target,tol=6):
  for k in range(28):
   current=now()['feet'][axis]
   if abs(current-target)<=tol:return
   pos=target>current
   key=(('w' if pos else 's') if axis==0 else ('d' if pos else 'a'))
   page.keyboard.down(key)
   try:
    if abs(current-target)<40:page.wait_for_timeout(24)
    else:
     op='>=' if pos else '<='
     page.wait_for_function(f'STRATA_S1_QA().feet?.[{axis}]{op}{target+(-5 if pos else 5)}',timeout=38000)
   finally:page.keyboard.up(key)
   page.wait_for_timeout(50)
  raise AssertionError((axis,target,now()['feet']))
 def aim(yaw,pitch):
  canvas=page.locator('canvas').first.bounding_box();x=canvas['x']+canvas['width']*.52;y=canvas['y']+canvas['height']*.46
  for _ in range(7):
   view=now()['view'];dx=(yaw-view['yaw']+math.pi)%(2*math.pi)-math.pi;dy=pitch-view['pitch']
   if abs(dx)<.006 and abs(dy)<.009:return
   off=max(-310,min(310,round(dx/.0028)));py=max(-220,min(220,round(-dy/.0028)))
   page.mouse.move(x,y);page.mouse.down()
   try:page.mouse.move(x+off,y+py,steps=5)
   finally:page.mouse.up()
   page.wait_for_timeout(65)
  raise AssertionError(('Look controls',yaw,pitch,now()['view']))
 try:
  page.goto(a.url+'?world=dev-successor&qa=1')
  page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
  assert now()['ready'],page.locator('#error').text_content()
  audit=page.evaluate('STRATA_S1_GPU_AUDIT()');dump('gpu-source.json',audit)
  assert audit['backend']=='WebGL2' and len(audit['sourceCatalog']['tileHashes'])==2 and len(audit['sourceCatalog']['rawHashes'])==0
  assert sum(b['count'] for b in audit['batches'] if b['kind']=='pond-water')==63
  assert sum(b['count'] for b in audit['batches'] if b['kind']=='pond-natural')==4800
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check()
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click()
  page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1 && STRATA_S1_QA().feet")
  begin=now()
  assert begin['engine']['groundMaterial']==1 and begin['engine']['waterColliders']==0 and begin['engine']['safeGround']
  move(2,40015,4);move(0,-90038,4)
  before=now();move(2,39960,4);after=now()
  assert before['feet'][2]>=40010 and after['feet'][2]<39970 and abs(before['feet'][0]-after['feet'][0])<=1
  move(0,-90000,6);move(2,39870,5);mixed=now()
  assert mixed['engine']['groundMaterial']==3 and mixed['engine']['grounded']
  move(2,37000,7);move(2,31535,5);bank=now()
  assert abs(bank['feet'][0]+90000)<=7 and 31531<=bank['feet'][2]<=31540 and bank['engine']['groundMaterial']==3 and bank['engine']['safeGround']
  assert bank['engine']['recoveries']=='0' and bank['engine']['waterLook']==[-900,755.98,301.5] and bank['engine']['actualWaterFaces']==21
  aim(math.pi,-.10);page.wait_for_timeout(150);away=wet_pixels(page.screenshot(path=str(a.out/'away-from-water.png')))
  aim(0,-.166);page.wait_for_timeout(160);water=wet_pixels(page.screenshot(path=str(a.out/'pond-visible-from-bank.png')))
  dump('pixels.json',{'authoredStandingWaterFaces':21,'toward':water,'away':away})
  assert water['pixels']>=200 and water['pixels']>=away['pixels']*8+120,(water,away)
  trail=page.evaluate('STRATA_S1_TRACE(12000)')['samples'];dump('trace.json',trail)
  assert len(trail)>200 and all(math.hypot(t['feet'][0]-u['feet'][0],t['feet'][2]-u['feet'][2])<=8*(t['tick']-u['tick']) and abs(t['feet'][1]-u['feet'][1])<=12*(t['tick']-u['tick']) for t,u in zip(trail[1:],trail))
  assert not errors and not bad and all(r.startswith(a.url) or r.startswith('blob:') for r in requests)
  deny=browser.new_page()
  def tamper(route):
   response=route.fetch();body=response.body();route.fulfill(response=response,body=body.replace(b'75598',b'75597',1))
  deny.route('**/west-pond.json',tamper)
  deny.goto(a.url+'?world=dev-successor&qa=1');deny.wait_for_function("document.querySelector('#error').textContent",timeout=16000)
  assert not deny.evaluate('STRATA_S1_QA().ready')
  dump('route.json',{'browser':a.browser,'start':begin,'drySeam':before,'afterSeam':after,'mixed':mixed,'bank':bank,
       'waterPixels':water,'cameraControlPixels':away,'tamperRejected':True,'visibleStandingWaterNotRiver':True})
  print('PASS real S1 final street, original seam, dry bank, visible source standing water and invalid-source rejection',a.browser)
 finally:
  dump('requests.json',requests);dump('errors.json',{'http':bad,'page':errors})
  if not (a.out/'route.json').exists():
   page.screenshot(path=str(a.out/'failed.png'))
   try:dump('failed.json',{**now(),'error':page.locator('#error').text_content()})
   except Exception:pass
  browser.close()
