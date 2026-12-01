"""Verify every actual generated tile and frozen selected record; no fixture substitute."""
import csv,hashlib,json,struct,sys
from pathlib import Path
terrain,upstream,out=map(Path,sys.argv[1:])
world=(upstream/"genesis/world-id.txt").read_text().strip()
assert (terrain/"manifest.bin").read_bytes()==(upstream/"genesis/manifest.bin").read_bytes()
index={}
for layer in (0,1):
    for name in ("west","east"):
        raw=(terrain/f"{name}-{layer}.bin").read_bytes()
        rows=list(csv.DictReader((terrain/f"{name}-{layer}.csv").read_text().splitlines()))
        assert len(raw)==1600*1057 and len(rows)==1600
        if layer==0:
            assert raw==(upstream/"natural"/f"{name}-0.bin").read_bytes()
            assert (terrain/f"{name}-0.csv").read_bytes()==(upstream/"natural"/f"{name}-0.csv").read_bytes()
        for i,row in enumerate(rows):
            record=raw[i*1057:(i+1)*1057]
            cx,cz=struct.unpack_from("<qq",record,34)
            assert record[2:34].hex()==world and record[54]==layer
            assert (cx,cz)==(int(row["cx"]),int(row["cz"]))
            assert hashlib.sha256(b"STRATA/record/C1\0\x0a\0"+record).hexdigest()==row["hash"]
            assert (layer,cx,cz) not in index
            index[layer,cx,cz]=record
assert len(index)==6400
count=0
for row in json.loads((upstream/"history/records.json").read_text())["tiles"]:
    record=(upstream/"history"/row["file"]).read_bytes()
    cx,cz=struct.unpack_from("<qq",record,34)
    assert record==index[record[54],cx,cz]
    count+=1
assert count==8
for layer in (0,1):
    for z in range(40):
        a=struct.unpack_from("<121q",index[layer,-1,z],87)
        b=struct.unpack_from("<121q",index[layer,0,z],87)
        assert all(a[r*11+10]==b[r*11] for r in range(11))
rows=list(csv.DictReader((terrain/"approach-evidence.csv").read_text().splitlines()))
assert len(rows)==239
assert max(int(row["error_cm"]) for row in rows)<=5
assert (terrain/"triangles.bin").read_bytes()==(upstream/"natural/triangles.bin").read_bytes()
out.write_text(json.dumps({"world":world,"tiles":len(index),"natural_byte_equal":3200,"selected_byte_equal":count,"approach_rows":len(rows),"max_error_cm":max(int(row["error_cm"]) for row in rows),"both_layer_seams":True},indent=2))
