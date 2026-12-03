"""ELG1 source checkout tools/metro, original source zip, east TSV, output dir."""
import base64, json, sys
from pathlib import Path
src,zipfile,tsv,out=map(Path,sys.argv[1:]);sys.path.insert(0,str(src))
import export_dev_workshop_lifecycle_mesh as life
import export_dev_terrain_c1 as c1
raw=zipfile.read_bytes();s,t=life.load(raw,tsv.read_bytes())
terrain=c1.build(raw,(4,2,5,2),c1.producer_hash(Path(c1.__file__).parent))
out.mkdir(parents=True,exist_ok=True)
(out/'manifest.bin').write_bytes(base64.b64decode(terrain['manifest_b64'],validate=True))
for i,r in enumerate(terrain['chunks']):
    (out/f'tile-{i}.bin').write_bytes(base64.b64decode(r['record_b64'],validate=True))
    print(r['chunk'],r['raw_sha256'],r['c1_record_hash'])
for p in life.END:
    row=life.canonical(life.build(s,t,p))
    (out/(p+'.json')).write_bytes(row)
    print(p,len(row),life.sha256(row).hexdigest())
print('source centerline height and exact frontage',s['lots'][life.HOST][8],t.ground(50000,28750))
for p in life.END:
    fields=[(out/f).read_bytes() for f in ('manifest.bin','tile-0.bin','tile-1.bin',p+'.json')]
    (out/(p+'.elp')).write_bytes(b'ELP1'+b''.join(len(b).to_bytes(4,'little')+b for b in fields))
