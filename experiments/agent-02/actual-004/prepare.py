"""Read-only evidence staging for official 004; no generator or renderer substitution."""
import csv,hashlib,json,shutil,struct,sys
from pathlib import Path
root=Path(sys.argv[1]); phys=Path(sys.argv[2]); a02=Path(sys.argv[3]); src=Path(sys.argv[4]); out=Path(sys.argv[5])
sha=lambda b:hashlib.sha256(b).hexdigest()
world="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
h=json.loads((root/"hashes.json").read_text())
assert len(h)==220 and all(sha((root/k).read_bytes())==v for k,v in h.items())
assert (root/"genesis/world-id.txt").read_text().strip()==world
assert (phys/"source.txt").read_text().strip()=="4ac9fbedb9dda0d44d030525a0b390267f3db0e2"
assert sha((phys/"physics-site/strata_a07_controller.wasm").read_bytes())=="06cd95de5264498c5f9e1c120ab83ad1bf3b056adc0de470ea5670539ab421fb"
assert sha((phys/"native/a07-trace.csv").read_bytes())=="ead73585db0a3a57ef51b2a29de0b189a09f0819afabf7f1881e81625557fdee"
assert sha((phys/"chromium/a07-s1-route.csv").read_bytes())=="ec1a7cec0d175ba07635200002af814dfec3b0b9b018704b337d6d0a829f18f1"
assert (phys/"chromium/a07-s1-route.csv").read_bytes()==(phys/"wasm/a07-s1-route.csv").read_bytes()
assert (phys/"native/renderer-sources-native.json").read_bytes()==(root/"building/renderer-sources-native.json").read_bytes()
m=json.loads((a02/"build.json").read_text())
assert m["source"]=="18a398a3ff513790b8057f233fba9f854c0cb143"
for k,v in m["files"].items(): assert sha((a02/k).read_bytes())==v
assert sha((a02/"strata_a02.wasm").read_bytes())=="3147fb5a2a7c21654eef3a0b60bf4c93180d447d54a1350329e5838d605cac75"
for k in ["renderer.js","records.mjs"]: assert (a02/k).read_bytes()==(src/k).read_bytes()
out.mkdir(parents=True,exist_ok=False)
# The frozen geometry is never edited. Supply exact new native trace to a copy.
b=out/"building"; shutil.copytree(root/"building",b)
for k in ["a07-trace.csv","route-status.txt","contact-events.csv"]: shutil.copyfile(phys/"native"/k,b/k)
expected=[]
for row in csv.DictReader((b/"mesh-batches.csv").open()):
    raw=(b/row["gpu_material"]).read_bytes()
    record=(b/row["record"]).read_bytes()
    assert sha(b"STRATA/record/C1\0"+struct.pack("<H",6)+record)==row["mesh_hash"]
    assert record[50:82].hex()==row["source_hash"]
    count=int(row["indices"]); assert len(raw)==count*28
    materials={}
    for k in range(24,len(raw),28):
        v=struct.unpack_from("<f",raw,k)[0];assert int(v)==v and 1<=v<=6
        materials[str(int(v))]=materials.get(str(int(v)),0)+1
    expected.append(dict(kind=4 if row["kind"]=="building" else 10,sourceHash=row["source_hash"],origin=[row["origin_"+k] for k in "xyz"],count=count,sha256=sha(raw),materials=materials))
assert len(expected)==6 and sum(e["kind"]==10 for e in expected)==4
(out/"independent-batches.json").write_text(json.dumps(dict(worldId=world,batches=expected,meshBytes=sum(e["count"]*28 for e in expected)),indent=2))
print("Verified 220 original hashes, approved runtime traces, exact A02 WASM and six independent mesh ranges.")