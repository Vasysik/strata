#!/usr/bin/env python3
"""Read-only presentation of exact official 004 archive. No generator invocation."""
import hashlib,json,sys,zipfile,shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
ARCHIVE_SHA='65795593acb2651c78384ebceceae6962204b95c201de03ae9c7b7b44e1ef051'
WORLD='347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b'
def sha(data): return hashlib.sha256(data).hexdigest()
def require(ok,msg):
    if not ok: raise ValueError(msg)
archive,out=map(Path,sys.argv[1:]); require(sha(archive.read_bytes())==ARCHIVE_SHA,'wrong source archive')
require(not out.exists() or not any(out.iterdir()),'output must be empty');out.mkdir(parents=True,exist_ok=True)
with zipfile.ZipFile(archive) as z:
    hashes=json.loads(z.read('hashes.json'));require(len(hashes)==144,'unexpected inventory count')
    for path,digest in hashes.items(): require(sha(z.read(path))==digest,'hash mismatch '+path)
    g=json.loads(z.read('history/history.json')); h=json.loads(z.read('history/handoff.json'));r=json.loads(z.read('history/records.json'))
    m=z.read('genesis/manifest.bin'); require(m==z.read('history/manifest.bin')==z.read('natural/manifest.bin'),'manifest mismatch')
    require(all(x['world']==WORLD for x in [g,h,r]) and bytes.fromhex(g['manifest'])==m==bytes.fromhex(h['manifest']),'world mismatch')
    require(g['selected_parcel']==h['parcel']==r['selected_parcel'] and g['selected_history']==h['history']==r['selected_history'],'parcel mismatch')
    require(len(g['terrain'])==512 and len(g['events'])==38 and [e['epoch'] for e in g['epochs']]==list(range(7)),'unexpected history')
    by_id={e['id']:e for e in g['events']};require(len(by_id)==38,'duplicate event')
    for e in g['events']:
        for p in e['predecessors']: require(p in by_id and (by_id[p]['epoch'],by_id[p]['stage'])<(e['epoch'],e['stage']),'invalid predecessor')
    require('adapter-fmt\t1' in z.read('history/diagnostics/strict-status.tsv').decode(),'strict status missing')
    require(len(h['engineered_tiles'])==4 and all(len(t['natural'])==len(t['surface'])==121 for t in h['engineered_tiles']),'tile shape')
    for path in z.namelist():
        if path.startswith('history/') and not path.endswith('/'):
            rel=Path(path).relative_to('history');require('..' not in rel.parts,'unsafe archive path');dst=out/'source'/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.read(path))
    for path in ['hashes.json','history-browser.log','history-nature-parity.json','record-hashes.tsv','gates.json','frozen-inputs.json']:
        (out/'source'/path).write_bytes(z.read(path))
    data=json.dumps({'history':g,'handoff':h},ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
    (out/'index.html').write_text((HERE/'atlas.html').read_text().replace('__DATA__',data),encoding='utf-8')
    receipt={'world':WORLD,'archive_sha256':ARCHIVE_SHA,'run':46761327919,'artifact':15547627902,'verified_source_hashes':len(hashes),'history_states':7,'events':38,'causal_edges':sum(len(e['predecessors']) for e in g['events']),'selected_parcel':h['parcel'],'strict_adapter_fmt':'FAIL (frozen source; diagnostic capture only)','index_sha256':sha((out/'index.html').read_bytes())}
    (out/'provenance.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
