"""Verify the frozen official 004 inputs and the approved physical successor.
No world generation or source modifications."""
import hashlib,json,sys
from pathlib import Path
from shutil import copyfile
a,p,e=map(Path,sys.argv[1:])
def digest(f):return hashlib.sha256(f.read_bytes()).hexdigest()
world="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
plan="5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1"
hashes=json.loads((a/"hashes.json").read_text())
assert len(hashes)==220
for name,h in hashes.items():assert digest(a/name)==h,name
assert digest(a/"building/physics-scene.json")=="dc02a6022a4b9971466b76b1785fb26c1ad23ccf9dec4bebf5511b7e61dfa785"
assert (a/"genesis/world-id.txt").read_text().strip()==world
assert (p/"source.txt").read_text().strip()=="4ac9fbedb9dda0d44d030525a0b390267f3db0e2"
assert digest(p/"physics-site/strata_a07_controller.wasm")=="06cd95de5264498c5f9e1c120ab83ad1bf3b056adc0de470ea5670539ab421fb"
for mode in ("native","wasm","chromium"):assert (p/f"{mode}-exit.txt").read_text().strip()=="0"
for mode in ("wasm","chromium"):
    s=json.loads((p/mode/"a07-s1-result.json").read_text())
    assert s["ok"] and s["worldId"]==world and s["sourceHash"]==plan and s["reached"]==544
    assert s["last"]["tick"]=="9328" and s["last"]["recoveries"]==s["last"]["droppedEvents"]=="0"
assert (a/"building/renderer-sources-native.json").read_bytes()==(p/"native/renderer-sources-native.json").read_bytes()
assert json.loads((p/"parity-cpu-diagnostic.json").read_text())["passed"]
assert (a/"building/physics-scene.json").read_bytes()==(p/"physics.json").read_bytes()
for name in ("route-status.txt","a07-trace.csv","contact-events.csv"):
    copyfile(p/"native"/name,a/"building"/name)
(e/"input-receipt.json").write_text(json.dumps({"world":world,"plan":plan,"geometry_artifact":15550447795,"physics_artifact":15551618915,"frozen_hashes":len(hashes),"native_trace_sha256":digest(p/"native/a07-trace.csv"),"runtime":"4ac9fbedb9dda0d44d030525a0b390267f3db0e2","strict_history":"FAIL frozen adapter-fmt; diagnostic alpha only","network":False},indent=2))
