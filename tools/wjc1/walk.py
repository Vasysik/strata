"""Player input + read-only witnesses. No game state setters, test warp, alternate start, forced region, or injected clock."""
import argparse,json,math,os,sys
from pathlib import Path
from playwright.sync_api import sync_playwright
browsername,url,dest,mode=sys.argv[1:];dest=Path(dest);dest.mkdir(exist_ok=True,parents=True);steps=[];phase='approach';errors=[];http=[]
def dump(n,o):(dest/(n+'.json')).write_text(json.dumps(o,indent=2,ensure_ascii=False))
with sync_playwright() as pw:
 opts=({'args':['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if browsername=='chromium' else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True,'gfx.webrender.software':True,'webgl.disable-fail-if-major-performance-caveat':True}})
 exe=os.getenv(browsername.upper());opts.update({'executable_path':exe} if exe else {})
 br=getattr(pw,browsername).launch(**opts);page=br.new_page(viewport={'width':1024,'height':640})
 page.on('pageerror',lambda e: errors.append(str(e)));page.on('response',lambda r:http.append([r.status,r.url]) if r.status>=400 else None)
 snap=lambda:page.evaluate('STRATA_S1_QA()');stream=lambda:page.evaluate('STRATA_S1_STREAM()')
 def orient(x):
  c=page.locator('canvas').bounding_box();cx=c['width']*.53;cy=c['height']*.45
  for _ in range(7):
   d=(x-snap()['view']['yaw']+math.pi)%(2*math.pi)-math.pi
   if abs(d)<.002:return
   dx=max(-305,min(305,round(d/.0028)))
   page.mouse.move(cx,cy);page.mouse.down()
   try:page.mouse.move(cx+dx,cy,steps=4)
   finally:page.mouse.up()
   page.wait_for_timeout(45)
  assert abs((x-snap()['view']['yaw']+math.pi)%(2*math.pi)-math.pi)<.006
 def go(x,z,tol=13):
  for _ in range(8):
   p=snap();px,_,pz=p['feet'];dx=x-px;dz=z-pz;l=math.hypot(dx,dz)
   if l<=tol:
    assert p['engine']['recoveries']=='0',(phase,p['feet'],p['engine']['recoveries'])
    if not p['engine']['grounded']:
     # Stair descent can reach X/Z for a witness one gravity tick before support.
     page.wait_for_function("STRATA_S1_QA().engine.grounded || !!document.querySelector('#error').textContent",polling='raf',timeout=3000)
     continue
    pass
    steps.append({'phase':phase,'expect':[x,z],'actual':p['feet'],'window':p['engine']['windowWest'],'tick':p['tick']})
    return p
   orient(math.atan2(dx,-dz))
   behind=(dx*x+dz*z)-(max(3,tol*.45)*l)
   page.keyboard.down('w')
   try:
    if l<21:page.wait_for_timeout(35)
    else:page.wait_for_function('(s)=>{const q=STRATA_S1_QA();return !!document.getElementById("error").textContent||q.feet[0]*s[0]+q.feet[2]*s[1]>=s[2]}',arg=[dx,dz,behind],polling='raf',timeout=64000)
   finally:page.keyboard.up('w')
   page.wait_for_timeout(35)
  raise AssertionError((phase,(x,z),snap()['feet'],stream()))

 try:
  page.goto(url+'?world=dev-successor&qa=1');page.wait_for_function("STRATA_S1_QA().ready || document.querySelector('#error').textContent",timeout=120000);assert snap()['ready'],page.locator('#error').text_content()
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check();page.locator('#settings-form button[type=submit],#settings-form button:not([type])').last.click();page.locator('#play').click();page.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().feet && STRATA_S1_QA().engine.frames>2")
  home=snap();assert home['engine']['windowWest']==-11;out={}
  for x,z in [(-99120,51249),(-99120,51341)]:go(x,z,8)
  f=snap()['feet'];orient(math.atan2(-99113.84-f[0],-(51198-f[2])))
  page.locator('#physical-door').wait_for(state='visible');page.keyboard.press('e');page.wait_for_function("STRATA_S1_QA().engine.doorNonce===1 || document.querySelector('#error').textContent",timeout=25000)
  for x,z in [(-99120,51249),(-100000,51249),(-100000,52500),(-102500,52500),(-105000,52500),(-107000,52500)]:
   go(x,z,14);print('walk',x,z,snap()['feet'],snap()['engine']['windowWest'],flush=True)
  prior=snap();assert prior['engine']['windowWest']==-12 and prior['engine']['doorNonce']==1
  if mode=='baseline':
   f=go(-109870,52500,15);assert f['engine']['windowWest']==-12 and f['feet'][0]<-109830;out['last']=f['feet']
  else:
   assert stream()['source']['regionalLoads']==0 and prior['engine']['exteriorSourceCells']==0
   for x in [-109200,-111000,-114500,-120000,-126000,-132000,-137800]:
    f=go(x,52500,19);assert (f['engine']['windowWest'],f['engine']['exteriorSourceCells'],f['engine']['exteriorSourceTriangles'])==(-13,6,1200);print('extension',x,f['feet'],flush=True)
    if x==-111000:out['firstExterior']=f
   distant=snap();out['westernFoot']=distant;g=page.evaluate('STRATA_S1_GPU_AUDIT()');extra=[v for v in g['batches'] if v['kind']=='frontier-natural'];assert len(extra)==6 and sum(v['count'] for v in extra)==3600 and len({v['sourceHash'] for v in extra})==6 and len(g['batches'])==61
   orient(math.pi/2);page.wait_for_timeout(300);page.screenshot(path=str(dest/'west-looking-home.png'));out['gpu']=g
   for x in [-132000,-126000,-120000,-114000,-110000,-109000,-107500,-105000,-102500,-100000]:go(x,52500,18)
   go(-100000,51249,12);go(-99120,51249,8)
   f=snap();s=stream();assert f['engine']['windowWest']==-11 and f['engine']['historicalLatch']==2 and f['engine']['doorNonce']==1 and f['engine']['recoveries']=='0' and s['source']['regionalLoads']==1
   assert [(t['from'],t['to']) for t in s['transfers']]==[(-11,-12),(-12,-13),(-13,-12),(-12,-11)] and all(t['poseAfter']==t['poseBefore'] and t['latches']==[1,2,1,2] for t in s['transfers'])
   out['stream']=s;out['end']=f
  assert not errors and not http,(errors,http);dump('result',{'mode':mode,'browser':br.version,'steps':steps,'out':out})
 except Exception:
  dump('failure',{'snap':page.evaluate('window.STRATA_S1_QA?.()'),'steps':steps,'errors':errors,'http':http,'stream':page.evaluate('window.STRATA_S1_STREAM?.()'),'error':page.locator('#error').text_content()});raise
 finally:br.close()
