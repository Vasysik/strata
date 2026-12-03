"""Actual ordinary player route across all four authentic AGW2 working sets."""
import os
import argparse,collections,hashlib,json,math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
P=argparse.ArgumentParser(description=__doc__)
P.add_argument('url');P.add_argument('out',type=Path);P.add_argument('route',type=Path);P.add_argument('connector',type=Path)
for n in ('b481','h736','lower'):P.add_argument(n,type=Path)
P.add_argument('--browser',choices=('chromium','firefox'),required=True)
a=P.parse_args();assert urlsplit(a.url).hostname in ('127.0.0.1','localhost');a.out.mkdir(parents=True,exist_ok=True)
def exact(p,h):
 b=p.read_bytes();assert hashlib.sha256(b).hexdigest()==h,(p,hashlib.sha256(b).hexdigest())
 return json.loads(b)
connector=exact(a.connector,'deb92bef0c3562886fd14aba21af3453e0f1e7ab6de2b16a5671fc82ea593225')
route=exact(a.route,'428702e5ea3bbac251a788a5f518531d17231d06549451cd7f46a5da42ffffdc')
left=exact(a.b481,'6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402')
right=exact(a.h736,'9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89')
level=exact(a.lower,'0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b')
DOOR='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675'
CUT='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9'
OLD='3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae'
def dump(n,x):(a.out/(n+'.json')).write_text(json.dumps(x,ensure_ascii=False,indent=2))
"""Same in-game frame, exact same GL draw, except added opaque ranges."""
import base64,io
from PIL import Image,ImageChops
def change(page,root,name,snapshot):
 s=snapshot();assert s['engine']['grounded'] and s['engine']['recoveries']=='0'
 page.evaluate('() => {window.__STRATA_FINISH_PAIR__=null;window.__STRATA_COMPARE_FRAME__=true;}')
 page.wait_for_function('!!window.__STRATA_FINISH_PAIR__',timeout=14000)
 pair=page.evaluate('window.__STRATA_FINISH_PAIR__');im=[]
 for k in ('before','after'):
  url=pair.pop(k);assert url.startswith('data:image/png;base64,')
  b=base64.b64decode(url.split(',',1)[1],validate=True)
  (root/(name+'-'+k+'.png')).write_bytes(b);im.append(Image.open(io.BytesIO(b)).convert('RGB'))
 a,b=im;pixels=sum(max(c)>12 for c in ImageChops.difference(a,b).getdata())
 assert pixels>200 and 0<pair['afterRanges']-pair['beforeRanges']<=2,(name,pixels,pair)
 return {'exactCamera':pair,'changedPixels':pixels,'width':a.width,'height':a.height,'sameFrame':True,'physicsPacketRebuild':False}

