"""Ordinary S1 WASD/drag/E on the same real historical exterior leaf and stair route."""
import argparse,io,json,math
from PIL import Image,ImageChops
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
DOOR='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('url');p.add_argument('out',type=Path);p.add_argument('--browser',choices=('chromium','firefox'),required=True)
a=p.parse_args();assert urlsplit(a.url).hostname in ('127.0.0.1','localhost');a.out.mkdir(parents=True,exist_ok=True)
def dump(n,v):(a.out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
with sync_playwright() as pw:
 opts=({'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium'
       else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}})
 browser=getattr(pw,a.browser).launch(**opts);page=browser.new_page(viewport={'width':1280,'height':800})
 errors=[];bad=[]
 page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda h:bad.append([h.status,h.url]) if h.status>=400 else None)
 now=lambda:page.evaluate('STRATA_S1_QA()')
 button=page.locator('#physical-door')
 def orient(yaw):
  canvas=page.locator('canvas').first.bounding_box();x=canvas['x']+canvas['width']*.54;y=canvas['y']+canvas['height']*.45
  for _ in range(6):
   d=(yaw-now()['view']['yaw']+math.pi)%(2*math.pi)-math.pi
   if abs(d)<.004:return
   offset=max(-300,min(300,round(d/.0028)))
   page.mouse.move(x,y);page.mouse.down()
   try:page.mouse.move(x+offset,y,steps=4)
   finally:page.mouse.up()
   page.wait_for_timeout(50)
  assert abs((yaw-now()['view']['yaw']+math.pi)%(2*math.pi)-math.pi)<.008
 def aim(x,z):
  px,_,pz=now()['feet'];orient(math.atan2(x-px,-(z-pz)))
 def move(axis,target,tol=8):
  orient(math.pi/2)
  for k in range(24):
   current=now()['feet'][axis]
   if abs(current-target)<=tol:return
   pos=target>current
   key=(('w' if pos else 's') if axis==0 else ('d' if pos else 'a'))
   page.keyboard.down(key)
   try:
    if abs(current-target)<36:page.wait_for_timeout(24)
    else:
     op='>=' if pos else '<='
     page.wait_for_function(f'STRATA_S1_QA().feet?.[{axis}]{op}{target+(-4 if pos else 4)}',timeout=15000)
   finally:page.keyboard.up(key)
   page.wait_for_timeout(38)
  raise AssertionError((axis,target,now()['feet']))
 def leaves(variant,revision):
  actual=page.evaluate('STRATA_S1_GPU_AUDIT()'); rows=[b for b in actual['batches'] if b.get('doorId')==DOOR]
  assert len(rows)==1 and rows[0]['doorState']==variant and rows[0]['interiorRevision']==revision and len(actual['batches'])==21
  added=[b for b in actual['batches'] if b['kind']=='08da-interior-contour'];assert len(added)==1 and added[0]['count']==7410 and added[0]['sourceHash']=='48c3df1672971ab26e6b450452985ed78a689c4782f3a793e38f5af3b2fdd906'
  return rows[0]['sha256']
 def perform(nonce,state):
  button.wait_for(state='visible',timeout=6000);assert button.is_enabled(),(now()['feet'],now()['engine']['doorEligibility'])
  page.keyboard.press('e')
  page.wait_for_function(f"STRATA_S1_QA().engine.door?.nonce==={nonce} || document.querySelector('#error').textContent",timeout=25000)
  data=now();assert data['engine']['door'] and data['engine']['door']['nonce']==nonce,page.locator('#error').text_content()
  assert data['engine']['frontDoor']==state and data['engine']['recoveries']=='0'
  return data,leaves(state,data['engine']['door']['revision'])
 def tilt(d):
  bounds=page.locator('canvas').bounding_box();x,y=bounds['width']*.53,bounds['height']*.43
  page.mouse.move(x,y);page.mouse.down()
  try:page.mouse.move(x,y+d,steps=6)
  finally:page.mouse.up()
  page.wait_for_timeout(140)
 def pair(name):
  page.wait_for_timeout(230)
  photos={};pose={}
  for flag in [True,False]:
   page.evaluate('(h)=>{window.__STRATA_CONTOUR_HIDE__=h;}',flag);page.wait_for_timeout(160)
   aud=page.evaluate('STRATA_S1_GPU_AUDIT()');current=now();e=current['engine']
   key='before' if flag else 'after'
   pose[key]={'feet':current['feet'],'eyeCm':e['eyeCm'],'yawCd':e['yawCd'],'pitch':current['view']['pitch'],'samePhysicsRevision':e['gpuAuditRevision'],'grounded':e['grounded'],'recoveries':e['recoveries']}
   photos[key]=page.screenshot(path=str(a.out/(name+'-'+key+'.png')))
   dump(name+'-'+key+'-gpu.json',aud)
  assert pose['before']==pose['after'] and pose['after']['grounded'] and pose['after']['recoveries']=='0',pose
  diff=ImageChops.difference(*[Image.open(io.BytesIO(photos[p])).convert('RGB') for p in ['before','after']])
  changed=sum(max(rgb)>12 for rgb in diff.getdata())
  assert changed>=200,(name,changed,pose)
  dump(name+'-same-camera.json',{'exactPose':pose['after'],'changedPixels':changed,'originalController':True,'transparentLayerDrawn':False,'glazingColliderAdded':False})
 try:
  page.goto(a.url+'?world=dev-successor&qa=1&contourProof=1')
  page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
  assert now()['ready'],page.locator('#error').text_content()
  closed_draw=leaves('closed',1)
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check();page.locator('#quality').select_option('640')
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1')
  street=now();page.keyboard.press('e');assert now()['engine']['door'] is None
  page.screenshot(path=str(a.out/'street-closed.png'))
  page.keyboard.down('w')
  try:
   page.wait_for_function('STRATA_S1_QA().feet?.[0]>-99115',timeout=14000)
   page.wait_for_function("STRATA_S1_QA().feet[0]>=-99099 && STRATA_S1_QA().feet[0]<=-99091",timeout=10000)
   first=now(); page.wait_for_function("(n)=>STRATA_S1_QA().tick>=n",arg=first['tick']+26,timeout=10000);contact=now()
  finally:page.keyboard.up('w')
  assert abs(first['feet'][0]-contact['feet'][0])<=1 and 26<=-99064.84-contact['feet'][0]<=34 and contact['tick']-first['tick']>=25
  assert contact['engine']['doorEligibility']==3
  page.keyboard.press('e'); assert now()['engine']['door'] is None
  move(0,-99120,5);move(2,51341,5);aim(-99062.84,51249)
  outside,open_draw=perform(1,'open');assert open_draw!=closed_draw
  page.screenshot(path=str(a.out/'authored-open-from-porch.png'))
  move(2,51249,5);move(0,-99012,5);aim(-99113.84,51198)
  shut,v=perform(2,'closed');assert v==closed_draw
  aim(-99062.84,51249)
  again,v=perform(3,'open');assert v==open_draw
  move(0,-98997);vestibule=now();assert abs(vestibule['feet'][1]-76785)<=7
  aim(-98600,51249);tilt(159);pair('vestibule-floor');tilt(-159);aim(-98294,51249)
  move(2,50749);move(0,-98575);mid=now();assert abs(mid['feet'][1]-76925)<=10
  move(2,50873);move(0,-98997);upper=now();assert abs(upper['feet'][1]-77065)<=8
  move(2,51249);move(0,-98879);move(2,51307);move(0,-98398);move(2,51082)
  kitchen=now();assert abs(kitchen['feet'][1]-77065)<=8 and kitchen['engine']['recoveries']=='0' and kitchen['engine']['grounded']
  aim(-98274.16,50808);pair('upper-kitchen-window')
  trail=page.evaluate('STRATA_S1_TRACE(10000)')['samples']
  assert len(trail)>60 and all(math.hypot(t['feet'][0]-u['feet'][0],t['feet'][2]-u['feet'][2])<=8*(t['tick']-u['tick']) and abs(t['feet'][1]-u['feet'][1])<=31*(t['tick']-u['tick']) for t,u in zip(trail[1:],trail))
  assert not errors and not bad
  dump('trace.json',trail);dump('route.json',{'browser':a.browser,'street':street,'blocked':contact,'openedOutside':outside,
    'closedInside':shut,'openedInside':again,'vestibule':vestibule,'upper':upper,'kitchen':kitchen,'sameAuthoredLeafEndpoints':[open_draw,closed_draw]})
  print('PASS actual exterior E with authority and GPU readback, original contact, entry, switchback stairs, upper apartment',a.browser)
 finally:
  dump('errors.json',{'http':bad,'page':errors})
  if not (a.out/'route.json').exists():
   page.screenshot(path=str(a.out/'failed.png'))
   try:dump('failed.json',{**now(),'error':page.locator('#error').text_content()})
   except Exception:pass
  browser.close()
