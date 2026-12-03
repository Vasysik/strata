"""One real keyboard-only AGP1 round trip. QA endpoints are read-only."""
import hashlib,argparse,collections,io,json,math,os,sys
from pathlib import Path
from PIL import Image
from playwright.sync_api import sync_playwright
ap=argparse.ArgumentParser()
for n in ('url','out','fixture','tower','browser'):ap.add_argument(n)
a=ap.parse_args();out=Path(a.out);out.mkdir(exist_ok=True,parents=True)
assert hashlib.sha256(Path(a.fixture).read_bytes()).hexdigest()=='0a6c17d6c11f798e64e679905788f60664dc1db691cea8fcd518f0e1cc3803c7'
assert hashlib.sha256(Path(a.tower).read_bytes()).hexdigest()=='2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14'
fixture=json.loads(Path(a.fixture).read_bytes());tower=json.loads(Path(a.tower).read_bytes())
dump=lambda n,x:(out/(n+'.json')).write_text(json.dumps(x,ensure_ascii=False,indent=2))
steps=[];errors=[];http=[];frames={}
def pixels(b):
 im=Image.open(io.BytesIO(b)).convert('RGB').crop((100,120,1180,720))
 return sum(1 for r,g,b in im.getdata() if b-g>=9 and g-r>=18 and r<121 and 60<g<160 and b<188)
