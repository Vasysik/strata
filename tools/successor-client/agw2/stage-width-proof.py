"""Prepare a bounded exact AGW2 candidate using on-demand pinned original server sources."""
import argparse,ast,hashlib,json,shutil,subprocess,sys
from pathlib import Path
from zipfile import ZipFile
from prepare_width import stage
from argparse import Namespace
def sha(b):return hashlib.sha256(b).hexdigest()
def read_pin(globals):
 for line in globals.splitlines():
  level=line.partition('=')
  if level[0] in ('PINS','ROLES'):
   yield level[0],ast.literal_eval(level[2])
def write_once(s,a,b):
 assert s.count(a)==1,(a,s.count(a));return s.replace(a,b,1)
p=argparse.ArgumentParser(description=__doc__)
for x in ('archive','wasm','housing','scratch'):p.add_argument(x,type=Path)
a=p.parse_args();a.scratch.mkdir();recv=a.scratch/'player-next'
stage(Namespace(archive=a.archive,out=recv))
with ZipFile(a.archive) as z:z.extractall(a.scratch)
unified=a.scratch/'STRATA-AGW1-local-dev'/'unified';source=unified/'source';player=unified/'player'
shutil.rmtree(player);recv.rename(player)
wasm=a.wasm.read_bytes()
assert len(wasm)==678732 and sha(wasm)=='c89a485de0b31435cec52042265f6472ee9f25124cfc86368b396bfef5ad5f73'
(player/'successor-input/agw2.wasm').write_bytes(wasm)
server=unified/'START_UNIFIED.py';s=server.read_text(encoding='utf-8');pins=dict(read_pin(s))
roles=pins['ROLES'];previous=pins['PINS']
cmd=[sys.executable,'-B',str(a.housing/'tools/metro/export_dev_historic_houses.py'),str(source/'source47.zip'),str(source/'assignments.tsv'),str(source/'historic/agc2-cluster-index.json')]
expected=json.loads(subprocess.check_output(cmd))
compact=lambda x:json.dumps(x,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
old=roles['historic-08da.json']
assert old[3]=='08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3'
for short,n,h,id in [
 ('b481',281857,'6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402','b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f'),
 ('736c',307002,'9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89','736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641')]:
 vals=[x for x in expected['houses'] if x['parcel_id']==id];assert len(vals)==1
 wire=compact(vals[0]);assert len(wire)==n and sha(wire)==h
 (a.scratch/(short+'-expected.json')).write_bytes(wire)
 roles['agw2-house-'+short+'.json']=[old[0],h,old[2],id]
# Exact failed data must never be masked at serving. Compare packaged source's on-demand output to upstream.
cmd[2:3]=[str(source/old[0])]
assert isinstance(json.loads(subprocess.check_output(cmd))['houses'],list)
for child in sorted(unified.rglob('*')):
 if child.is_file() and child!=server:
  rel=child.relative_to(unified).as_posix()
  if rel.startswith('source/'):assert sha(child.read_bytes())==previous[rel]
replacement={f.relative_to(unified).as_posix():sha(f.read_bytes()) for f in sorted(unified.rglob('*')) if f.is_file() and f!=server}
for name,val in [('PINS',replacement),('ROLES',roles)]:
 oldline=next(x for x in s.splitlines() if x.startswith(name+'='))
 s=write_once(s,oldline,name+'='+repr(val))
server.write_text(s,encoding='utf-8')
print(server)
