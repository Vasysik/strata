"""Write complete artifact checksums after all log writers have exited."""
import hashlib
import json
import sys
from pathlib import Path
root=Path(sys.argv[1]).resolve()
root.mkdir(parents=True,exist_ok=True)
assert not any(p.is_symlink() for p in root.rglob("*"))
receipt=root/"hashes.json"
files=sorted(p for p in root.rglob("*") if p.is_file() and p!=receipt)
hashes={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
receipt.write_text(json.dumps(hashes,indent=2,sort_keys=True)+"\n")
assert all(hashlib.sha256((root/p).read_bytes()).hexdigest()==h for p,h in hashes.items())
print(f"Final artifact checksums: {len(hashes)}/{len(hashes)} verified")
