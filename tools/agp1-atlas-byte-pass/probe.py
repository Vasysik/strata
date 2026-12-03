import os,sys,subprocess,tempfile,hashlib,json,math,shutil,time
from pathlib import Path
from playwright.sync_api import sync_playwright
HERE=Path(__file__).resolve().parent
ROOT=Path(os.environ.get('DOOR_PERF_WORK', 'door-perf-work')).resolve()
ROOT.mkdir(parents=True,exist_ok=True)
kind=sys.argv[1]; base=Path(sys.argv[2])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
dest=ROOT/(kind+'-unified');shutil.copytree(base,dest,dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
renderer=dest/'player/render/renderer.js';r=dest/'player/west-unified-paving.mjs';starter=dest/'START_UNIFIED.py'
# This harness may copy bytes into per-trial scratch, but must never rebuild the tested game.
assert sha(renderer)==('4a929e166aa9624d93d172426c639e14defac00763f22eb6d96ef4a9d81df016' if kind.endswith('base') else 'cdcbe640fd16ec21449c32e6d76f46912db56c29f2454e76a2947c91370ccca8')
assert sha(r)=='fa37cf4b1f1974dc1cbf5712ddbae7cccba2359ffd9581b05b58761a5a58ced4'
with (ROOT/(kind+'.launch.log')).open('wb') as log:
 proc=subprocess.Popen([sys.executable,'-Bu',starter,'--qa','--bare-url'],stdout=subprocess.PIPE,stderr=log)
 try:
  url=proc.stdout.readline().decode().strip();assert url.startswith('http://127.0.0.1:'),url
  with sync_playwright() as pw:
   browser=(pw.firefox.launch(executable_path=os.environ.get('FIREFOX'),headless=not bool(os.environ.get('DISPLAY')),firefox_user_prefs={'webgl.force-enabled':True,'gfx.webrender.software':True,'webgl.disable-fail-if-major-performance-caveat':True})
    if kind.startswith('ff-') else pw.chromium.launch(executable_path=os.environ.get('CHROMIUM'),args=['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']))
   page=browser.new_page(viewport={'width':1280,'height':800})
   page.add_init_script(path=os.environ['INDOOR_PROFILE'])
   page.add_init_script("""(() => {
    const instantiate=WebAssembly.instantiate;
    window.doorBodies=[];
    WebAssembly.instantiate=async function(...args){
     const result=await instantiate.apply(this,args),e=result?.instance?.exports;
     const prefix=e?.a07_pond_handoff_read?'a07_pond_handoff_':e?.a07_unified2_read?'a07_unified2_':e?.a07_unified_read?'a07_unified_':null;
     if(!prefix)return result;
     const read=e[prefix+'read'],ex={...e},fields=[0,1,2,3,5,6],body=()=>fields.map(k=>read(k));
     for(const k of ['door_prepare','seal','abort','rollback']){
      const f=ex[prefix+k];
      ex[prefix+k]=(...args)=>{const prev=body(),t=performance.now(),ret=f(...args);
       if(window.INDOOR?.phase.startsWith('e_'))doorBodies.push({k,args,t,ret,prev,after:body()});return ret;};
     }
     return {...result,instance:{exports:ex}};
    };
    window.xfer=[];window.doorPerf={copy:0,patch:0};
    const orig=WebGL2RenderingContext.prototype.bufferData;
    WebGL2RenderingContext.prototype.bufferData=function(...a){
     const ret=orig.apply(this,a);
     if(window.DOOR_CORRUPT&&INDOOR.phase.startsWith('e_')&&a[0]===this.ARRAY_BUFFER&&a[1] instanceof Float32Array&&a[1].byteLength>100000){
      const b=new Uint8Array(1);this.getBufferSubData(this.ARRAY_BUFFER,1,b);b[0]^=1;this.bufferSubData(this.ARRAY_BUFFER,1,b);xfer.push(['patch',1,1]);
     }return ret;
    };
   })()""")
   page.goto(url+'?world=dev-successor&qa=1');page.wait_for_function('window.STRATA_S1_QA?.().ready||document.querySelector("#error").textContent',timeout=120000)
   snap=lambda:page.evaluate('STRATA_S1_QA()')
   assert snap()['ready'],page.locator('#error').text_content()
   page.locator('[data-tab=settings]').click();page.locator('#dragLook').check();page.locator('#quality').select_option('320')
   page.locator('#settings-form button[type=submit], #settings-form button:not([type])').last.click();page.locator('#play').click()
   page.wait_for_function('STRATA_S1_QA().playing && STRATA_S1_QA().engine.frames>1 && STRATA_S1_QA().feet')
   def move(i,m):
    for _ in range(30):
     v=snap()['feet'][i]
     if abs(v-m)<9:return
     plus=m>v;key=('w' if plus else 's') if i==0 else ('d' if plus else 'a');page.keyboard.down(key)
     try:
      if abs(v-m)<35:page.wait_for_timeout(22)
      else:page.wait_for_function('([i,m,plus])=>plus?STRATA_S1_QA().feet[i]>=m:STRATA_S1_QA().feet[i]<=m',arg=[i,m+(-6 if plus else 6),plus],timeout=15000,polling='raf')
     finally:page.keyboard.up(key)
     page.wait_for_timeout(45)
    raise RuntimeError(('move failed',i,m,snap()))
   def aim(x,z):
    feet=snap()['feet'];a=math.atan2(x-feet[0],-(z-feet[2]));rect=page.locator('canvas').first.bounding_box();x=rect['x']+rect['width']*.52;y=rect['y']+rect['height']*.5
    for _ in range(7):
     d=(a-snap()['view']['yaw']+math.pi)%(2*math.pi)-math.pi
     if abs(d)<.005:return
     dx=min(310,max(-310,round(d/.0028)));page.mouse.move(x,y);page.mouse.down();page.mouse.move(x+dx,y,steps=4);page.mouse.up();page.wait_for_timeout(50)
   move(0,-99120);move(2,51341);aim(-99113.84,51198);page.wait_for_timeout(180)
   g0=page.evaluate('STRATA_S1_GPU_AUDIT()');out={'dataset':base.name,'userAgent':page.evaluate('navigator.userAgent'),'renderer':sha(renderer),'pavementProjection':sha(r),'results':[]}
   for j in range(3 if not kind.endswith('fault') else 1):
    page.wait_for_function('!document.querySelector("#physical-door").disabled && !document.querySelector("#physical-door").hidden',timeout=8000)
    before=snap();prevNonce=before['engine']['doorNonce'];phase='e_'+str(j)
    page.evaluate("([p,b])=>{INDOOR.phase=p;window.DOOR_CORRUPT=b; window.xfer=[];window.doorBodies=[];window.doorPerf={copy:0,patch:0};}",[phase,kind.endswith('fault')]);page.wait_for_timeout(100)
    t0=page.evaluate('performance.now()');page.keyboard.press('e')
    if kind.endswith('fault'):
     page.wait_for_function("document.querySelector('#error').textContent.length>0",timeout=20000)
     cur=snap();ops=page.evaluate("({xf:xfer,error:document.querySelector('#error').textContent})")
     assert cur['engine']['doorNonce']==prevNonce and cur['engine']['historicalLatch']==1 and any(z[:2]==['patch',1] for z in ops['xf']),ops
     assert 'GPU readback differs from upload' in ops['error'],ops
     trx=page.evaluate('doorBodies');start=next(x for x in trx if x['k']=='door_prepare');end=next(x for x in trx if x['k']=='abort')
     assert start['ret']==end['ret']==0 and start['prev']==end['after'] and not any(x['k']=='seal' for x in trx),trx
     page.evaluate("INDOOR.phase='post_fault_audit'");live=page.evaluate('STRATA_S1_GPU_AUDIT()');assert live==g0, 'old visible GPU scene changed on abort'
     out.update(rejected=True,oldGpuFullAuditUnchanged=True,noSeal=True,poseTickUnchanged=True,error=ops['error'],xf=ops['xf'],pose=cur['feet'],nonce=cur['engine']['doorNonce'])
     break
    page.wait_for_function('(n)=>STRATA_S1_QA().engine.doorNonce===n+1||document.querySelector("#error").textContent',arg=prevNonce,timeout=20000,polling='raf')
    t1=page.evaluate('performance.now()');cur=snap();assert cur['engine']['doorNonce']==prevNonce+1 and cur['engine']['doorTag']==2 , (cur['engine']['doorNonce'],cur['engine']['doorTag'],page.locator('#error').text_content())
    trx=page.evaluate('doorBodies');start=next(x for x in trx if x['k']=='door_prepare');end=next(x for x in trx if x['k']=='seal')
    assert start['ret']==end['ret']==0 and start['prev']==end['after'] and start['prev'][-1]==0,trx
    page.wait_for_timeout(200)
    ops=page.evaluate("p=>({gaps:INDOOR.frames.filter(x=>x.phase===p).map(x=>x.gap),gpu:INDOOR.gpu.filter(x=>x[1]===p),xf:xfer})",phase)
    page.evaluate("INDOOR.phase='post_audit'");g=page.evaluate('STRATA_S1_GPU_AUDIT()');changed=[i for i,(l,k) in enumerate(zip(g0['batches'],g['batches'])) if l['sha256']!=k['sha256']]
    assert len(changed)==1 and g['batches'][changed[0]]['doorId']=='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675'
    b=g['batches'][changed[0]];assert (g['albedoSha256'],g['roughnessSha256'],g['materialPages'])==(g0['albedoSha256'],g0['roughnessSha256'],g0['materialPages'])
    assert sum(x[2]=='readPixels' for x in ops['gpu'])==2*(len(g['materialPages'])+1)
    if not kind.endswith('base'):
     assert not ops['xf'],'stock renderer must not execute a delta buffer upload'
     if j<2:page.screenshot(path=str(ROOT/(kind+'-'+b['doorState']+'.png')))
    out['results'].append(dict(nonce=prevNonce+1,latch=cur['engine']['historicalLatch'],t=round(t1-t0,1),physicsPrepareToSealMs=round(end['t']-start['t'],1),exactPoseAndTick=True,gap=round(max(ops['gaps']),1),freshTextureReads=sum(x[2]=='readPixels' for x in ops['gpu']),xf=ops['xf'],batch=changed[0],range=b,mesh=g['meshBytes'],allRangeDigests=[v['sha256'] for v in g['batches']],batches=len(g['batches']),pages=len(g['materialPages'])+1,feet=cur['feet']))
    g0=g
   (ROOT/(kind+'.json')).write_text(json.dumps(out,indent=2));print(json.dumps(out),flush=True);browser.close()
 finally:proc.terminate();proc.wait()

