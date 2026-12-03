"""Start the ordinary ZIP and all historic links, then use an independent --qa launcher for same-frame GPU proof."""
import argparse,base64,hashlib,io,json,math,os,re,signal,subprocess,sys
from pathlib import Path
from PIL import Image,ImageChops,ImageStat
from playwright.sync_api import sync_playwright
def need(k,m):
 if not k:raise AssertionError(m)
def run(root,out,browser,ordinary):
 out.mkdir(parents=True,exist_ok=True)
 cmd=[sys.executable,'-Bu',str(root/'START.py')] if ordinary else [sys.executable,'-Bu',str(root/'unified/START_UNIFIED.py'),'--qa','--bare-url']
 ps=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=open(out/'server.log','w'),start_new_session=True,text=True)
 try:
  if ordinary:
   lines=[ps.stdout.readline().strip() for _ in range(5)];print(lines,flush=True)
   urls=[re.search('http://127[.]0[.]0[.]1:[0-9]+/\\?world=dev-successor.*',line)[0] for line in lines]
   import urllib.request
   for url in urls:need(urllib.request.urlopen(url,timeout=10).status==200,'legacy start unavailable')
  else:
   u=ps.stdout.readline().strip();need(re.fullmatch('http://127[.]0[.]0[.]1:[0-9]+/',u),u);urls=[u+'?world=dev-successor&qa=1']
  with sync_playwright() as pw:
   br=(pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']) if browser=='chromium' else pw.firefox.launch(executable_path=os.environ.get('FIREFOX'),headless=not bool(os.environ.get('DISPLAY')),firefox_user_prefs={'webgl.force-enabled':True,'gfx.webrender.software':True,'webgl.disable-fail-if-major-performance-caveat':True}))
   try:
    pg=br.new_page(viewport={'width':1056,'height':660},device_scale_factor=1);errors=[];pg.on('pageerror',lambda e:errors.append(str(e)))
    pg.goto(urls[0],wait_until='domcontentloaded');pg.wait_for_function("!document.getElementById('play').disabled||!!document.getElementById('error').textContent",timeout=120000)
    need(not pg.locator('#play').is_disabled(),pg.locator('#error').text_content());pg.locator('[data-tab=settings]').click();pg.locator('#dragLook').check();pg.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click();pg.locator('#play').click()
    if ordinary:
     need(pg.evaluate('typeof STRATA_ATW1_QA+":"+typeof STRATA_S1_QA')=='undefined:undefined','ordinary QA leak')
     def snap():return pg.locator('canvas').first.screenshot()
     imgs=[]
     for i in range(4):
      if i:pg.keyboard.press('t')
      pg.wait_for_timeout(650);s=snap();imgs.append(Image.open(io.BytesIO(s)).convert('RGB'));(out/('ordinary-'+str(i)+'.png')).write_bytes(s)
     delta=sum(ImageStat.Stat(ImageChops.difference(imgs[1],imgs[2])).mean)/3;need(delta>25 and not errors,(delta,errors))
     print('ORDINARY PASS',br.version,delta,flush=True);(out/'result.json').write_text(json.dumps({'browser':browser,'version':br.version,'ordinary':True,'qaUnavailable':True,'userKey':'T','wetDayToNightDelta':delta,'launchLinks':len(lines),'errors':errors}));return
    q=lambda:pg.evaluate('STRATA_S1_QA()')
    pg.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>2')
    gpu=lambda:pg.evaluate('STRATA_S1_GPU_AUDIT()')
    def snap(label):
     x=pg.evaluate("STRATA_ATW1_QA.compare([2160,{minute:2160,omit:'window'},{minute:2160,omit:'wet'},{minute:2160,omit:'sky'},10020,2160])")
     meta=x.pop('entries');imgs=[];hs=[]
     for tag,it in zip(('all','noWindow','noWet','noSky','night','repeat'),meta,strict=True):
      v=base64.b64decode(it['image'].split(',',1)[1]);(out/(label+'-'+tag+'.png')).write_bytes(v);imgs.append(Image.open(io.BytesIO(v)).convert('RGB'));hs.append(hashlib.sha256(v).hexdigest())
     masks=[]
     def delta(i):
      d=ImageChops.difference(imgs[0],imgs[i]);px=bytes(1 if any(t) else 0 for t in d.getdata());masks.append(px)
      return {'affected':sum(px),'mean':sum(ImageStat.Stat(d).mean)/3}
     results={tag:delta(i) for i,tag in enumerate(('window','wet','sky','dayNight','repeat'),1)}
     overlap=sum((a+b+c)>1 for a,b,c in zip(*masks[:3]));need(not overlap and results['repeat']['affected']==0,(label,results,overlap))
     g=gpu();batches=g['batches'];need(g['backend']=='WebGL2' and len([t for t in batches if str(t['kind']).startswith('agw2-')])>=2,'measured three-house finish missing')
     res={'camera':x,'env':meta[0]['weather'],'pixelDifferences':results,'effectMaskOverlap':overlap,'imageSHA':hs,'batchCount':len(batches),'gpuBatchesSHA':hashlib.sha256(json.dumps(batches,sort_keys=True).encode()).hexdigest()};print(label,results,'overlap',overlap,flush=True);return res
    def face(phi):
     for i in range(10):
      d=(phi-q()['view']['yaw']+math.pi)%(2*math.pi)-math.pi
      if abs(d)<.003:return
      v=max(-283,min(283,round(d/.0028)));pg.mouse.move(530,250);pg.mouse.down()
      try:pg.mouse.move(530+v,250,steps=4)
      finally:pg.mouse.up()
      pg.wait_for_timeout(40)
     need(abs((phi-q()['view']['yaw']+math.pi)%(2*math.pi)-math.pi)<.006,'aim')
    steps=[]
    def go(x,z,tol):
     for _ in range(14):
      p=q();a,_,b=p['feet'];dx,dz=x-a,z-b;l=math.hypot(dx,dz)
      if l<=tol:
       need(p['engine']['recoveries']=='0' and p['engine']['windowWest']==-11,'physics recovery');steps.append(p['feet']);print('reached',x,z,p['feet'],flush=True);return
      face(math.atan2(dx,-dz));threshold=dx*x+dz*z-max(3,tol*.55)*l
      pg.keyboard.down('w')
      try:
       if l<23:pg.wait_for_timeout(20)
       else:pg.wait_for_function('(s)=>{const a=STRATA_S1_QA().feet;return a[0]*s[0]+a[2]*s[1]>=s[2]}',arg=[dx,dz,threshold],timeout=26000)
      finally:pg.keyboard.up('w')
      pg.wait_for_timeout(45)
     raise ValueError(f'Route blocked: {x},{z} actual {q()["feet"]}')
    data={'spawn':snap('spawn')}
    for i,ang in enumerate([0.,-math.pi/2,math.pi/2]):face(ang);data['street'+str(i)]=snap('street'+str(i))
    points=[(-99120,51249),(-99012,51249),(-98997,51249),(-98997,50749),(-98575,50749),(-98575,50873),(-98997,50873),(-98997,51249),(-98879,51249),(-98879,51307),(-98398,51307),(-98398,51082)]
    for i,(x,z) in enumerate(points):go(x,z,10 if i==len(points)-1 else 24 if i==7 else 12)
    a,y,b=q()['feet'];need(abs(y-77065)<=8,'floor');face(math.atan2(-98274.16-a,-(50808-b)))
    data['kitchen']=snap('kitchen');metrics=lambda k,v:data[k]['pixelDifferences'][v]['affected'];rr={'browser':browser,'version':br.version,'sourceFinish':True,'checkpoints':steps,'worldReceipts':data,'recoveries':q()['engine']['recoveries'],'errors':errors}
    (out/'result.json').write_text(json.dumps(rr,indent=2))
    need(not errors and all(data[k]['pixelDifferences']['dayNight']['mean']>10 for k in data) and metrics('kitchen','window')>0 and max(metrics(k,'wet') for k in data if k!='kitchen')>0 and max(metrics(k,'sky') for k in data if k!='kitchen')>0,'unproven window, road, sky or day/night');print('GPU PASS',browser,flush=True)
   finally:br.close()
 finally:
  os.killpg(ps.pid,signal.SIGTERM);ps.wait(timeout=12)
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4]=='ordinary')
