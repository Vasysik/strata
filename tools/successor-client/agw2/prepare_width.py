"""Scoped modifications of exact Windows-corrected West browser app in a separate proof root."""
import argparse,hashlib,shutil
from pathlib import Path,PurePosixPath
from zipfile import ZipFile
BASE='673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984'
def replace(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
def stage(a):
 assert hashlib.sha256(a.archive.read_bytes()).hexdigest()==BASE
 a.out.mkdir(parents=True)
 prefix='STRATA-AGW1-local-dev/unified/player/'
 with ZipFile(a.archive) as z:
  for row in z.infolist():
   if row.is_dir() or not row.filename.startswith(prefix):continue
   n=row.filename.removeprefix(prefix)
   assert not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts
   dest=a.out/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(row))
 here=Path(__file__).parent
 for n in ['west-source-v2.mjs','west-projection-v2.mjs','west-runtime-v2.mjs','west-fixed-houses.mjs','west-handoffs-v2.mjs']:shutil.copyfile(here/n,a.out/n)
 for name,marker,val in [
 ('successor-entry.mjs',"import('./west-unified-runtime.mjs')","import('./west-runtime-v2.mjs')"),
 ('render/records.mjs','const {projectWestUnified}=await import("../west-unified-projection.mjs");\n        return projectWestUnified(w,spec.westUnified,projectScene);','const {projectWestUnified}=await import("../west-projection-v2.mjs");\n        return projectWestUnified(w,spec.westUnified,projectScene);'),
 *[(n,'dev-city-successor-agw1','dev-city-successor-agw2') for n in ['s1-app.mjs','city-runtime.mjs','runtime.mjs']]]:
  p=a.out/name;p.write_text(replace(p.read_text(encoding='utf-8'),marker,val),encoding='utf-8')
 # Suppress the exact released indoor-neighbor churn without weakening any GPU digest check.
 p=a.out/'successor-agc2-runtime.mjs';s=p.read_text(encoding='utf-8')
 for before,after in [
  ('function candidateFor(x,moveX)','function candidateFor(x,moveX,moveZ)'),
  ('profile.candidate(active.west,x,moveX)','profile.candidate(active.west,x,moveX,fn.read(2),fn.read(23),fn.read(3),moveZ)'),
  ('function inTransferRange(from,to,x)','function inTransferRange(from,to,x,moveX,moveZ)'),
  ('profile.inTransferRange(from,to,x)','profile.inTransferRange(from,to,x,fn.read(2),fn.read(23),fn.read(3),moveX,moveZ)'),
  ('function tryTransfer(x,moveX)','function tryTransfer(x,moveX,moveZ)'),
  ('const wanted=candidateFor(x,moveX);','const wanted=candidateFor(x,moveX,moveZ);'),
  ('inTransferRange(active.west,latest.west,x)','inTransferRange(active.west,latest.west,x,moveX,moveZ)'),
  ('tryTransfer(feet()[0],sample.x);','tryTransfer(feet()[0],sample.x,sample.z);'),
  ('  if(latest&&latest.west!==wanted){renderer.abortScene(latest.revision);latest=null;}',
   "  if(wanted===null)return; // one prepared neighbor remains reusable across neutral/indoor frames\n  if(latest&&latest.west!==wanted){renderer.abortScene(latest.revision);latest=null;}")]:
  s=replace(s,before,after)
 p.write_text(s,encoding='utf-8')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for n in ['archive','out']:p.add_argument(n,type=Path)
 stage(p.parse_args())
