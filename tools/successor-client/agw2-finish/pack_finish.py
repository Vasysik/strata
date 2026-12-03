"""Reproducibly package the private candidate, with immutable prior control and physical entry points."""
import argparse,hashlib,zipfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('stage',type=Path);p.add_argument('old',type=Path);p.add_argument('out',type=Path);a=p.parse_args()
def sha(b):return hashlib.sha256(b).hexdigest()
assert sha(a.old.read_bytes())=='8779d1a9e773b36f7a93a3f7e79fa8562170ed4c28f739ebbcbe4370c260e161'
root='STRATA-AGW2-local-dev/'
with zipfile.ZipFile(a.old) as older:
 for n in older.namelist():
  if n.endswith('/'):continue
  name=n.removeprefix(root);q=a.stage/name
  if name.startswith('STRATA-HEN3-local-dev/') or name.endswith('.wasm') or name=='START.py' or name.startswith('unified/source/'):
   assert q.read_bytes()==older.read(n),name
with zipfile.ZipFile(a.out,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for f in sorted(a.stage.rglob('*')):
  if f.is_dir():continue
  rel=f.relative_to(a.stage).as_posix()
  assert not f.is_symlink() and '__pycache__' not in rel and not rel.endswith('.pyc') and not (rel.startswith('unified/player/successor-input/') and 'finish-' in rel)
  e=zipfile.ZipInfo(root+rel,date_time=(2026,12,3,0,0,0));e.compress_type=zipfile.ZIP_DEFLATED;z.writestr(e,f.read_bytes())
print(sha(a.out.read_bytes()),a.out,a.out.stat().st_size)
