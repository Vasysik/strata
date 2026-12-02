"""Read-only observer for exact local AGW1, never mutates its shipped assets."""
from pathlib import Path
import argparse,contextlib,hashlib,json,math,platform,subprocess,time
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser()
p.add_argument('url');p.add_argument('out',type=Path)
p.add_argument('--browser',choices=['chromium','firefox'],default='chromium')
p.add_argument('--backend',choices=['software','default'],default='software')
p.add_argument('--chrome-trace',action='store_true')
p.add_argument('--viewport',default='1280x800')
p.add_argument('--public',action='store_true')
p.add_argument('--executable')
p.add_argument('--threshold-repeat',action='store_true')
p.add_argument('--quality',choices=['320','640'],default='320')
a=p.parse_args()
assert urlsplit(a.url).hostname in ('127.0.0.1','localhost')
W,H=map(int,a.viewport.split('x'))
outs={}
def quant(v):
 v=sorted(v)
 return None if not v else {k:round(v[min(len(v)-1,math.ceil(f*len(v))-1)],3) for k,f in [('p50',.5),('p95',.95),('p99',.99),('max',1)]}
with sync_playwright() as pw:
 opts={}
 if a.browser=='chromium':
  opts={'args':['--no-sandbox']+(['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'] if a.backend=='software' else [])}
 else:opts={'firefox_user_prefs':{'webgl.force-enabled':True,'gfx.webrender.software':a.backend=='software'}}
 if a.executable:opts["executable_path"]=a.executable
 browser=getattr(pw,a.browser).launch(**opts)
 page=browser.new_page(viewport={'width':W,'height':H})
 page.add_init_script(path=Path(__file__).with_name('profile.mjs'))
 errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 page.on('requestfailed',lambda req:errors.append((req.url,req.failure)))
 trace=None;gpu={}
 if a.browser=='chromium':
  c=browser.new_browser_cdp_session()
  gpu=c.send('SystemInfo.getInfo')
 try:
  page.goto(a.url+('?' if '?' not in a.url else '&')+'world=dev-successor'+('' if a.public else '&qa=1'))
  page.locator('#play').wait_for();page.wait_for_function("INDOOR.read()?.body===1||document.querySelector('#error').textContent",timeout=120000)
  assert page.evaluate('INDOOR.read()?.body===1'),page.locator('#error').text_content()
  page.locator('[data-tab=settings]').click();page.locator('#dragLook').check();page.locator('#quality').select_option(a.quality)
  page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
  page.locator('#play').click()
  snap=lambda:page.evaluate('INDOOR.read()')
  stream=lambda:page.evaluate('window.STRATA_S1_STREAM?.()??null')
  screen=lambda:page.evaluate('window.STRATA_S1_QA?.()??null')
  def mark(x):
   page.evaluate('(x)=>{INDOOR.phase=x; performance.mark("indoor:"+x)}',x)
  def wait(ms):page.wait_for_timeout(ms)
  def move(axis,m,tol=.08):
   for _ in range(32):
    cur=snap()['pose'][axis]
    if abs(cur-m)<=tol:return
    plus=m>cur;key=(('w' if plus else 's') if axis==0 else ('d' if plus else 'a'))
    tol2=min(tol,.055)
    page.keyboard.down(key)
    try:
     if abs(cur-m)<.44:wait(25)
     else:page.wait_for_function('([axis,m,plus])=>plus?INDOOR.read().pose[axis]>=m:INDOOR.read().pose[axis]<=m',
       arg=[axis,m-tol2 if plus else m+tol2,plus],timeout=20000,polling='raf')
    finally:page.keyboard.up(key)
    wait(35)
   raise AssertionError(('ordinary move safety budget',axis,m,snap()))
  def orient(yaw):
   if a.public:return
   rect=page.locator('canvas').first.bounding_box();x=rect['x']+rect['width']*.53;y=rect['y']+rect['height']*.45
   for _ in range(6):
    d=(yaw-screen()['view']['yaw']+math.pi)%(2*math.pi)-math.pi
    if abs(d)<.005:return
    off=max(-310,min(310,round(d/.0028)))
    page.mouse.move(x,y);page.mouse.down()
    try:page.mouse.move(x+off,y,steps=4)
    finally:page.mouse.up()
    wait(45)
   raise AssertionError(('ordinary pointer rotation', yaw,screen()))
  page.wait_for_function('INDOOR.read().tick>12')
  if a.chrome_trace:
   trace=page.context.new_cdp_session(page)
   trace.send('Tracing.start',{'categories':'devtools.timeline,v8,blink.user_timing,disabled-by-default-v8.gc','transferMode':'ReturnAsStream'})
  mark('street_idle');wait(2600)
  mark('street_walk')
  for x in [-995.5,-999.5,-995.5]:move(0,x)
  mark('entry_warmup')
  move(0,-991.30);wait(700)
  outs['at_door_before']={'pose':snap(),'stream':stream()}
  if a.threshold_repeat:
   mark('threshold_repeat')
   for _ in range(3):
    move(0,-990.67,.065);wait(850);move(0,-991.40,.065);wait(330)
   outs['threshold_repeat_after']={'pose':snap(),'stream':stream()}
  mark('entry_no_use');move(0,-989.97);wait(1400)
  outs['foyer']={'pose':snap(),'stream':stream()}
  assert abs(snap()['pose'][1]-767.85)<.13 and snap()['recoveries']==0
  mark('indoor_idle');wait(2700)
  mark('indoor_corridor')
  for z in [508.91,512.49,508.91,512.49]:move(2,z)
  mark('indoor_upper_walk')
  move(2,507.49);move(0,-985.75);move(2,508.73);move(0,-989.97)
  move(2,512.49);move(0,-988.79);move(2,513.07);move(0,-983.98);move(2,510.82)
  outs['kitchen']={'pose':snap(),'stream':stream()}
  assert abs(snap()['pose'][1]-770.65)<.12 and snap()['recoveries']==0
  mark('kitchen_idle');wait(2400)
  mark('kitchen_walk')
  for z in [511.8,510.82,511.8,510.82,511.8,510.82]:move(2,z)
  mark('end')
  if not a.public:
   # Reverse by the actual main stair; E is measured in a separate movement-frozen phase only.
   move(2,513.07);move(0,-988.79);move(2,512.49);move(0,-989.97)
   move(2,508.73);move(0,-985.75);move(2,507.49);move(0,-989.97);move(2,512.49)
   move(0,-990.12);wait(250);q=snap()['pose']; orient(math.atan2(-991.1384-q[0],-(511.98-q[2])))
   mark('door_e_only')
   e0=snap()['nonce']
   if page.locator('#physical-door').is_visible() and page.locator('#physical-door').is_enabled():
    page.keyboard.press('e')
    page.wait_for_function('(e)=>INDOOR.read().nonce===e+1',arg=e0,timeout=25000)
    wait(1000)
   outs['door']={'pose':snap(),'stream':stream(),'actuated':snap()['nonce']>e0}
  outs['status']='PASS'
 except Exception as e:
  outs['status']='FAIL';outs['failure']=str(e);print(str(e),flush=True)
 finally:
  err=page.locator('#error').text_content() if page.locator('#error').count() else None
  outputs=page.evaluate("""() => ({frames:INDOOR.frames,long:INDOOR.long,gpu:INDOOR.gpu,fetch:INDOOR.fetch,input:INDOOR.input,
    userAgent:navigator.userAgent,visible:document.visibilityState,focus:document.hasFocus(),ticks:INDOOR.read()})""")
  if trace:
   events=[]
   trace.on('Tracing.tracingComplete',lambda e:events.append(e['stream']))
   trace.send('Tracing.end')
   for _ in range(100):
    if events:break
    page.wait_for_timeout(50)
   if events:
    out=[]
    while True:
     r=trace.send('IO.read',{'handle':events[0]})
     out.append(r['data'])
     if r['eof']:break
    trace.send('IO.close',{'handle':events[0]})
    t=json.loads(''.join(out));a.out.with_suffix('.trace.json').write_text(json.dumps(t))
  outputs.update(outs,browser=a.browser,backend=a.backend,host=platform.platform(),browserGPU=gpu,errors=errors,pageError=err,public=a.public)
  sums={}
  for phase in sorted({f['phase'] for f in outputs['frames']}):
   rows=[f for f in outputs['frames'] if f['phase']==phase]
   names={n for r in rows for n in r['ops']}
   sums[phase]={'frames':len(rows),'gap':quant([r['gap'] for r in rows]),'long50':sum(r['gap']>=50 for r in rows),
    'endpoints':[rows[0]['data'],rows[-1]['data']],'drawnTrianglesPerFrame':quant([sum(r['ops'].get(n,(0,0,0,0))[3] for n in ('GL:drawArrays','GL:drawElements'))/3 for r in rows]),
    'calls':{n:{'total':sum(r['ops'].get(n,(0,0,0,0))[0] for r in rows),'time':quant([r['ops'].get(n,(0,0,0,0))[1] for r in rows])}for n in sorted(names)}}
  outputs['summary']=sums
  a.out.write_text(json.dumps(outputs))
  print(json.dumps({'status':outs['status'],'gpu':gpu.get('gpu',{}).get('devices',[]),'phases':{p:(v['frames'],v['gap']) for p,v in sums.items()}},ensure_ascii=False),flush=True)
  browser.close()
raise SystemExit(0 if outs['status']=='PASS' else 1)
