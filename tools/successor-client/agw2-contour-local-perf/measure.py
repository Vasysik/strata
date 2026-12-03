import json,statistics,sys
from pathlib import Path
p=Path(sys.argv[1]);rows={f.stem.split('-')[-2]+'-'+f.stem.split('-')[-1]:json.loads(f.read_text()) for f in p.glob('*.json')}
q={k:v['results'] for k,v in rows.items() if not k.endswith('fault')};assert len(q)==4
same=lambda r:[(x['nonce'],x['latch'],x['allRangeDigests'],x['freshTextureReads'],x['mesh']) for x in r]
assert all(same(v)==same(next(iter(q.values()))) for v in q.values())
assert all(row['exactPoseAndTick'] for trial in q.values() for row in trial)
fault=next(v for k,v in rows.items() if k.endswith('fault'));assert fault['oldGpuFullAuditUnchanged'] and fault['poseTickUnchanged'] and fault['noSeal'] and fault['rejected']
def stats(which,metric):
 a=[v[metric] for k,r in q.items() if k.endswith(which) for v in r];assert len(a)==6
 return {'samples':a,'median':statistics.median(a),'max':max(a)}
res={k:{m:stats(k,m) for m in ['t','gap','physicsPrepareToSealMs']} for k in ['base','candidate']}
print(json.dumps(res,indent=2));(p/'measurement.json').write_text(json.dumps(res,indent=2))
# Guard floors defined before measuring: no material slowdown in either browser.
# No ratchet on individual noisy samples except frame max; require a clear median gain on Chromium.
a,b=res['base'],res['candidate'];assert b['t']['median']<=a['t']['median']*1.10+5
assert b['gap']['median']<=a['gap']['median']*1.10+16.7 and b['gap']['max']<=a['gap']['max']*1.15+16.7
if sys.argv[2]=='chromium':assert b['t']['median']<=a['t']['median']*.92 or b['gap']['median']<=a['gap']['median']*.92
