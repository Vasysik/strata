"""Same app and same actor: close the authenticated 00A leaf, physically hit it, reopen, then reach kitchen."""
import argparse,json,math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ID='55d751d43cb61f0e7b48e7ef8d784c7254fb8674aee00f7b1898c1a181cff6ce'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('url');p.add_argument('out',type=Path);p.add_argument('--browser',choices=('chromium','firefox'),required=True)
a=p.parse_args(); assert urlsplit(a.url).hostname in ('localhost','127.0.0.1');a.out.mkdir(parents=True,exist_ok=True)
def dump(path,obj):(a.out/path).write_text(json.dumps(obj,ensure_ascii=False,indent=2))
with sync_playwright() as pw:
 opts={'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium' else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}}
 browser=getattr(pw,a.browser).launch(**opts);page=browser.new_page(viewport={'width':1280,'height':800})
 errors=[];gone=[]
 page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('response',lambda r:gone.append([r.status,r.url]) if r.status>=400 else None)
 snap=lambda:page.evaluate('STRATA_S1_QA()')
 button=page.locator('#physical-door')
 def face_west():
  # Browser mouse only, using the normal drag-look setting. No playtest pose mutation.
  canvas=page.locator('canvas').first.bounding_box();x=canvas['x']+canvas['width']*.6;y=canvas['y']+canvas['height']*.45
  for _ in range(4):
   cur=snap()['view']['yaw'];d=(-math.pi/2-cur+math.pi)%(2*math.pi)-math.pi
   if abs(d)<.024:return
   px=max(-350,min(350,round(d/.0028)))
   page.mouse.move(x,y);page.mouse.down()
   try:page.mouse.move(x+px,y,steps=4)
   finally:page.mouse.up()
   page.wait_for_timeout(50)
  assert abs(snap()['view']['yaw']+math.pi/2)<.035
 def move(axis,target,tol=8):
  for attempt in range(26):
   current=snap()['feet'][axis]
   if abs(current-target)<=tol:return
   y=snap()['view']['yaw']; vecs={'w':(math.sin(y),-math.cos(y)),'a':(-math.cos(y),-math.sin(y)),'s':(-math.sin(y),math.cos(y)),'d':(math.cos(y),math.sin(y))}
   k=max(vecs,key=lambda k:vecs[k][axis//2]*(1 if target>current else -1))
   cmp='>=' if target>current else '<=';padded=target+(-4 if target>current else 4)
   page.keyboard.down(k)
   try:
    if abs(current-target)<30:page.wait_for_timeout(22)
    else:page.wait_for_function(f'STRATA_S1_QA().feet?.[{axis}] {cmp} {padded}',timeout=16000,polling='raf')
   finally:page.keyboard.up(k)
   page.wait_for_timeout(40)
  raise AssertionError((axis,target,snap()['feet']))
 def leaf(flag):
  report=page.evaluate('STRATA_S1_GPU_AUDIT()');leaves=[b for b in report['batches'] if b.get('doorId')==ID]
  assert len(leaves)==1 and leaves[0]['doorState']==flag
  return leaves[0]
 try:
  page.goto(a.url+'?world=dev-successor&qa=1&approach=tower')
  page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
  assert snap()['ready'],page.locator('#error').text_content()
  assert leaf('open')['interiorRevision']==1
  page.locator('[data-tab=settings]').click(); page.locator('#dragLook').check()
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click(); page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1')
  page.keyboard.press('e');assert snap()['engine']['door']==None
  move(2,46228);move(0,-96416)
  face_west()
  button.wait_for(state='visible'); assert button.is_enabled(), (snap()['feet'],snap()['engine']['doorEligibility'])
  page.screenshot(path=str(a.out/'authorized-open.png'))
  page.keyboard.press('e');page.wait_for_function('STRATA_S1_QA().engine.door?.nonce===1',timeout=25000)
  closed=snap();assert closed['engine']['doorVariant']==2 and leaf('closed')['interiorRevision']==closed['engine']['door']['revision']
  page.screenshot(path=str(a.out/'matched-closed.png'))
  page.keyboard.down('w')
  try:
   page.wait_for_function('STRATA_S1_QA().feet?.[0]<-96445',timeout=8000)
   page.wait_for_timeout(500);hit=snap();page.wait_for_timeout(550);still=snap()
  finally:page.keyboard.up('w')
  assert hit['feet'][0]==still['feet'][0] and still['tick']-hit['tick']>=25 and 24<=still['feet'][0]+96491.2<=37
  page.keyboard.press('e');assert snap()['engine']['door']['nonce']==1
  move(0,-96416);button.wait_for(state='visible');assert button.is_enabled()
  page.keyboard.press('e');page.wait_for_function('STRATA_S1_QA().engine.door?.nonce===2',timeout=25000)
  opened=snap();assert opened['engine']['doorVariant']==1 and leaf('open')['interiorRevision']==opened['engine']['door']['revision']
  move(0,-96545);move(2,46986);move(0,-97000)
  page.locator('#discover').wait_for(state='visible');kitchen=snap()
  page.keyboard.press('f');page.locator('#history').get_by_text('Домовая памятка',exact=True).wait_for()
  assert all(k['engine']['recoveries']=='0' for k in [closed,hit,still,opened,kitchen])
  assert not errors and not gone
  dump('route.json',{'browser':a.browser,'closed':closed,'hit':hit,'continuedContact':still,'opened':opened,'actualKitchen':kitchen})
  print('PASS ordinary shared browser E closes authenticated leaf, contact stops, E reopens and real player reaches kitchen',a.browser)
 finally:
  dump('errors.json',{'errors':errors,'responses':gone})
  if not (a.out/'route.json').exists():
   page.screenshot(path=str(a.out/'failure.png'))
   try:dump('failure-state.json',{**snap(),"userVisibleError":page.locator("#error").text_content()})
   except Exception:pass
  browser.close()
