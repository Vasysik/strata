"""Take the same real game camera at fixed gameplay spawn, before/after adding only 08da relief."""
import argparse,io,json,math
from pathlib import Path
from urllib.parse import urlsplit
from PIL import Image,ImageChops
from playwright.sync_api import sync_playwright
SHA='9aef4a3f757fd9907f523cf2136092d4f3c98661f44c4d25f57fa73a3f465e4d'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('url');p.add_argument('out',type=Path);p.add_argument('--browser',choices=('chromium','firefox'),required=True)
a=p.parse_args();assert urlsplit(a.url).hostname in ('127.0.0.1','localhost');a.out.mkdir(parents=True,exist_ok=True)
def dump(n,v):(a.out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
with sync_playwright() as pw:
 opts=({'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium'
       else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}})
 browser=getattr(pw,a.browser).launch(**opts);meta={};shots={};audits={}
 for mode in ('off','on'):
  page=browser.new_page(viewport={'width':1280,'height':800},device_scale_factor=1);errors=[];http=[]
  page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda h:http.append([h.status,h.url]) if h.status>=400 else None)
  state=lambda:page.evaluate('STRATA_S1_QA()')
  try:
   page.goto(a.url+'?world=dev-successor&qa=1&facadeProof='+mode)
   page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
   assert state()['ready'],page.locator('#error').text_content()
   audit=page.evaluate('STRATA_S1_GPU_AUDIT()');audits[mode]=audit
   faces=[v for v in audit['batches'] if v['kind']=='facade-relief']
   assert len(faces)==(1 if mode=='on' else 0)
   if faces:assert faces[0]['sourceHash']==SHA and faces[0]['count']==1428*3
   page.locator('[data-tab=settings]').click()
   page.locator('#dragLook').check();page.locator('#quality').select_option('640')
   page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click()
   page.locator('#play').click()
   page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>3 && STRATA_S1_QA().feet')
   b=page.locator('canvas').first.bounding_box();cx=b['x']+b['width']*.54;cy=b['y']+b['height']*.45
   page.mouse.move(cx,cy);page.mouse.down()
   try:page.mouse.move(cx,cy-33,steps=4)
   finally:page.mouse.up()
   page.wait_for_timeout(240)
   s=state();e=s['engine']
   meta[mode]={'feet':s['feet'],'eyeCm':e['eyeCm'],'yawCd':e['yawCd'],'pitch':s['view']['pitch'],'grounded':e['grounded'],
     'recoveries':e['recoveries'],'physicsRevision':e['gpuAuditRevision'],'renderScope':s['contextId'],'viewport':[1280,800],'internalWidth':640}
   assert e['recoveries']=='0' and e['grounded'] and not errors and not http
   shots[mode]=page.screenshot(path=str(a.out/(('before' if mode=='off' else 'after')+'.png')))
   dump(mode+'-audit.json',audit)
  finally:
   if mode not in shots:
    page.screenshot(path=str(a.out/(mode+'-failed.png')))
    dump(mode+'-errors.json',{'http':http,'page':errors,'error':page.locator('#error').text_content()})
   page.close()
 assert meta['off']==meta['on'],meta
 for key in ['sourceCatalog','nearSourceCatalog','albedoSha256','roughnessSha256']:
  assert audits['off'][key]==audits['on'][key]
 assert [b for b in audits['on']['batches'] if b['kind']!='facade-relief']==audits['off']['batches']
 assert audits['on']['materialPages'][:-1]==audits['off']['materialPages']
 before,after=[Image.open(io.BytesIO(shots[key])).convert('RGB') for key in ('off','on')]
 diff=ImageChops.difference(before,after)
 count=sum(max(rgb)>12 for rgb in diff.getdata())
 assert count>300,count
 dump('comparison.json',{'browser':a.browser,'exactSameCameraAndPhysicalPose':meta['on'],'changedPixels':count,
    'differenceBounds':diff.getbbox(),'verifiedReliefOnlyRange':True,'collisionRecordsAdded':0,'oneActualHouse':True})
 print('PASS actual same game same camera/ground and original buffers, only independently verified relief changed',a.browser,count)
 browser.close()
