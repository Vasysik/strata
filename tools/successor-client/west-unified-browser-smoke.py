"""Ordinary WASD/E from the west street, via continuous source ground to cellar and back."""
import argparse,collections,hashlib,json,math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
DOOR='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675'
CUT='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9'
OLD_TILE='3ec1ada9ddba26a28d8d2799131fc21f4364e3386d9bb6ee0cf2ab254e6c01ae'
P=argparse.ArgumentParser(description=__doc__)
P.add_argument('url');P.add_argument('out',type=Path);P.add_argument('route',type=Path)
P.add_argument('--browser',choices=('chromium','firefox'),required=True);P.add_argument('--require-paving',action='store_true')
a=P.parse_args();assert urlsplit(a.url).hostname in ('127.0.0.1','localhost')
a.out.mkdir(parents=True,exist_ok=True)
path=a.route.read_bytes()
assert hashlib.sha256(path).hexdigest()=='428702e5ea3bbac251a788a5f518531d17231d06549451cd7f46a5da42ffffdc'
way=[v[:2] for v in json.loads(path)['retained_C1_center_witness_xzy_cm']]
def dump(n,x):(a.out/n).write_text(json.dumps(x,ensure_ascii=False,indent=2))
def pct(v,p):
 v=sorted(v);return round(v[min(len(v)-1,int(math.ceil(p*len(v)))-1)],3)
