"""Ordinary S1 WASD/drag/E on the same real historical exterior leaf and stair route."""
import argparse,json,math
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
 def pitch_to(pitch):
  canvas=page.locator('canvas').first.bounding_box();x=canvas['x']+canvas['width']*.54;y=canvas['y']+canvas['height']*.45
  for _ in range(4):
   dy=pitch-now()['view']['pitch']
   if abs(dy)<.006:return
   offset=max(-250,min(250,round(-dy/.0028)))
   page.mouse.move(x,y);page.mouse.down()
   try:page.mouse.move(x,y+offset,steps=4)
   finally:page.mouse.up()
   page.wait_for_timeout(50)
  assert abs(pitch-now()['view']['pitch'])<.012
 def photos(prefix,poses):
  for label,yaw,pitch in poses:
   orient(yaw);pitch_to(pitch);page.wait_for_timeout(140)
   page.screenshot(path=str(a.out/(prefix+'-'+label+'.png')))
  pitch_to(0)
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
  assert len(rows)==1 and rows[0]['doorState']==variant and rows[0]['interiorRevision']==revision and len(actual['batches'])==20
  return rows[0]['sha256']
 def perform(nonce,state):
  button.wait_for(state='visible',timeout=6000);assert button.is_enabled(),(now()['feet'],now()['engine']['doorEligibility'])
  page.keyboard.press('e')
  page.wait_for_function(f"STRATA_S1_QA().engine.door?.nonce==={nonce} || document.querySelector('#error').textContent",timeout=25000)
  data=now();assert data['engine']['door'] and data['engine']['door']['nonce']==nonce,page.locator('#error').text_content()
  assert data['engine']['frontDoor']==state and data['engine']['recoveries']=='0'
  return data,leaves(state,data['engine']['door']['revision'])
 try:
  page.goto(a.url+'?world=dev-successor&qa=1')
  page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
  assert now()['ready'],page.locator('#error').text_content()
  closed_draw=leaves('closed',1)
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check()
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1')
  street=now();page.keyboard.press('e');assert now()['engine']['door'] is None
  page.screenshot(path=str(a.out/'street-closed.png'))
  page.keyboard.down('w')
  try:
   page.wait_for_function('STRATA_S1_QA().feet?.[0]>-99115',timeout=14000)
   page.wait_for_timeout(500);first=now();page.wait_for_timeout(500);contact=now()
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
  page.screenshot(path=str(a.out/'vestibule.png'))
  move(2,50749)
  move(0,-98917)
  photos('stairs',[('straight',math.pi/2,.18),('offset',math.pi/2-.17,.09),('steep',math.pi/2+.12,.23)])
  move(0,-98575);mid=now();assert abs(mid['feet'][1]-76925)<=10
  move(2,50873);move(0,-98997);upper=now();assert abs(upper['feet'][1]-77065)<=8
  move(2,51249);move(0,-98879);move(2,51307);move(0,-98398);move(2,51082)
  kitchen=now();assert abs(kitchen['feet'][1]-77065)<=8 and kitchen['engine']['recoveries']=='0' and kitchen['engine']['grounded']
  aim(-98445.8,50790)
  angle=now()['view']['yaw']
  photos('kitchen',[('worktop',angle,-.23),('wide',angle-.22,-.14),('window',angle+.24,-.13)])
  page.screenshot(path=str(a.out/'upper-kitchen.png'))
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
