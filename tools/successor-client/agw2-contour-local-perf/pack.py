"""Private, byte-exact two-file substitution. No gameplay, physics, or finish source changes."""
import copy, hashlib, subprocess, sys, tempfile, zipfile
from pathlib import Path
src, project, dest = map(Path, sys.argv[1:])
sha=lambda b: hashlib.sha256(b).hexdigest()
root='STRATA-AGW2-local-dev/unified/'
mod=root+'player/west-unified-paving.mjs'
starter=root+'START_UNIFIED.py'
old='fa37cf4b1f1974dc1cbf5712ddbae7cccba2359ffd9581b05b58761a5a58ced4'
new='4e2963a582446fa5cc93a9f082fa38a2ab8a7f325c7f7ecac1cd3e201ef045f5'
assert sha(src.read_bytes())=='2e50b52e8d241e273a0c6f916edafce6d8f0e09b5286f1b71199e876f96bdc5f'
with tempfile.TemporaryDirectory() as td, zipfile.ZipFile(src) as z:
 p=Path(td)/'old'; q=p.with_name('new');p.write_bytes(z.read(mod))
 assert sha(p.read_bytes())==old and old.encode() in z.read(starter) and z.read(starter).count(old.encode())==1
 subprocess.run([sys.executable,'-B',project,p,q],check=True)
 assert sha(q.read_bytes())==new
 with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as zz:
  for i in z.infolist():
   b=z.read(i.filename)
   if i.filename==mod:b=q.read_bytes()
   if i.filename==starter:b=b.replace(old.encode(),new.encode())
   zz.writestr(copy.copy(i),b,compresslevel=6)
 with zipfile.ZipFile(dest) as zz:
  assert zz.namelist()==z.namelist() and len(set(z.namelist()))==len(z.namelist())
  assert [k for k in z.namelist() if z.read(k)!=zz.read(k)]==[starter,mod]
print(sha(dest.read_bytes()),dest.name)
