"""Create a receipt for the exact A05 grammar checkout, never a world generator."""
from pathlib import Path
import hashlib
import subprocess
import sys

root = Path(sys.argv[1]).resolve()
sha = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
assert sha == "30b7557e287988408071870514564a3f9a379524"
paths = subprocess.check_output(
    ["git", "-C", str(root), "ls-files", "crates/strata-architecture/Cargo.toml",
     "crates/strata-architecture/src"], text=True).splitlines()
assert paths and len(paths) == len(set(paths))
print("STRATA-CITY-GRAMMAR-DEV1")
print("commit=" + sha)
for name in sorted(paths):
    path = root / name
    assert path.is_file() and not path.is_symlink()
    raw = path.read_bytes()
    assert raw == subprocess.check_output(["git", "-C", str(root), "show", sha + ":" + name])
    print(hashlib.sha256(raw).hexdigest() + "  " + name)
