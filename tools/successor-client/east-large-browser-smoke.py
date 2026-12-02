"""Ordinary S1 keyboard movement and WebGL readback for actual fixed ELV2 building."""
import argparse,json,math
from pathlib import Path
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('url');p.add_argument('native',type=Path);p.add_argument('out',type=Path);p.add_argument('--browser',choices=['chromium','firefox'],required=True);a=p.parse_args()
a.out.mkdir(exist_ok=True,parents=True)
expected=json.loads(a.native.read_text())
assert expected['status']=='PASS'
def dump(k,v):(a.out/(k+'.json')).write_text(json.dumps(v,ensure_ascii=False,indent=2))
with sync_playwright() as t:
 b=getattr(t,a.browser).launch(**({'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}} if a.browser=='firefox' else {'args':['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']}))
 def start(name,entry,variant,wactive,eactive):
  page=b.new_page(viewport={'width':1536,'height':800},device_scale_factor=1)
  errors=[];requests=[]
  page.on('pageerror',lambda err:errors.append(str(err)))
  page.on('response',lambda r:requests.append([r.status,r.url]))
  snap=lambda:page.evaluate('STRATA_S1_QA()')
  def drive(axis,target,tol=7):
   for _ in range(28):
    cur=snap()['feet'][axis];dif=target-cur
    if abs(dif)<=tol:return
    key=(('a' if dif>0 else 'd') if axis==0 else ('w' if dif>0 else 's'))
    page.keyboard.down(key)
    try:
     if abs(dif)<18:page.wait_for_timeout(23)
     else:
      c='>=' if dif>0 else '<='
      page.wait_for_function(f'STRATA_S1_QA().feet[{axis}]{c}{target+(-4 if dif>0 else 4)}',polling='raf',timeout=14500)
    finally:page.keyboard.up(key)
    page.wait_for_timeout(30)
   raise AssertionError((axis,target,snap()['feet']))
  def goto(x,z):
   for _ in range(6):
    q=snap()['feet']
    if math.hypot(x-q[0],z-q[2])<=11:return
    idx=0 if abs(x-q[0])>=abs(z-q[2]) else 2
    drive(idx,x if idx==0 else z)
   raise AssertionError((x,z,snap()['feet']))
  def screenshot(tag):page.screenshot(path=str(a.out/(tag+'.png')))
  try:
   page.goto(a.url+f'?world=dev-successor&qa=1&eastEntry={entry}&eastVariant={variant}')
   page.wait_for_function("STRATA_S1_QA().ready||!!document.querySelector('#error').textContent",timeout=120000)
   assert snap()['ready'],page.locator('#error').text_content()
   audit=page.evaluate('STRATA_S1_GPU_AUDIT()')
   leaves=[x for x in audit['batches'] if x['kind']=='successor-interior-leaf']
   assert len(leaves)==142 and sum(q['count'] for q in audit['batches'] if q['kind'] in ('successor-interior-static','successor-interior-leaf','successor-exterior'))==47052
   for i,target in enumerate([wactive,eactive]):
    leaf=next(x for x in leaves if x['doorId']==expected['actual_sections'][i]['door_id'])
    assert leaf['doorState']==target
   dump(name+'-gpu',audit)
   page.locator('[data-tab=settings]').click();page.locator('#dragLook').check();page.locator('#quality').select_option("640")
   assert page.locator('#fov').is_disabled();page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
   page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().feet && STRATA_S1_QA().engine.frames>5')
   yield page,snap,goto,screenshot,requests,errors
  finally:
   dump(name+'-browser',{'requests':requests,'errors':errors})
   page.close()
 def run(name,entry,variant,core,across=False):
  w,e=('closed' if variant=='west-closed' else 'open','closed' if variant=='east-closed' else 'open')
  gen=start(name,entry,variant,w,e)
  page,snap,goto,shot,req,errs=next(gen)
  def tilt(d):
   b=page.locator('canvas').bounding_box();c,d0=b['width']/2,b['height']/2
   page.mouse.move(c,d0);page.mouse.down()
   try:page.mouse.move(c,d0+d,steps=5)
   finally:page.mouse.up()
   page.wait_for_timeout(200)
  try:
   initial=snap();assert initial['engine']['eastPrisms']==1307 and initial['engine']['entry']==(entry=='east')
   if across:
    goto(58200,32520);tilt(-98);shot('actual-wide-two-entry-front');tilt(98)
    goto(58200,32905);goto(59075,32905)
    acrossPose=snap();assert acrossPose['engine']['entry']==0 and acrossPose['feet'][0]-initial['feet'][0]>1740 and acrossPose['engine']['supportMaterial']==1
   else:acrossPose=None
   src=expected['actual_sections'][core]
   if variant=='open':
    targets=[q for i,q in enumerate(src['open']['reached'][23:],23) if not q['role'].startswith('stair-flight')]
    for q in targets:
     x,y,z=[round(c*100) for c in q['expected']]
     goto(x,z);ss=snap()
     assert abs(ss['feet'][1]-y)<25,(q['role'],q['expected'],ss['feet'])
     if q['role']=='next-common-landing' and 'stairs' not in locals():
      shot(name+'-stairs');stairs=True
    final=snap();shot(name+'-room')
    assert abs(final['feet'][1]-75294)<=6 and final['engine']['supportMaterial']==2
   else:
    tx=57325 if core==0 else 59075
    goto(tx,33510)
    page.keyboard.down('w')
    try:
     page.wait_for_function('STRATA_S1_QA().feet[2]>33540',timeout=7000)
     page.wait_for_timeout(500);one=snap();page.wait_for_timeout(600);final=snap()
    finally:page.keyboard.up('w')
    assert abs(one['feet'][2]-final['feet'][2])<=1 and abs(final['feet'][2]-33578)<=3
    shot(name+'-physical-contact')
   assert final['engine']['recoveries']=='0' and not errs and not [x for x in req if x[0]>=400],(final,req,errs)
   dump(name+'-route',{'actual':final,'start':initial,'crossedSameNativeStreet':acrossPose,'variant':variant})
  except:
   dump(name+'-failed',snap());shot(name+'-failed');raise
  finally:gen.close()
 run('west-open','west','open',0)
 run('same-page-west-to-east','west','open',1,True)
 run('west-fixed-denial','west','west-closed',0)
 run('east-fixed-denial','east','east-closed',1)
 b.close()
 print('PASS real ELV2 browser stairs, same-body native street connection, two distinct fixed selected leaf controls',a.browser)
