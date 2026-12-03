"""Two real browser engines; physical WASD/mouse input only. Read-only inspection."""
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
import os,json,sys,math,threading,hashlib
from playwright.sync_api import sync_playwright
root,out=map(Path,sys.argv[1:3]);engine=sys.argv[3];out.mkdir(parents=True,exist_ok=True)
class Quiet(SimpleHTTPRequestHandler):
 def log_message(self,*a): pass
http=ThreadingHTTPServer(('127.0.0.1',0),partial(Quiet,directory=str(root)))
threading.Thread(target=http.serve_forever,daemon=True).start();url='http://127.0.0.1:%s/'%http.server_port
expected={'continue':(41,492,None,None),'freeze-annex':(33,396,'stage-one-rear-wall',479.3561),'retire':(107,1284,'closure-shut-forecourt-gate',490.2001)}
receipts={}
with sync_playwright() as pw:
 br=(pw.chromium.launch(executable_path=os.getenv('CHROMIUM'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) if engine=='chromium' else pw.firefox.launch(executable_path=os.getenv('FIREFOX'),headless=not bool(os.getenv('DISPLAY')),firefox_user_prefs={'webgl.force-enabled':True,'gfx.webrender.software':True,'webgl.disable-fail-if-major-performance-caveat':True}))
 p=br.new_page(viewport={'width':1050,'height':750},device_scale_factor=1)
 errors=[];p.on('pageerror',lambda e: errors.append(str(e)))
 def begin(policy):
  p.goto(url+'?policy='+policy+'&inspect=1')
  p.wait_for_function("document.querySelector('#error').textContent||window.ELG1_OBSERVE?.().frames>1",timeout=60000)
  msg=p.locator('#error').inner_text();assert not msg,msg
  return observe()
 def observe(coverage=False):return p.evaluate('(c)=>ELG1_OBSERVE(c)',coverage)
 def wait(expr,t=45000):p.wait_for_function("()=>("+expr+") || document.querySelector('#error').textContent",timeout=t,polling=100)
 def snap(label):
  f=out/(label+'.png');p.locator('canvas').screenshot(path=str(f));return hashlib.sha256(f.read_bytes()).hexdigest()
 def to(key,axis,value,dec=False):
  p.keyboard.down(key)
  try:wait('ELG1_OBSERVE().feet[%d] %s %f'%(axis,'<=' if dec else '>=',value))
  finally:p.keyboard.up(key)
  assert not p.locator('#error').inner_text()
 def aim(yaw,pitch):
  box=p.locator('canvas').bounding_box();cx=box['x']+box['width']*.50;cy=box['y']+box['height']*.50
  for _ in range(10):
   v=observe()['view'];dyaw=(yaw-v['yaw']+math.pi)%(2*math.pi)-math.pi;dpitch=pitch-v['pitch']
   if abs(dyaw)<.009 and abs(dpitch)<.009:return
   dx=max(-290,min(290,round(dyaw/.0028)));dy=max(-145,min(145,round(-dpitch/.0028)))
   p.mouse.move(cx,cy);p.mouse.down();p.mouse.move(cx+dx,cy+dy,steps=4);p.mouse.up();p.wait_for_timeout(100)
  raise AssertionError(('aim',v,yaw,pitch))
 for policy,(b,tr,role,x) in expected.items():
  initial=begin(policy);assert initial['recoveries']==0 and initial['initial'][0]==500 and abs(initial['feet'][0]-500)<.06,initial
  assert initial['gpu']['triangles']==tr+400 and initial['bodyCount']==b and initial['bodyTriangles']==tr
  print(engine,policy,'entered',flush=True)
  pic0=snap(policy+'-road')
  p.keyboard.down('w')
  try:
   if x is None:wait('ELG1_OBSERVE().feet[0] <= 475.96')
   else:wait('ELG1_OBSERVE().stopped>=35')
   stop=observe(True)
  finally:p.keyboard.up('w')
  assert stop['recoveries']==0 and stop['grounded']==1 and stop['material']==2 and stop['maxXzStep']<.065 and stop['maxYStep']<.321,stop
  if x:
   expected_id={'freeze-annex':'4fd0cf09c88a303e71da0cc26014a0728cbef4b26fed36d56f2f3ae657f5de82','retire':'aa50a696f725e3284dd15ac5514ad33550a9fcd91a019d570acda76241aae78a'}[policy]
   assert abs(stop['feet'][0]-x)<.001 and stop['gpu']['role']==role and stop['gpu']['center']==expected_id and stop['stopped']>=35,(policy,stop)
  else:assert 474.74<stop['feet'][0]<=475.96,stop
  pic1=snap(policy+'-endpoint')
  to('s',0,stop['feet'][0]+1.5);back=observe()
  assert back['recoveries']==0
  receipts[policy]={'initial':initial,'terminalWhileW':stop,'afterReverse':back,'roadImage':pic0,'endpointImage':pic1}
  (out/'partial.json').write_text(json.dumps(receipts,indent=2));print(engine,policy,'route pass',round(stop['travel'],3),flush=True)
  if policy in ('continue','freeze-annex'):
   # Independently walk around the outside to see whether the annex is enclosed.
   begin(policy);to('a',2,297.0);to('w',0,468.0,True);to('d',2,294.5,True)
   pp=observe()['feet'];tar=[476.8,748.06,290.5]
   yaw=math.atan2(tar[0]-pp[0],-(tar[2]-pp[2]));pitch=math.atan2(tar[1]-(pp[1]+1.60),math.hypot(tar[0]-pp[0],tar[2]-pp[2]));aim(yaw,pitch)
   exterior=observe(True);counts=exterior['gpu']['coverage'];image=snap(policy+'-rear')
   print(engine,policy,'rear coverage',counts,flush=True)
   if policy=='freeze-annex':assert counts.get('stage-two-bearing-floor-slab',0)>100 and counts.get('stage-two-rear-wall',0)==0,exterior
   else:assert counts.get('stage-two-rear-wall',0)>100 and counts.get('stage-two-roof',0)>0,exterior
   assert exterior['recoveries']==0;receipts[policy].update(exterior=exterior,rearImage=image)
  (out/'partial.json').write_text(json.dumps(receipts,indent=2))
 assert not errors,errors
 record={'engine':engine,'browserVersion':br.version,'method':'real keydown/keyup and pointer drag; read-only observer, readPixels + GPU buffer readback, root route unchanged','states':receipts}
 (out/'receipt.json').write_text(json.dumps(record,indent=2)+'\n');br.close()
http.shutdown()
