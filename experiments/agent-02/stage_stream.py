"""Package exact official A03 engineered records for bounded A02 game streaming."""
import argparse,csv,hashlib,json,struct
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument("actual",type=Path);p.add_argument("output",type=Path);a=p.parse_args()
sha=lambda b:hashlib.sha256(b).hexdigest()
root=a.actual;out=a.output
h=json.loads((root/"hashes.json").read_text())
assert len(h)==220 and all(sha((root/n).read_bytes())==v for n,v in h.items())
manifest=(root/"genesis/manifest.bin").read_bytes()
world=sha(b"STRATA/world/C1\0"+manifest)
assert world==(root/"genesis/world-id.txt").read_text().strip()=="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
epoch=struct.unpack_from("<I",manifest,152)[0]
out.mkdir(parents=True,exist_ok=False);(out/"tiles").mkdir()
rows=[];tiles={}
for side in ("west","east"):
 raw=(root/"terrain"/f"{side}-1.bin").read_bytes()
 idx=list(csv.DictReader((root/"terrain"/f"{side}-1.csv").open()))
 assert len(idx)==1600 and len(raw)==1600*1057
 for i,r in enumerate(idx):
  x,z=int(r["cx"]),int(r["cz"]);record=raw[i*1057:(i+1)*1057]
  assert record[:2]==b"\x01\0" and record[2:34].hex()==world
  assert struct.unpack_from("<qqIB",record,34)==(x,z,epoch,1)
  assert sha(b"STRATA/record/C1\0"+struct.pack("<H",10)+record)==r["hash"]
  assert (x,z) not in tiles
  tiles[x,z]=struct.unpack_from("<121q",record,87)
  path=f"tiles/{x}_{z}.c1";(out/path).write_bytes(record)
  rows.append(dict(x=x,z=z,path=path,sourceHash=r["hash"]))
seams=0
for (x,z),v in tiles.items():
 if (x+1,z) in tiles:
  assert all(v[i*11+10]==tiles[x+1,z][i*11] for i in range(11));seams+=11
 if (x,z+1) in tiles:
  assert v[110:]==tiles[x,z+1][:11];seams+=11
assert len(rows)==3200
(out/"index.json").write_text(json.dumps(dict(schema="strata-a02-terrain-index-v1",worldId=world,epoch=epoch,tiles=rows),separators=(",",":")))
(out/"receipt.json").write_text(json.dumps(dict(worldId=world,artifact=15550447795,tiles=len(rows),seamSamples=seams,bytes=len(rows)*1057,indexSha256=sha((out/"index.json").read_bytes())),indent=2))
print(f"Verified {len(rows)} exact terrain records, {seams} adjacent seam samples")
