#!/usr/bin/env python3
"""Import only actual verified 004 terrain/history, not successor outputs."""
import hashlib, json, re, sys, zipfile
from collections import defaultdict, deque
from pathlib import Path
WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
ARCHIVE = "65795593acb2651c78384ebceceae6962204b95c201de03ae9c7b7b44e1ef051"
def sha(b):
    return hashlib.sha256(b).hexdigest()
archive, out = map(Path, sys.argv[1:])
assert sha(archive.read_bytes()) == ARCHIVE
out.mkdir(parents=True, exist_ok=False)
with zipfile.ZipFile(archive) as z:
    sums = json.loads(z.read("hashes.json"))
    assert len(sums) == 144
    for p, h in sums.items():
        assert sha(z.read(p)) == h, p
    history = json.loads(z.read("history/history.json"))
    report = json.loads(z.read("history/diagnostics/first.json"))
    assert history["world"] == report["world"] == WORLD
    assert z.read("genesis/manifest.bin") == z.read("history/manifest.bin") == z.read("natural/manifest.bin")
    for p in ["manifest.bin", "generator.txt", "params.txt"]:
        (out/p).write_bytes(z.read("genesis/"+p))
    log = z.read("history/diagnostics/first.log").decode()
    nodes = set()
    for x, y, status in re.findall(r"A04_CELL x=(-?\d+) z=(-?\d+).*?status=(\S+)", log):
        if status == "eligible":
            nodes.add((int(x),int(y)))
    assert len(nodes) == 396
    edges = defaultdict(set)
    for x, y, xx, yy, status in re.findall(r"A04_EDGE a=\((-?\d+), (-?\d+)\) b=\((-?\d+), (-?\d+)\).*?status=(\S+)", log):
        if status in ("rail-rise", "road-and-rail"):
            a,b=(int(x),int(y)),(int(xx),int(yy))
            edges[a].add(b)
            edges[b].add(a)
    def reachable(start):
        seen={start}
        queue=deque([start])
        while queue:
            for n in edges[queue.popleft()]:
                if n not in seen:
                    seen.add(n);queue.append(n)
        return seen
    lines=[]
    inputs=[]
    for i, site in enumerate(history["sites"]):
        reached=reachable(tuple(site))
        eligible=[p for p in nodes & reached if p[0]//16 == i-1]
        ore=report["regions"][str(i-1)]["deposit_units"]
        inputs.append({"town":i,"origin_cm":[25000*v for v in site],"reachable_eligible_cells":len(eligible),"source_region_deposit":ore})
        lines.append("\t".join(map(str,["T",i,site[0]*25000,site[1]*25000,len(eligible),ore])))
    for label, route in [("R",history["trunk"]),("L",history["rail"])]:
        lines.extend(f"{label}\t{x*25000}\t{y*25000}" for x,y in route["cells"])
    (out/"input.tsv").write_text("\n".join(lines)+"\n")
    receipt={"status":"development-only","source_world":WORLD,"archive_sha256":ARCHIVE,"verified_source_files":len(sums),"towns":inputs,"trunk_cm":[[x*25000,y*25000] for x,y in history["trunk"]["cells"]],"rail_cm":[[x*25000,y*25000] for x,y in history["rail"]["cells"]],"frozen_adapter_fmt":"FAIL"}
    (out/"input.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    print(json.dumps(receipt,indent=2))
