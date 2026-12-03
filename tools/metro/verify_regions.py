"""Shared context and source edge checks on generated adjacent regions."""
import json,sys,struct
from pathlib import Path
p=Path(sys.argv[1])
regions={}
for d in sorted(p.iterdir()):
    if not d.is_dir():continue
    rows=[s.split("\t") for s in (d/"metro.tsv").read_text().splitlines()]
    h=rows[0];key=(int(h[3]),int(h[4]))
    gates={int(r[1]):r[2] for r in rows if r[0]=="G"}
    raw=(d/"nature.bin").read_bytes()
    assert len(raw)==53860 and raw[:8]==b"STRNATD1"
    assert struct.unpack_from("<qq",raw,44)==(key[0]*400000,key[1]*400000)
    assert h[1]==raw[8:40].hex()
    regions[key]=(h,gates,raw,json.loads((d/"metrics.json").read_text()))
assert len(regions)==4 and len({v[0][2] for v in regions.values()})==1
edge_cells=0
for (x,z),(h,g,raw,m) in regions.items():
    for dx,dz,s,t in [(1,0,1,0),(0,1,3,2)]:
        other=regions.get((x+dx,z+dz))
        if other is None:continue
        assert g.get(s)==other[1].get(t),"shared edge gate mismatch"
        for i in range(41):
            a=i*41+40 if dx else 40*41+i
            b=i*41 if dx else i
            assert raw[68+a*32:68+(a+1)*32]==other[2][68+b*32:68+(b+1)*32]
            edge_cells+=1
assert edge_cells>=82
result={"regions":len(regions),"shared_source_cells":edge_cells,"context":next(iter(regions.values()))[0][2],"metrics":{str(k):v[3] for k,v in regions.items()},"scope":"producer data; no playable city"}
(p/"region-audit.json").write_text(json.dumps(result,indent=2,sort_keys=True)+"\n")
print(json.dumps(result,indent=2))
