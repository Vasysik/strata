"""Independent nested-path game/atlas smoke; no pose mutation or simulated inputs."""
import argparse,json,threading,math,hashlib,os,tempfile
from pathlib import Path
from functools import partial
from http.server import ThreadingHTTPServer,SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright
p=argparse.ArgumentParser();p.add_argument('site',type=Path);p.add_argument('out',type=Path);p.add_argument('--browser',choices=['chromium','firefox'],default='chromium');p.add_argument('--executable');a=p.parse_args();root=a.site.resolve();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
with tempfile.TemporaryDirectory() as d:
 base=Path(d);(base/'strata').mkdir();(base/'strata'/'city').symlink_to(root,target_is_directory=True)
 server=ThreadingHTTPServer(('127.0.0.1',0),partial(SimpleHTTPRequestHandler,directory=d));threading.Thread(target=server.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{server.server_port}/strata/city/'
 try:
  with sync_playwright() as pw:
   opts={'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium' else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}}
   if a.executable:opts['executable_path']=a.executable
   browser=getattr(pw,a.browser).launch(**opts);ctx=browser.new_context(viewport={'width':1280,'height':800});page=ctx.new_page();errors=[];external=[];page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:external.append(r.url) if not r.url.startswith(url) and not r.url.startswith('blob:') else None)
   page.goto(url+'?qa=1');page.wait_for_function("window.STRATA_S1_QA && (STRATA_S1_QA().ready || document.querySelector('#error').textContent)",timeout=120000);snap=lambda:page.evaluate('STRATA_S1_QA()');assert snap()['ready'],page.locator('#error').inner_text()
   page.locator('[data-tab=settings]').click();page.locator('#dragLook').check();page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click();page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing');before=snap();page.wait_for_function("document.querySelector('#release-music-status')?.textContent==='Саундтрек играет'",timeout=15000);page.keyboard.down('w')
   try:page.wait_for_function('p=>Math.hypot(STRATA_S1_QA().feet[0]-p[0],STRATA_S1_QA().feet[2]-p[2])>100',arg=before['feet'],timeout=15000)
   finally:page.keyboard.up('w')
   page.screenshot(path=str(out/'gameplay.png'));page.keyboard.press('m');page.wait_for_function("document.querySelector('#atlas-status')?.textContent.includes('63 зданий') || document.querySelector('#atlas-error')",timeout=30000);assert page.locator('#atlas-error').count()==0
   paused=snap();assert not paused['playing'];assert page.locator('#atlas-view').bounding_box()['width']>600;page.locator('#atlas-player').click();page.locator('#atlas-zoom-in').click();page.locator('#atlas-epoch').select_option('2');assert '2 эпоха' in page.locator('#atlas-status').inner_text();page.locator('#atlas-epoch').select_option('6');page.locator('#atlas-fit').click();page.screenshot(path=str(out/'atlas.png'))
   page.locator('#successor-map-open').click()
   page.wait_for_function("document.querySelector('#successor-map-status')?.textContent.match(/загружено (\\d+)\\/\\1 /)",timeout=120000)
   assert 'треуг. воды' in page.locator('#successor-map-status').inner_text()
   page.screenshot(path=str(out/'successor-nature.png'))
   page.get_by_label('Координаты нового мира в километрах').fill('123,-321')
   page.get_by_role('button',name='Перейти на карте').click()
   page.wait_for_function("document.querySelector('#successor-map-status')?.textContent.includes('X 123.00 км, Z -321.00 км') && document.querySelector('#successor-map-status')?.textContent.match(/загружено (\\d+)\\/\\1 /)",timeout=120000)
   page.screenshot(path=str(out/'successor-distant-region.png'))
   page.locator('#successor-map-open').click()
   assert page.locator('#successor-map-panel').is_hidden()
   after=snap();assert paused['feet']==after['feet'] and paused['tick']==after['tick']
   page.locator('[data-tab=settings]').click();page.locator('#release-music').click();assert page.locator('#release-music').get_attribute('aria-pressed')=='false';page.locator('#release-music-volume').fill('0.4');page.locator('#release-music').click();page.wait_for_function("document.querySelector('#release-music-status')?.textContent==='Саундтрек играет'",timeout=15000);page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing');page.keyboard.down('w')
   try:page.wait_for_function('p=>Math.hypot(STRATA_S1_QA().feet[0]-p[0],STRATA_S1_QA().feet[2]-p[2])>50',arg=after['feet'],timeout=15000)
   finally:page.keyboard.up('w')
   end=snap();assert end['engine']['recoveries']==end['engine']['droppedEvents']=='0' and not errors and not external,(errors,external)
   (out/'result.json').write_text(json.dumps({'browser':a.browser,'buildSha256':hashlib.sha256((root/'build.json').read_bytes()).hexdigest(),'nestedPath':True,'realMovement':True,'mapEpoch':True,'mapPosePreserved':True,'successorRegionWorker':True,'musicPlaybackAndControls':True,'resumed':True,'errors':errors,'external':external,'start':before['feet'],'end':end['feet']},indent=2));ctx.close();browser.close();print('PASS real movement / map / resume',a.browser)
 finally:server.shutdown();server.server_close()
