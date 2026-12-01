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
for name,h in {
    "scene.as07":"65ef09e7b288a8101e97e1ba454cccab0c2148111d4729393c530cc865fe6605",
    "physics-site/scene.mjs":"a121c95370c83022b6c6235b7f143c754d777ea270cd96a5db04f0e3529db765",
    "native/a07-trace.csv":"ead73585db0a3a57ef51b2a29de0b189a09f0819afabf7f1881e81625557fdee",
    "native/route-status.txt":"c2c7dba94dbfaf58d4389f3fb81d186fbd50983aecbd4b4d94dd3fd35df06f79",
    "native/contact-events.csv":"60f0029760cfda4175c1fce2a2e1440481bc1a84aac13caef18f22547545604a"
}.items(): assert digest(p/name)==h,name
# The physics.json in A07 artifact is a separate legacy smoke, NOT the actual scene.
import subprocess
subprocess.run(["node","--input-type=module","-e",'''
import {readFileSync as read} from "node:fs";
import {pathToFileURL} from "node:url";
import {resolve} from "node:path";
const [a,p]=process.argv.slice(1);
const {packScene}=await import(pathToFileURL(resolve(p,"physics-site/scene.mjs")));
const actual=packScene(JSON.parse(read(resolve(a,"building/physics-scene.json"))),JSON.parse(read(resolve(a,"building/renderer-sources-native.json"))));
if(!Buffer.from(actual).equals(read(resolve(p,"scene.as07"))))throw Error("actual AS07 mismatch");
console.log("335500B exact physical packet verified");
''',str(a),str(p)],check=True)
for name in ("route-status.txt","a07-trace.csv","contact-events.csv"):
    copyfile(p/"native"/name,a/"building"/name)
(e/"input-receipt.json").write_text(json.dumps({"world":world,"plan":plan,"geometry_artifact":15550447795,"physics_artifact":15551618915,"frozen_hashes":len(hashes),"native_trace_sha256":digest(p/"native/a07-trace.csv"),"runtime":"4ac9fbedb9dda0d44d030525a0b390267f3db0e2","strict_history":"FAIL frozen adapter-fmt; diagnostic alpha only","network":False},indent=2))
