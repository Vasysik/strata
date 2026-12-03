import csv
import hashlib
import json
import shutil
import sys
import zipfile
from pathlib import Path

WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
ZIP="18c8ee70a47a4157d58a4aad0f99053408b01315e8b8328c5ddecfe82dc37c1f"

def sha(b):return hashlib.sha256(b).hexdigest()

if sys.argv[1]=="extract":
    archive,out=map(Path,sys.argv[2:])
    assert sha(archive.read_bytes())==ZIP
    out.mkdir()
    with zipfile.ZipFile(archive) as z:
        receipt=json.loads(z.read("hashes.json"))
        assert len(receipt)==240 and all(sha(z.read(p))==h for p,h in receipt.items())
        wanted=["genesis/manifest.bin","genesis/generator.txt","genesis/params.txt","terrain/approach-evidence.csv","history/diagnostics/nature/queries.bin","history/diagnostics/nature/queries.csv","history/diagnostics/nature/cells.csv","history/handoff.json"]
        wanted += [f"terrain/{r}-{l}.{ext}" for r in ("west","east") for l in (0,1) for ext in ("bin","csv")]
        for p in wanted:
            target=out/p;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(z.read(p))
        handoff=json.loads(z.read("history/handoff.json"))
        assert handoff["world"]==WORLD and len(handoff["grade_patches"])==6
        with (out/"lot-intents.csv").open("w") as f:
            f.write("parcel,min_x,min_z,max_x,max_z\n")
            for p in handoff["grade_patches"]:
                # Outward 10m grid support; no change to A04 actual footprint.
                rect=[p["min_x"]//1000*1000,p["min_z"]//1000*1000,-(-p["max_x"]//1000)*1000,-(-p["max_z"]//1000)*1000]
                f.write(p["parcel"]+","+",".join(map(str,rect))+"\n")
    print("240/240 original hashes")
elif sys.argv[1]=="catalog":
    out,producer,decoder=map(Path,sys.argv[2:])
    def read(name):
        return list(csv.DictReader((out/name).open()))
    tiles=[[int(t["layer"]),int(t["cx"]),int(t["cz"]),t["hash"],int(t["lod_bound_cm"])] for t in read("tiles.csv")]
    pages=[[int(p["layer"]),int(p["px"]),int(p["pz"]),int(p["bytes"]),p["hash"]] for p in read("pages.csv")]
    lod=[int(v) for line in (out/"lod-indices.csv").read_text().splitlines() for v in line.split(",")]
    assert len(tiles)==6400 and len(pages)==256
    assert sha(b"STRATA/world/C1\0"+(out/"manifest.bin").read_bytes())==WORLD
    # Compare every original byte to the page projection; no regenerate.
    for l in (0,1):
        for r,start in (("west",-40),("east",0)):
            raw=(producer/f"terrain/{r}-{l}.bin").read_bytes()
            for i in range(1600):
                x,z=start+i%40,i//40
                px,pz=x//5,z//5
                page=(out/f"pages/{l}_{px}_{pz}.bin").read_bytes()
                j=((z-pz*5)*5+x-px*5)*1057
                assert page[j:j+1057]==raw[i*1057:(i+1)*1057]
    doc=dict(schema="strata-a03-terrain-pages-v1",world=WORLD,epoch=6,bounds=[-40,0,40,40],tiles=tiles,pages=pages,lod=lod,producer_artifact=15549667377,producer_zip_sha256=ZIP)
    (out/"catalog.json").write_text(json.dumps(doc,separators=(",",":"))+"\n")
    shutil.copyfile(Path(__file__).with_name("terrain-stream.mjs"),out/"terrain-stream.mjs")
    shutil.copyfile(decoder,out/"records.mjs")
    shutil.copyfile(producer/"genesis/generator.txt",out/"generator.txt")
    shutil.copyfile(producer/"genesis/params.txt",out/"params.txt")
    shutil.copyfile(producer/"history/handoff.json",out/"handoff.json")
    shutil.copyfile(producer/"history/diagnostics/nature/cells.csv",out/"cells.csv")
    receipt={str(p.relative_to(out)):sha(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}
    (out/"SHA256SUMS.json").write_text(json.dumps(receipt,indent=2)+"\n")
    print("6400/6400 original C1 byte equality;",len(receipt),"package hashes")
else:raise ValueError("mode")
