"""Pack a staged private candidate deterministically; preserve every original WASM and old game."""
import hashlib,sys,zipfile
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);base=src.parent
with zipfile.ZipFile(dst,'w') as archive:
 for f in sorted(src.rglob('*')):
  if f.is_dir():continue
  name=f.relative_to(base).as_posix()
  if '__pycache__' in name or name.endswith('.pyc') or f.is_symlink():raise ValueError(name)
  info=zipfile.ZipInfo(name,date_time=(2026,12,3,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;archive.writestr(info,f.read_bytes())
print(hashlib.sha256(dst.read_bytes()).hexdigest(),dst.stat().st_size,dst.name)
