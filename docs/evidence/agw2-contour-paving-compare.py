"""Read-only comparison of exact finish, material and physics-observed travel across two CI archives."""
import hashlib,json,math,statistics,sys,zipfile
from pathlib import Path
new,prior,expected,b=Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4]
assert b in ('chrome','fire') and hashlib.sha256(new.read_bytes()).hexdigest()==expected
with zipfile.ZipFile(new) as z:
 names=z.namelist()
 old=lambda k:json.loads((prior/k).read_bytes()); read=lambda k:json.loads(z.read(k))
 gpu=[k for k in names if k.endswith('-gpu.json')];assert len(gpu)==5
 equal=[]
 for k in gpu:
  a,c=old(k),read(k)
  assert a.keys()==c.keys()
  # Revision is expected to be identical; comparisons are on full recovered GPU audits.
  if k=='remounted-08da-gpu.json':
   # These independent walkthroughs reserve generations by frame cadence; bind the remount's
   # tag to THAT run's actual last physical transfer and live GPU audit revision before comparing.
   for v,source in ((a,old),(c,read)):
    run=source('route.json');last=run['moves'][-1]['revision']
    assert last==run['end']['engine']['gpuAuditRevision'] and all(t['exactPose'] and t['poseBefore']==t['poseAfter'] for t in run['moves'])
    for name in ('batches','nearBatches'):
     for row in v[name]:
      if 'interiorRevision' in row:
       assert row.pop('interiorRevision')==last
    assert run['end']['engine']['recoveries']=='0' and run['end']['engine']['historicalLatch']==2
  assert a==c,(k,[f for f in a if a[f]!=c[f]])
  equal.append([k,len(a['batches']),a['meshBytes']])
 print(b,'5 audits content/geometry/materials equal (independently bound remount generation):',equal)
 def stats(src):
  rows=src('frames.json');res={}
  for k in ('08da-approach-neutral-regression','b481-inside','736c-inside','hcl-cellar'):
   a=sorted(t for n,t in rows if n==k);assert len(a)>100
   res[k]={'n':len(a),'p50':round(statistics.median(a),1),'p95':round(a[math.ceil(.95*len(a))-1],1),'max':round(max(a),1)}
  return res
 print(json.dumps({'browser':b,'old':stats(old),'new':stats(read),'io':read('io.json')},indent=2))
 assert read('io.json')=={'JS':[],'HTTP':[]}
