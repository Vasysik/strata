"""Build a separate local candidate from exact immutable AGW2. Does not mutate source or deploy."""
import sys,hashlib,zipfile,ast,re
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);here=Path(__file__).resolve().parent
def sha(x):return hashlib.sha256(x).hexdigest()
def need(x,m):
 if not x: raise ValueError(m)
need(sha(src.read_bytes())=='2e50b52e8d241e273a0c6f916edafce6d8f0e09b5286f1b71199e876f96bdc5f','immutable AGW2 base')
dst.mkdir(parents=True,exist_ok=True)
need(not list(dst.iterdir()),'new empty stage only')
with zipfile.ZipFile(src) as z:
 for e in z.infolist():
  key=e.filename
  need(key.startswith('STRATA-AGW2-local-dev/') and '..' not in key.split('/'),'unexpected path')
  z.extract(e,dst)
home=dst/'STRATA-AGW2-local-dev'/'unified';p=home/'player'
def rep(name,old,new):
 f=p/name;s=f.read_text(encoding='utf-8');need(s.count(old)==1,(name,old[:80],s.count(old)));f.write_text(s.replace(old,new),encoding='utf-8',newline='\n')
for name,out,h in [('clues.json','lived-clues.json','18f9fbd78f74903f245c35c306b9435a54a13b26ec5ea1f3ecb519abde5bd107'),('courtyard.json','lived-court.json','b692a8c8ab4ea8e1aa6e25112393e5bca2a2c68668ee8a014dbfa9fbd2ae455c')]:
 b=(here/name).read_bytes();need(sha(b)==h,name);(p/'successor-input'/out).write_bytes(b)
(p/'lived.mjs').write_bytes((here/'lived.mjs').read_bytes())
runtime='west-runtime-v2.mjs';render='west-projection-v2.mjs';game='successor-agc2-runtime.mjs';s1='s1-app.mjs'
rep(runtime,"import {loader}", "import {livedLoader,audited,localSight} from './lived.mjs';\nimport {loader}")
rep(runtime,'loadFinish=loader(url,fetchAsset);','loadFinish=loader(url,fetchAsset),loadLived=livedLoader(url,fetchAsset);')
rep(runtime,'stage:STAGE,prefix:',"livedAudit:audited,livedSight:localSight,stage:STAGE,prefix:")
rep(runtime,'return {body:{...input,heavyTarget}',"const lived=await loadLived(input);\n    return {body:{...input,heavyTarget,lived}")
rep(runtime,'heavyToken,streets,finish:','heavyToken,streets,lived,finish:')
rep(render,"import {attach,verifyFinishGPU}","import {attachLived} from './lived.mjs';\nimport {attach,verifyFinishGPU}")
rep(render,'heavyToken,streets,finish},','heavyToken,streets,finish,lived},')
rep(render,'return attach(heavyToken?','return attachLived(attach(heavyToken?')
rep(render,'}:base,finish);' if '}:base,finish);' in (p/render).read_text(encoding='utf-8') else '):base,finish);','):base,finish),lived);')
rep(game,'const verifiedAudits=new WeakMap();','const verifiedAudits=new WeakMap(),livedAudits=new WeakMap();')
rep(game,'verifyGpu(audit,window.expected,window.catalog);','verifyGpu(audit,window.expected,window.catalog);\n  if(window.body.lived&&profile?.livedAudit?.(window.body.lived,audit,window.revision))livedAudits.set(window,window.revision);')
rep(game,'   initialView(){','''   ...(profile?.livedSight?{localInspection(){
    if(!active?.body.lived||paused||disposed||fatal||doorFrozen||fn.read(8)!==1||fn.read(4)!==active.revision||fn.read(9)!==active.west)return null;
    const k=active.body.lived;return profile.livedSight(k,{accepted:livedAudits.get(active)===active.revision,grounded:fn.read(3)===1,crouch:lastCrouch,recoveries:fn.read(6),
      prisms:fn.read(k.court?24:25),west:active.west,feet:feet().map(v=>v*100),yaw:lastYaw*Math.PI/18000,pitch:lastPitch*Math.PI/18000});
   }}:{}),
   initialView(){''')
rep('index.html','<button id="discover"','<button id="local-inspection" hidden>Рассмотреть (F)</button><button id="discover"')
rep(s1,'function showHistory(){const list=',"const householdTraces=new Map();\nfunction showHistory(){const list=")
rep(s1,"list.replaceChildren();const found=exploration?.history();","list.replaceChildren();for(const t of householdTraces.values())add(list,t.place+' · '+t.title+'\\n'+t.body);const found=exploration?.history();if(!found&&householdTraces.size)return;")
rep(s1,"if(e.code==='KeyF'&&!e.repeat&&!$('discover').hidden)","if(e.code==='KeyF'&&!e.repeat&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!$('local-inspection').hidden){e.preventDefault();$('local-inspection').click();return;}if(e.code==='KeyF'&&!e.repeat&&!$('discover').hidden)")
rep(s1,"$('discover').onclick=()","$('local-inspection').onclick=()=>{if(!playing)return;const t=runtime?.localInspection?.();if(!t)return;householdTraces.set(t.id,t);safePause('history');};\n$('discover').onclick=()")
rep(s1,"$('discover').hidden=!canDiscover();","$('discover').hidden=!canDiscover();const t=runtime.localInspection?.();$('local-inspection').hidden=!t;if(t){$('objective').textContent=t.place+' · следы прежней жизни';$('discover').hidden=true;}")
server=home/'START_UNIFIED.py';s=server.read_text(encoding='utf-8');m=re.search(r'^PINS=(.*)$',s,re.M);need(m,'original server pin table');pins=ast.literal_eval(m.group(1))
for q in sorted(p.rglob('*')):
 if q.is_file(): pins[q.relative_to(home).as_posix()]=sha(q.read_bytes())
server.write_text(s[:m.start()]+'PINS='+repr(dict(sorted(pins.items())))+s[m.end():],encoding='utf-8',newline='\n')
print(home.parent)