with sync_playwright() as pw:
 br=(pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) if a.browser=='chromium' else pw.firefox.launch(executable_path=os.environ.get('FIREFOX'),headless=False,firefox_user_prefs={'webgl.force-enabled':True,'gfx.webrender.software':True,'webgl.disable-fail-if-major-performance-caveat':True}))
 pg=br.new_page(viewport={'width':1280,'height':800});pg.on('pageerror',lambda e: errors.append(str(e)));pg.on('response',lambda r:http.append([r.status,r.url]) if r.status>=400 else None)
 snap=lambda:pg.evaluate('STRATA_S1_QA()'); stream=lambda:pg.evaluate('STRATA_S1_STREAM()')
 gpu=lambda:pg.evaluate('STRATA_S1_GPU_AUDIT()')
 def aim(yaw,pitch=0):
  c=pg.locator('canvas').bounding_box();cx=c['x']+c['width']*.52;cy=c['y']+c['height']*.45
  for i in range(10):
   v=snap()['view'];d=(yaw-v['yaw']+math.pi)%(2*math.pi)-math.pi;dy=pitch-v['pitch']
   if abs(d)<.005 and abs(dy)<.009:return
   pg.mouse.move(cx,cy);pg.mouse.down()
   try:pg.mouse.move(cx+max(-310,min(310,round(d/.0028))),cy+max(-180,min(180,round(-dy/.0028))),steps=2)
   finally:pg.mouse.up()
   pg.wait_for_timeout(40)
  raise AssertionError(('camera',yaw,snap()['view']))
 def go(x,z,tol=21):
  for i in range(18):
   p=snap();px,_,pz=p['feet'];dx=x-px;dz=z-pz;l=math.hypot(dx,dz)
   if l<=tol:
    assert p['engine']['recoveries']=='0' and not p.get('error')
    steps.append([x,z,p['feet'],p['engine']['windowWest'],p['tick'],p['engine']['supportMaterial']]);return p
   aim(math.atan2(dx,-dz))
   stop=(dx*x+dz*z)-min(tol*.5,max(4,l*.2))*l
   pg.keyboard.down('w')
   try:
    if l<28:pg.wait_for_timeout(23)
    else:pg.wait_for_function('(s)=>{const q=STRATA_S1_QA();return !!q.error||q.feet[0]*s[0]+q.feet[2]*s[1]>=s[2]}',arg=[dx,dz,stop],polling='raf',timeout=45000)
   finally:pg.keyboard.up('w')
   pg.wait_for_timeout(35)
  raise AssertionError(('unreached',x,z,tol,snap()['feet'],stream()))
 def photo(name,yaw,pitch):
  aim(yaw,pitch);pg.wait_for_timeout(240)
  st=snap();pg.screenshot(path=str(out/(name+'.png')))
  frames[name]={k:st.get(k) for k in ('feet','tick','view')};frames[name]['engine']={k:st['engine'].get(k) for k in ('windowWest','mixedRecords','standingFaces','doorNonce','heavyLatch','recoveries','gpuAuditRevision')}
 def assert_water(p,m):
  assert (p['engine']['mixedRecords'],p['engine']['standingFaces'],p['engine']['windowWest'])==((8,21,-8) if m else (0,0,-10))
 def audit(name):
  g=gpu();dump(name+'-gpu',g)
  assert len(g['sourceCatalog']['tileHashes'])==3 and len(g['sourceCatalog']['rawHashes'])==15
  assert sum(b['count'] for b in g['batches'] if b['kind']=='pond-natural')==4800
  assert sum(b['count'] for b in g['batches'] if b['kind']=='pond-water')==63
 try:
  pg.goto(a.url+'?world=dev-successor&qa=1');pg.wait_for_function('window.STRATA_S1_QA?.().ready||!!document.querySelector("#error").textContent',timeout=120000)
  assert snap()['ready'],pg.locator('#error').text_content()
  pg.locator('[data-tab=settings]').click();pg.locator('#dragLook').check();pg.locator('#quality').select_option('320');pg.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click();pg.locator('#play').click()
  pg.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().feet && STRATA_S1_QA().engine.frames>1')
  start=snap();assert_water(start,False)
  print('BOOT',a.browser,start['feet'],flush=True)
  full=tower['decision']['proposed_walk_waypoints_xz_numerator_y_cm'];stair=full[:next(i for i,p in enumerate(full) if p[3]=='ground-landing')+1]
  assert stair[-1][3]=='ground-landing' and all(v[0]==-96250000000 for v in stair)
  go(-96250,46228,10);go(-96416,46228,9);aim(-math.pi/2)
  pg.locator('#physical-door').wait_for(state='visible',timeout=4000);pg.keyboard.press('e');pg.wait_for_function('STRATA_S1_QA().engine.doorNonce===1 || STRATA_S1_QA().error',timeout=20000)
  closed=snap();assert closed['engine']['heavyLatch']==2 and closed['engine']['doorTag']==1
  print('CLOSED',closed['feet'],flush=True);go(-96250,46228,13);go(-96250,45000,18)
  for x,z,w in fixture['actual_proof_commands_from_tower_cm'][:-2]:
   p=go(x,z);print('OUT',x,z,p['feet'],p['engine']['windowWest'],flush=True)
   if (x,z)==(-97500,45000):photo('01-tower-and-neighborhood',2.62,.24)
   if (x,z)==(-100000,45000):photo('01b-wide-origin-streets',2.02,.105)
   if (x,z)==(-92500,47500):photo('01c-west-district-to-tower',-1.42,.09)
  # Normal player leaves diagonal onto a broad dry street, rather than needing
  # to target the 14 cm overlap. Cross toward the pond with W held from 3m out.
  go(-92500,40310,24);go(-91200,40300,24);pre=snap();go(-91200,39975,12);post=snap();assert_water(post,True);audit('first-mixed');print('CROSSED',post['feet'],flush=True)
  go(-90048,39970,6);go(-90048,39956,5);go(-90012,39954,5);go(-90000,39880,8)
  bank=go(-90000,31565,12);assert bank['engine']['supportMaterial']==3 and bank['engine']['grounded'];audit('bank')
  aim(math.pi,-.10);pg.wait_for_timeout(220);away=pixels(pg.screenshot(path=str(out/'away.png')))
  aim(0,-.166);pg.wait_for_timeout(220);wet=pixels(pg.screenshot(path=str(out/'pond-bank.png')));assert wet>=200 and wet>away*8+120,(wet,away)
  photo('02-bank-and-original-shore',.40,-.095);photo('03-same-bank-looking-back-to-city',2.99,-.025)
  print('BANK',bank['feet'],wet,away,flush=True)
  go(-90012,39954,7);go(-90048,39956,5);go(-91200,39976,11);go(-91200,40300,24);back=snap();assert_water(back,False)
  go(-92500,40310,24)
  for x,z,w in fixture['actual_proof_commands_return_cm'][1:]:
   p=go(x,z);print('RET',x,z,p['feet'],p['engine']['windowWest'],flush=True)
  end=snap();assert end['engine']['heavyLatch']==2 and end['engine']['doorNonce']==1
  transfers=stream()['transfers'];assert len(transfers)>=14 and any((q['from'],q['to'])==(-10,-8) for q in transfers) and any((q['from'],q['to'])==(-8,-10) for q in transfers) and all(t['poseBefore']==t['poseAfter'] and t['latches']==[2,1,1,1] for t in transfers)
  assert not errors and not http,(errors,http)
  tr=pg.evaluate('STRATA_S1_TRACE(120000)');assert not tr['overflow'];samples=tr['samples'];assert len(samples)>500
  # The natural <=12 cm/tick bound does not describe the original tower's
  # discrete 14/15 cm concrete treads. Admit a 15 cm single tick only when
  # both measured XZ poses are on this exact stair's center route AND both
  # measured feet heights match adjacent signed tread tops. No new allowance
  # at any dry/mixed seam, nearby district, doorway, or unrelated obstacle.
  pairs=list(zip(samples,samples[1:]));bad=[];allowed=[];stairXZ=[(x/1e6,z/1e6,y) for x,z,y,role in stair]
  def stair_witness(u,t):
   for j,((ax,az,ay),(bx,bz,by)) in enumerate(zip(stairXZ,stairXZ[1:])):
    rise=abs(by-ay)
    if not (0<rise<=15):continue
    for v in (u,t):
     x,y,z=v['feet']
     if abs(x-ax)>31 or not(min(az,bz)-35<=z<=max(az,bz)+35):break
    else:
     y0=u['feet'][1];y1=t['feet'][1]
     if min(abs(y0-ay)+abs(y1-by),abs(y0-by)+abs(y1-ay))<=2 and abs(abs(y1-y0)-rise)<=2:return [j,int(ay),int(by)]
   return None
  for i,(u,t) in enumerate(pairs):
   ticks=t['tick']-u['tick'];dxz=math.hypot(t['feet'][0]-u['feet'][0],t['feet'][2]-u['feet'][2]);dy=abs(t['feet'][1]-u['feet'][1])
   if ticks>0 and dxz<=8*ticks+2:
    if dy<=12*ticks+2:continue
    v=stair_witness(u,t) if ticks==1 else None
    if v:allowed.append([i,u['tick'],u['feet'],t['feet'],v]);continue
   bad.append([i,u,t,ticks,dxz,dy])
  dump('source-checked-stair-steps',allowed);dump('out-of-envelope',bad)
  assert not bad,('nonwalking discontinuity',bad[:4])
  dump('frame-origins',frames);dump('walk-bounds',{'samples':len(samples),'firstTick':samples[0]['tick'],'lastTick':samples[-1]['tick'],'noPoseDiscontinuity':True,'worstHorizontalCmPerTick':max(math.hypot(t['feet'][0]-u['feet'][0],t['feet'][2]-u['feet'][2])/(t['tick']-u['tick']) for u,t in pairs)})
  deny=br.new_page()
  def corrupt(route):
   response=route.fetch();body=response.body();assert b'75598' in body;route.fulfill(response=response,body=body.replace(b'75598',b'75597',1))
  deny.route('**/west-pond.json',corrupt);deny.goto(a.url+'?world=dev-successor&qa=1')
  deny.wait_for_function('document.querySelector("#error")?.textContent',timeout=20000);assert not deny.evaluate('STRATA_S1_QA().ready');deny.close()
  dump('fail-closed',{'wrongTerrainPacketDeniedBeforePlay':True})
  dump('pass',{'start':start,'closed':closed,'before':pre,'after':post,'bank':bank,'back':back,'end':end,'pixels':[wet,away],'transfers':transfers,'metres':sum(math.hypot(b[2][0]-c[2][0],b[2][2]-c[2][2])/100 for b,c in zip(steps,steps[1:]))})
 finally:
  dump('route',steps);dump('errors',{'http':http,'page':errors})
  if not (out/'pass.json').exists():
   try:dump('fail',{'snap':snap(),'stream':stream(),'error':pg.locator('#error').text_content()});pg.screenshot(path=str(out/'fail.png'))
   except Exception as e:print(e)
  br.close()
