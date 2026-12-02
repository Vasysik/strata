"""Reproduce the two byte-exact inputs; ARCHIVE TSV C1_TERRAIN A05_TOOLS OUTPUT."""
import base64, json, sys
from pathlib import Path
src,assign,terrain,tools,out=map(Path,sys.argv[1:])
sys.path.insert(0,str(tools))
from export_dev_new_west_houses import build,canonical,sha,open_ensemble
inputs=(src.read_bytes(),assign.read_bytes(),(tools/'agc2-cluster-index.json').read_bytes())
ensemble=build(*inputs)
assert sha(canonical(ensemble))=='a0cfbcc8b19a9982e9096292bc2cbb8f12402bbc6b0764f40041452b279ebdca'
loader=open_ensemble(*inputs)[-1]
t=json.loads(terrain.read_bytes()); c=next(x for x in t['chunks'] if x['chunk']==[-10,5])
out.mkdir(exist_ok=True,parents=True)
(out/'manifest.bin').write_bytes(base64.b64decode(t['manifest_b64'],validate=True))
(out/'host.bin').write_bytes(base64.b64decode(c['record_b64'],validate=True))
for h,pin in zip(ensemble['houses'],('cf9622f9b3c031dac27eafbcbba38295dc633e42564927e66cf66c42a5e806f5','84b9e898445bd5bbc275f447b51ffa0de058308606b7ab5d5ab9d673696756a2')):
    assert sha(canonical(h))==pin
    p=h['parcel_id']; b=loader(p)[0]
    assert sha(canonical(b)) == h['base_raw_sha256']
    (out/(p[:4]+'-base.json')).write_bytes(canonical(b))
    (out/(p[:4]+'-house.json')).write_bytes(canonical(h))
