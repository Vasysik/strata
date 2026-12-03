"""Stage a bounded, loopback-only experiment, never a release or default city."""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import sys,shutil
here=Path(__file__).parent
inp,wasm,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
pins={'continue.elp':'19ea16a81c6d433851d5aa872b2a64a71d236cfa8463a69afc88986f4c9d9f49',
 'freeze-annex.elp':'7fa22c44955be88cdde028a3d473cf7487ee4049faf73cc3b1e6764d52d10d74',
 'retire.elp':'fff1b1e2f2261d5b5827abe986d79726064c3fc14908dc4b3445a09475554949'}
def must(v): 
 if not v:raise ValueError('ELG1 source mismatch')
for f in ('index.html','walk.mjs','gpu.mjs','scene.mjs','s1-input.mjs'):shutil.copyfile(here/f,out/f)
must(sha256((out/'s1-input.mjs').read_bytes()).hexdigest()=='409a368fd2869a62a0a151e7466d094d564e69b39452d070bb22a0416f294e50')
shutil.copyfile(wasm,out/'live.wasm')
def put(name,data):must(sha256(data).hexdigest()==pins[name]);(out/name).write_bytes(data)
if inp.is_dir():
 for name in pins:put(name,(inp/name).read_bytes())
else:
 with ZipFile(inp) as z:
  must(sorted(z.namelist())==sorted(pins));must(all(x.file_size<160000 for x in z.infolist()))
  for name in pins:put(name,z.read(name))