with sync_playwright() as pw:
 opts=({'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium'
       else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}})
 browser=getattr(pw,a.browser).launch(**opts);page=browser.new_page(viewport={'width':1280,'height':800})
 errors=[];http=[];requests=[];paving=[]
 page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda h:http.append([h.status,h.url]) if h.status>=400 else None)
 page.on('request',lambda h:requests.append(h.url))
 snap=lambda:page.evaluate('STRATA_S1_QA()')
 stream=lambda:page.evaluate('STRATA_S1_STREAM()')
 mark=lambda n:page.evaluate('(n)=>window.AGW_MEASURE.phase=n',n)
 def orient(yaw):
  canvas=page.locator('canvas').first.bounding_box();x=canvas['x']+canvas['width']*.53;y=canvas['y']+canvas['height']*.45
  for _ in range(6):
   d=(yaw-snap()['view']['yaw']+math.pi)%(2*math.pi)-math.pi
   if abs(d)<.002:return
   off=max(-310,min(310,round(d/.0028)))
   page.mouse.move(x,y);page.mouse.down()
   try:page.mouse.move(x+off,y,steps=4)
   finally:page.mouse.up()
   page.wait_for_timeout(55)
  assert abs((yaw-snap()['view']['yaw']+math.pi)%(2*math.pi)-math.pi)<.005
 def do_keys(keys,when=None,ms=None):
  for k in keys:page.keyboard.down(k)
  try:
   if when:page.wait_for_function(when,polling='raf',timeout=38000)
   else:page.wait_for_timeout(ms)
  finally:
   for k in reversed(keys):page.keyboard.up(k)
  page.wait_for_timeout(32)
 def move(axis,target,tol=8):
  for _ in range(30):
   cur=snap()['feet'][axis]
   if abs(cur-target)<=tol:return
   plus=target>cur;k=(('w' if plus else 's') if axis==0 else ('d' if plus else 'a'))
   pred='>=' if plus else '<='
   if abs(cur-target)<40:do_keys(k,ms=24)
   else:do_keys(k,f'STRATA_S1_QA().feet?.[{axis}]{pred}{target+(-5 if plus else 5)}')
  raise AssertionError((axis,target,snap()['feet']))
 def go(x,z):
  p=snap()['feet'];dx=x-p[0];dz=z-p[2]
  if abs(dx)>80 and abs(dz)>80 and abs(abs(dx)-abs(dz))<50:
   keys=('w' if dx>0 else 's')+('d' if dz>0 else 'a');sign='>=' if dx>0 else '<='
   do_keys(keys,f'STRATA_S1_QA().feet?.[0]{sign}{x+(-8 if dx>0 else 8)}')
   move(0,x);move(2,z)
  elif abs(dx)>=abs(dz):move(2,z);move(0,x)
  else:move(0,x);move(2,z)
  for _ in range(3):
   s=snap()
   if math.hypot(s['feet'][0]-x,s['feet'][2]-z)<=14:break
   # Physics naturally drifts across sloped triangles. Correct with the same real keyboard,
   # not a wider tolerance, new witness, or pose injection.
   move(0,x);move(2,z)
  s=snap()
  assert s['engine']['recoveries']=='0' and math.hypot(s['feet'][0]-x,s['feet'][2]-z)<=14,(x,z,s['feet'])
  return s
 def audit(w,name):
  v=page.evaluate('STRATA_S1_GPU_AUDIT()')
  assert len(v['sourceCatalog']['rawHashes'])=={-11:23,-10:19,-9:8}[w]
  assert len(v['sourceCatalog']['tileHashes'])=={-11:4,-10:3,-9:5}[w]
  cut=[r for r in v['batches'] if r['kind']=='hillside-cut']
  if w==-9:
   assert len(cut)==1 and cut[0]['sourceHash']==CUT and cut[0]['count']==816
   assert all(r['sourceHash']!=OLD_TILE for r in v['batches'])
  else:assert not cut
  n=sum(r['count']//3 for r in v['batches'] if r['kind']=='road');paving.append(n)
  if a.require_paving:
   roads=[r for r in v['batches'] if r['kind']=='road']
   north=[r for r in roads if r['sourceHash']=='f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf']
   old=[r for r in roads if r['sourceHash']=='dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c']
   assert sum(r['count']//3 for r in north)=={-11:62,-10:46,-9:89}[w]
   assert sum(r['count']//3 for r in old)=={-11:153,-10:143,-9:143}[w]
   assert len(north)+len(old)==len(roads)
   assert sum(r['count']//3 for r in north if r['terrainHash']==CUT)==(43 if w==-9 else 0)
  dump(name+'-gpu.json',v)
  return v
 try:
  page.goto(a.url+'?world=dev-successor&qa=1')
  page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
  assert snap()['ready'],page.locator('#error').text_content()
  firstAudit=audit(-11,'west')
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check()
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1 && STRATA_S1_QA().feet')
  page.evaluate("""() => {
   const out={phase:'street-start',rows:[]}; window.AGW_MEASURE=out;let last=0;
   function frame(t){if(last&&out.rows.length<70000)out.rows.push([out.phase,t-last]);last=t;requestAnimationFrame(frame)}requestAnimationFrame(frame)
  }""")
  begin=snap()
  assert begin['engine']['windowWest']==-11 and begin['engine']['historicalLatch']==1
  move(0,-99120,5);move(2,51341,5)
  p=snap()['feet'];orient(math.atan2(-99113.84-p[0],-(51198-p[2])))
  page.locator('#physical-door').wait_for(state='visible')
  assert page.locator('#physical-door').is_enabled(),snap()['feet']
  page.keyboard.press('e')
  page.wait_for_function("STRATA_S1_QA().engine.doorNonce===1||document.querySelector('#error').textContent",timeout=25000)
  closed=snap();assert closed['engine']['historicalLatch']==2 and closed['engine']['doorTag']==2,page.locator('#error').text_content()
  orient(math.pi/2);move(2,51249,6)
  mark('cold-outbound')
  out=[]
  for x,z in way:
   v=go(x,z);out.append(v)
   if x==-97500 and z==59900:
    assert v['engine']['windowWest']==-10
    audit(-10,'middle')
    page.screenshot(path=str(a.out/'street-middle.png'))
    orient(.54);page.wait_for_timeout(110);page.screenshot(path=str(a.out/'district-inward-east.png'))
    orient(-.45);page.wait_for_timeout(110);page.screenshot(path=str(a.out/'district-inward-west.png'))
    orient(math.pi/2)
  east=out[-1];assert east['engine']['windowWest']==-9 and east['engine']['doorNonce']==1 and east['engine']['historicalLatch']==2 and east['engine']['cutActive']
  audit(-9,'east')
  mark('cellar-route')
  move(0,-88725);foyer=snap();assert abs(foyer['feet'][1]-76800)<=8
  move(0,-89445);cellar=snap()
  assert cellar['feet'][1]<=76550 and cellar['engine']['supportMaterial']==2 and cellar['engine']['cutPrisms']==94
  page.screenshot(path=str(a.out/'cellar.png'))
  move(0,-87500);backOnStreet=snap();assert backOnStreet['engine']['supportMaterial']==1
  mark('return-streaming')
  back=[]
  for x,z in way[-2::-1]:back.append(go(x,z))
  home=snap();assert home['engine']['windowWest']==-11 and home['engine']['historicalLatch']==2 and home['engine']['doorNonce']==1 and home['engine']['doorTag']==2
  remount=audit(-11,'west-remount')
  old=[b for b in remount['batches'] if b.get('doorId')==DOOR]
  assert len(old)==1 and old[0]['doorState']=='closed'
  mark('returned-door')
  move(0,-99120,6)
  page.keyboard.down('w')
  try:
   page.wait_for_function('STRATA_S1_QA().feet?.[0]>-99105',timeout=8000)
   page.wait_for_timeout(500);first=snap();page.wait_for_timeout(550);blocked=snap()
  finally:page.keyboard.up('w')
  assert abs(first['feet'][0]-blocked['feet'][0])<=1 and blocked['tick']-first['tick']>=24
  assert 26<=-99064.84-blocked['feet'][0]<=34 and blocked['engine']['recoveries']=='0'
  sw=stream()
  assert [(t['from'],t['to']) for t in sw['transfers']]==[(-11,-10),(-10,-9),(-9,-10),(-10,-11)]
  assert all(t['exactPose'] and t['poseBefore']==t['poseAfter'] and t['latches']==[1,2,1,2] for t in sw['transfers'])
  grouped=collections.defaultdict(list)
  for phase,ms in page.evaluate('AGW_MEASURE.rows'):grouped[phase].append(ms)
  stats={n:{'samples':len(ms),'p50Ms':pct(ms,.5),'p95Ms':pct(ms,.95),'maxMs':round(max(ms),3)} for n,ms in grouped.items()}
  assert stats['cold-outbound']['samples']>=100 and stats['return-streaming']['samples']>=100
  dump('frame-timing.json',{'rAF':stats,'coldForward':sw['transfers'][:2],'warmReverse':sw['transfers'][2:]})
  assert not errors and not http and all(u.startswith(a.url) or u.startswith('blob:') for u in requests)
  dump('route.json',{'browser':a.browser,'begin':begin,'closed':closed,'out':out,'foyer':foyer,'cellar':cellar,'backOnStreet':backOnStreet,
   'back':back,'blocked':blocked,'transfers':sw,'pavingFacesByAudit':paving,'continuousSinglePage':True})
  print('PASS one shared S1 keyboard player: cold windows, original cut, cellar and return with exact historic latch',a.browser)
 finally:
  dump('requests.json',requests);dump('errors.json',{'http':http,'page':errors})
  if not (a.out/'route.json').exists():
   page.screenshot(path=str(a.out/'failed.png'))
   try:dump('failed.json',{**snap(),'error':page.locator('#error').text_content(),'stream':stream()})
   except Exception:pass
  browser.close()