with sync_playwright() as pw:
 opts=({'args':['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium'
       else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}})
 exe=os.environ.get(a.browser.upper());opts.update({"executable_path":exe} if exe else {});browser=getattr(pw,a.browser).launch(**opts); page=browser.new_page(viewport={'width':1280,'height':800})
 errors=[];http=[];steps=[];phase='boot';audits={};visits=[]
 page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda r:http.append([r.status,r.url]) if r.status>=400 else None)
 snap=lambda:page.evaluate('STRATA_S1_QA()')
 stream=lambda:page.evaluate('STRATA_S1_STREAM()')
 def mark(n):
  global phase
  phase=n;page.evaluate('(x)=>window.AGW2perf.phase=x',n)
 def shot(n):page.screenshot(path=str(a.out/(n+'.png')))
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
    steps.append({'phase':phase,'expect':[x,z],'actual':p['feet'],'window':p['engine']['windowWest'],'tick':p['tick']})
    return p
   orient(math.atan2(dx,-dz))
   behind=(dx*x+dz*z)-(max(3,tol*.45)*l)
   page.keyboard.down('w')
   try:
    if l<21:page.wait_for_timeout(35)
    else:page.wait_for_function('(s)=>{const q=STRATA_S1_QA();return !!document.querySelector('#error').textContent||q.feet[0]*s[0]+q.feet[2]*s[1]>=s[2]}',arg=[dx,dz,behind],polling='raf',timeout=38000)
   finally:page.keyboard.up('w')
   page.wait_for_timeout(35)
  raise AssertionError((phase,(x,z),snap()['feet'],stream()))
 def audit(n,expected):
  v=page.evaluate('STRATA_S1_GPU_AUDIT()')
  s=snap();w=s['engine']['windowWest']; assert w==expected,(n,w,expected)
  assert len(v['sourceCatalog']['rawHashes'])=={-12:15,-11:13,-10:15,-9:8}[w]
  assert len(v['sourceCatalog']['tileHashes'])=={-12:3,-11:4,-10:3,-9:5}[w]
  assert stream()['effectivePrisms']=={-12:2614,-11:1496,-10:3113,-9:820}[w] and stream()['effectivePrisms']<3600
  cuts=[b for b in v['batches'] if b['kind']=='hillside-cut']
  if w==-9:assert len(cuts)==1 and cuts[0]['count']==816 and cuts[0]['sourceHash']==CUT and all(x['sourceHash']!=OLD for x in v['batches'])
  else:assert not cuts
  assert any(b['kind']=='road' for b in v['batches'])
  eligible=[b for b in v['batches'] if b['kind'] in ('agw2-exterior-finish','agw2-interior-finish')]
  assert len(eligible)==({-12:2,-11:2,-10:2,-9:0}[w]),(w,[(b['kind'],b['sourceHash']) for b in eligible])
  assert len(v['batches'])=={-12:55,-11:42,-10:132,-9:19}[w],(w,len(v['batches']))
  dump(n+'-gpu',v);audits[n]=w
  return v
 def house(key,obj,window,field,prisms):
  mark(key+'-inside')
  roi=[*obj['street_route'],*obj['stair_paths'][0][1:],*obj['apartment_routes'][1]['01-kitchen'][1:]]
  for x,z,y,role in roi:
   s=go(x/1e6,z/1e6,9)
   assert abs(s['feet'][1]-y)<34,(key,role,s['feet'],y)
  s=snap();assert s['engine']['windowWest']==window and s['engine'][field]==prisms and s['engine']['supportMaterial']==2
  assert abs(s['feet'][1]-roi[-1][2])<7
  visits.append({'house':key,'feet':s['feet'],'tick':s['tick'],'samples':len(roi),'witnesses':len(steps)})
  k=obj['apartment_routes'][1]['01-kitchen'][-1]
  dump(key+'-exact',change(page,a.out,key+'-kitchen',snap))
  shot(key+'-upper-kitchen')
  for x,z,y,role in roi[-2::-1]:go(x/1e6,z/1e6,9)
 def leg(i):
  f=connector['authored_fragments_in_visit_order'][i];mark(f['from']+'-to-'+f['to'])
  for x,z,y in f['exact_c1_ground_waypoints_xzy_cm']:go(x,z)
 try:
  page.add_init_script("""(() => {const t=window.AGW2gl={readPixels:0,getBufferSubData:0,texImage2D:0};
   for(const k of Object.keys(t)){const p=WebGL2RenderingContext.prototype,old=p[k];p[k]=function(...a){t[k]++;return old.apply(this,a);};}
  })()""")
  page.goto(a.url+'?world=dev-successor&qa=1')
  page.wait_for_function("STRATA_S1_QA().ready||!!document.querySelector('#error').textContent",timeout=120000)
  assert snap()['ready'],page.locator('#error').text_content();audit('west-start',-11)
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check()
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().feet && STRATA_S1_QA().engine.frames>3')
  page.evaluate("""() => {const s={phase:'begin',rows:[]};window.AGW2perf=s;let last=0;const f=t=>{if(last&&s.rows.length<170000)s.rows.push([s.phase,t-last]);last=t;requestAnimationFrame(f)};requestAnimationFrame(f)}""")
  start=snap();mark('08da-approach-neutral-regression')
  gl=page.evaluate('({...window.AGW2gl})')
  for i in range(3):
   go(-99140,51249,8);go(-99067,51249,8);page.wait_for_timeout(190)
  approach_end=page.evaluate('({...window.AGW2gl})')
  assert approach_end==gl and not stream()['transfers'] and stream()['requested'] is None and stream()['prepared'] is None,(gl,approach_end,stream())
  dump('08da-approach-regression',{'ordinaryStops':3,'noNeighborGLChurn':True,'oldPoseRetainedDuringStops':True,'callsDuring':{k:approach_end[k]-gl[k] for k in gl}})
  mark('start-exterior-close')
  go(-99120,51249,8);go(-99120,51341,5);feet=snap()['feet'];orient(math.atan2(-99113.84-feet[0],-(51198-feet[2])))
  page.locator('#physical-door').wait_for(state='visible');assert page.locator('#physical-door').is_enabled()
  page.keyboard.press('e');page.wait_for_function("STRATA_S1_QA().engine.doorNonce===1||document.querySelector('#error').textContent",timeout=25000)
  assert snap()['engine']['historicalLatch']==2
  go(-99120,51249,9)
  leg(0);audit('b481',-12);shot('b481-authored-street');house('b481',left,-12,'b481Prisms',457)
  leg(1);audit('736c',-10);shot('736c-authored-street');house('736c',right,-10,'h736Prisms',480)
  leg(2);audit('hillside',-9);mark('hcl-cellar')
  for x,z,y in level['route_xzy_cm']:go(x,z,9)
  cellar=snap();assert cellar['feet'][1]<76600 and cellar['engine']['cutPrisms']==94 and cellar['engine']['supportMaterial']==2
  shot('hillside-cellar')
  for x,z,y in level['route_xzy_cm'][-2::-1]:go(x,z,9)
  mark('retained-north-return')
  for x,z,y in route['retained_C1_center_witness_xzy_cm'][-2::-1]:go(x,z)
  g=audit('remounted-08da',-11)
  assert next(b for b in g['batches'] if b.get('doorId')==DOOR)['doorState']=='closed'
  go(-99120,51249,8);orient(math.pi/2);page.keyboard.down('w')
  try:
   page.wait_for_function("STRATA_S1_QA().feet[0]>-99106",timeout=15000)
   page.wait_for_timeout(500);old=snap();page.wait_for_timeout(500);end=snap()
  finally:page.keyboard.up('w')
  assert abs(old['feet'][0]-end['feet'][0])<=1 and abs(end['feet'][0]+99095)<=2 and end['engine']['recoveries']=='0'
  moves=stream()['transfers'];assert [(r['from'],r['to']) for r in moves]==[(-11,-12),(-12,-11),(-11,-10),(-10,-11),(-11,-10),(-10,-9),(-9,-10),(-10,-11)]
  assert all(r['exactPose'] and r['poseBefore']==r['poseAfter'] and r['latches']==[1,2,1,2] for r in moves)
  assert not errors and not http
  dump('route',{'phase':phase,'start':start,'visits':visits,'cellar':cellar,'end':end,'moves':moves,'pavedAudits':audits,'exactTravelOneAvatar':True})
  print('PASS same actual S1 actor walked both source homes, retained basement and latched original exterior after eight exact window transfers',a.browser)
 except:
  dump('failure',{'phase':phase,'latest':snap(),'steps':steps[-32:],'stream':stream()});shot('failed');raise
 finally:
  try:dump('frames',page.evaluate('window.AGW2perf.rows'))
  except:pass
  dump('steps',steps);dump('io',{'JS':errors,'HTTP':http});browser.close()
