"""Byte-only handoff check; GPU readback remains mandatory in the actual game."""
import hashlib,json,sys
from pathlib import Path
r,m=map(Path,sys.argv[1:])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
report=json.loads((r/"build.json").read_text())
assert len(report["files"])==16
for name,h in report["files"].items():assert digest(r/name)==h,name
expected={"albedo.rgba":"e7d79f3c0dd6214c263852108d02edd333c7d83466939719a1db496367b85070","roughness.r8":"c8f1fba2d86c0c06f8a21a2a15cef78349fe5e3d21cdf6ee4cb783990710f82c","acoustics.json":"f22efb3a7a5e3a90e929daf9cb663f17101617915322d658264b8e1e6d4e2fc3"}
for name,h in expected.items():assert digest(m/name)==h,name
for name in ("albedo.rgba","roughness.r8","manifest.bin"):assert (m/name).read_bytes()==(r/"data"/name).read_bytes(),name
print("16 A02 staged hashes and actual A06 atlas/acoustics checked; NOT GPU PASS")
