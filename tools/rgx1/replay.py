"""A10 game page, actual ordinary keys and real-time stepping only. QA reads, never writes game state."""
from pathlib import Path
import math,json,sys,os,time,hashlib,io
from playwright.sync_api import sync_playwright
from PIL import Image,ImageStat
url,out,browser=sys.argv[1:];out=Path(out);out.mkdir(parents=True,exist_ok=True)
shots={};errors=[];http=[]
def dump(n,x):(out/(n+'.json')).write_text(json.dumps(x,indent=2,ensure_ascii=False))
with sync_playwright() as pw:
 br=(pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) if browser=='chromium' else pw.firefox.launch(executable_path=os.environ.get('FIREFOX'),headless=False,firefox_user_prefs={'webgl.force-enabled':True,'gfx.webrender.software':True,'webgl.disable-fail-if-major-performance-caveat':True}))
 pg=br.new_page(viewport={'width':1024,'height':640});pg.on('pageerror',lambda e: errors.append(str(e)));pg.on('response',lambda r:http.append([r.status,r.url]) if r.status>=400 else None)
 try:
  pg.goto(url+'?world=dev-successor');pg.locator('#regional').click(timeout=90000);pg.wait_for_function("!document.querySelector('#play').disabled || !!document.querySelector('#error').textContent",timeout=60000)
  assert not pg.locator('#error').inner_text(),pg.locator('#error').inner_text()
  assert pg.url.endswith('?world=dev-region') and pg.evaluate("typeof window.STRATA_S1_QA==='undefined'")
  pg.locator('#play').click();pg.keyboard.down('w');pg.wait_for_timeout(1800);pg.keyboard.up('w');assert pg.locator('#hud').is_visible() and pg.locator('#objective').inner_text()
  pg.goto(url+'?world=dev-region&qa=1');pg.wait_for_function("!document.querySelector('#play').disabled || !!document.querySelector('#error').textContent",timeout=60000)
  assert not pg.locator('#error').inner_text(),pg.locator('#error').inner_text()
  state=lambda:pg.evaluate('STRATA_S1_QA()'); gpu=lambda:pg.evaluate('STRATA_S1_GPU_AUDIT()')
  pg.locator('[data-tab=settings]').click();pg.locator('#dragLook').check();pg.locator('#settings-form button[type=submit],#settings-form button:not([type])').last.click();pg.locator('#play').click()
  pg.wait_for_function("STRATA_S1_QA().playing && STRATA_S1_QA().feet!==null")
  def show(n):
   s=state();b=pg.screenshot(path=str(out/(n+'.png')));im=Image.open(io.BytesIO(b)).convert('RGB');reg=im.crop((150,80,870,510))
   meta={'feet':s['feet'],'tick':s['tick'],'engine':s['engine'],'gpu':gpu(),'stddev':ImageStat.Stat(reg).stddev,'colors':len(reg.getcolors(1000000) or [])}
   assert meta['colors']>30 and max(meta['stddev'])>4,(n,meta)
   shots[n]=meta;print(n,meta['feet'],meta['tick'],meta['colors'],flush=True)
  def aim(yaw,pitch):
   c=pg.locator('canvas').bounding_box();cx=480;cy=320
   for _ in range(12):
    v=state()['view'];d=(yaw-v['yaw']+math.pi)%(2*math.pi)-math.pi;dy=pitch-v['pitch']
    if abs(d)<.006 and abs(dy)<.009:return
    pg.mouse.move(cx,cy);pg.mouse.down()
    try:pg.mouse.move(cx+max(-310,min(310,round(d/.0028))),cy+max(-190,min(190,round(-dy/.0028))),steps=2)
    finally:pg.mouse.up()
    pg.wait_for_timeout(70)
   raise AssertionError(('camera',yaw,state()['view']))
  def walk(key,condition,timeout):
   pg.keyboard.down(key)
   try:pg.wait_for_function("()=>{const q=STRATA_S1_QA();return !!q.engine.failure||!!document.getElementById('error').textContent||("+condition+");}",polling=200,timeout=timeout)
   finally:pg.keyboard.up(key)
   s=state();assert not s['engine']['failure'] and not pg.locator('#error').inner_text(),s
  show('home');assert len(gpu()['pages'])==1 and state()['engine']['loads']==[{'k':'home','tick':0}]
  aim(math.pi/2,-.035) # ordinary drag from the opening view of the valley to the eastern path
  walk('w',"q.engine.phase==='ready'",60000);show('two-pages');eng=state()['engine'];assert eng['loads'][1]['tick']>0 and eng['swaps'][0]['from']==0 and eng['swaps'][0]['to']==1 and eng['local'][0]<0
  walk('w','q.engine.local[0]>=215',240000);show('east');eng=state()['engine'];assert eng['cross']==1 and eng['grounded'] and eng['stage']==2
  # Look over the source valley with normal mouse input. No camera or pose hooks.
  aim(-1.25,-.11);show('valley-west');aim(math.pi/2,-.035)
  # Genuine same physical body & position through pause and manual turn; continue east-facing/backwalk.
  pg.keyboard.press('Escape');p=state()['feet'];pg.wait_for_timeout(200);assert state()['feet']==p
  pg.locator('#play').click();walk('s','q.engine.local[0]<=-220',220000);show('return');eng=state()['engine'];g=gpu()
  assert eng['cross']==2 and eng['dist']>930 and eng['recoveries']==0 and eng['stage']==0 and eng['heightRange'][1]-eng['heightRange'][0]>22 and eng['maxDy']<.12 and len(eng['swaps'])==4,eng
  assert [r['rx'] for r in g['pages']]==[3,4] and all(r['bytes']==39372 and r['triangles']==3200 for r in g['pages'])
  assert not errors and not http,(errors,http)
  dump('result',{'browser':br.version,'shots':shots,'errors':errors,'badHttp':http,'noQaEntryPassed':True,'route':'W to +215m, S to -220m; same body on both sides'})
 except Exception:
  print('FAILED',pg.url,pg.locator('#error').text_content(),errors,http,flush=True)
  pg.screenshot(path=str(out/'failure.png'))
  dump('failure',{'debug':pg.evaluate('window.STRATA_S1_QA?.()'),'errors':errors,'badHttp':http});raise
 finally:br.close()

