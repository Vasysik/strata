"""Compact capture and transform DevTools monotonic time into capture time."""
import argparse,collections,hashlib,json,math
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('profile',type=Path);p.add_argument('--trace',type=Path);a=p.parse_args()
j=json.loads(a.profile.read_bytes());t=json.loads(a.trace.read_bytes())['traceEvents'] if a.trace else []
m=next((x for x in t if x['name']=='indoor:street_idle'),None)
shift=m['ts']-m['args']['data']['startTime']*1000 if m else None
gc=[] if m is None else [( (e['ts']-shift)/1000,e['dur']/1000) for e in t if e['pid']==m['pid'] and e['tid']==m['tid'] and e['name'] in ('MinorGC','MajorGC') and 'dur' in e]
opkeys=['GL:readPixels','GL:getBufferSubData','GL:texImage2D','WASM:advance','WASM:prepare','WASM:door_prepare','WASM:commit','WASM:abort','RAF:app','RAF:renderer']
r={'status':j['status'],'package':'673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984',
   'rawReceiptSha256':hashlib.sha256(a.profile.read_bytes()).hexdigest(),'gpu':j['browserGPU'].get('gpu',{}).get('devices',[]),'host':j['host'],
   'backend':j['backend'],'chromeTrace':a.trace is not None,'errors':j['errors'],'door':j.get('door'),'kitchen':j.get('kitchen'),'threshold':j.get('threshold_repeat_after'),
   'phases':{}}
for phase,s in j['summary'].items():
 if phase=='boot':continue
 fs=[f for f in j['frames'] if f['phase']==phase]
 start=fs[0]['start'];end=fs[-1]['start']+fs[-1]['gap']
 gcphase=[d for t,d in gc if t+d>=start and t<=end];longs=[x for x in j['long'] if start<=x[0]<=end]
 areaops={
  'frameOps':{k:[s['calls'].get(k,{}).get('total',0),s['calls'].get(k,{}).get('time',{}).get('p95'),s['calls'].get(k,{}).get('time',{}).get('max')] for k in opkeys},
  'largestSingleReadMs':round(max((d for t,p,n,d,wh in j['gpu'] if p==phase and n=='readPixels'),default=0),3),
 }
 r['phases'][phase]={'frames':s['frames'],'rafMs':s['gap'],'gaps50ms':s['long50'],'triangles':s['drawnTrianglesPerFrame'],
  'majorMinorGcMaxMs':round(max(gcphase,default=0),3) if m else None,'mainObserverLongCount':len(longs),'mainObserverLongestMs':max([x[1] for x in longs],default=0),
  **areaops}
worst=[]
for f in sorted((f for f in j['frames'] if f['phase']!='boot'),key=lambda r:-r['gap'])[:12]:
 start=f['start'];end=start+f['gap']
 lt=[(round(t,2),d) for t,d,_ in j['long'] if t+d>=start and t<=end]
 gl=collections.Counter()
 for t,p,n,d,_ in j['gpu']:
  overlap=max(0,min(t+d,end)-max(t,start))
  if overlap>0:gl[n]+=overlap
 worst.append({'phase':f['phase'],'offsetMs':round(start,2),'gapMs':round(f['gap'],2),'lastPose':f['data'],
  'mainLongTasksMs':lt,'glOverlappingSpanMs':{k:round(v,2) for k,v in gl.items()},
  'largestGcOverlapMs':round(max((max(0,min(t+d,end)-max(t,start)) for t,d in gc),default=0),2) if m else None})
r['worstGaps']=worst
print(json.dumps(r,indent=2))
