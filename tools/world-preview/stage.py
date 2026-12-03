"""Read-only STRATA 004 preview packager; no generation."""
import csv, hashlib, json, shutil, struct, sys, zipfile
from pathlib import Path
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
PLAN="5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1"
PINS={
 "world":(15550447795,"e79beed79dbd7f0f5860160147e725444d0030b35315b3565ea49290e097bf83"),
 "route":(15551618915,"b05734ba2a207e42fcccf5bbffa46a4f14cf4ada993681d2f59a7ea2ab236c2e"),
 "render":(15544121212,"fb01779eaf6d785e8958956eb1db43eab33e9ea9c592c2cd349cb77aa437c34c"),
 "terrain-preview":(15554381387,"88e67ca490dac5ecadb331eae7de5ee4cb67c7888d5b869a02b2a2198df346b6"),
 "history-preview":(15554306207,"0b1e3c6acba3543a9ebc4d303b9147a9d02e081083548eebb93ec20d2069b934")}
HERE=Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def dump(p,v):p.write_text(json.dumps(v,indent=2)+"\n")
def domain(name,b):return sha(name.encode()+b"\0"+b)
def rec(kind,b,h):
    assert b[:2]==b"\1\0" and b[2:34].hex()==WORLD
    assert domain("STRATA/record/C1",struct.pack("<H",kind)+b)==h
def archive(root,name):
    aid,h=PINS[name];p=root/(name+".zip")
    assert sha(p.read_bytes())==h,(name,"archive digest")
    z=zipfile.ZipFile(p)
    assert len(set(z.namelist()))==len(z.namelist())
    assert sum(x.file_size for x in z.infolist())<150_000_000
    assert all(not Path(n).is_absolute() and ".." not in Path(n).parts for n in z.namelist())
    return z
def main():
    root,out=map(lambda p:Path(p).resolve(),sys.argv[1:])
    assert out.parts[-2:]==("preview","004"),"preview publication path"
    site=out.parent.parent
    assert not any(p.is_symlink() for p in site.rglob("*"))
    before={p.relative_to(site).as_posix():sha(p.read_bytes()) for p in site.rglob("*") if p.is_file()}
    out.mkdir(parents=True,exist_ok=False)
    w=archive(root,"world");route=archive(root,"route");render=archive(root,"render")
    tp=archive(root,"terrain-preview");hp=archive(root,"history-preview")
    hashes=json.loads(w.read("hashes.json"));assert len(hashes)==220
    for name,h in hashes.items():assert sha(w.read(name))==h,name
    assert route.read("source.txt").decode().strip()=="4ac9fbedb9dda0d44d030525a0b390267f3db0e2"
    assert render.read("source.txt").decode().strip()=="18a398a3ff513790b8057f233fba9f854c0cb143"
    def take(z,name,dest):
        p=out/dest;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(name))
    for name in w.namelist():
        if name.startswith(("terrain/","history/")) and "/diagnostics/" not in name and not name.endswith("/"):
            first,rest=name.split("/",1);take(w,name,first+"-original/"+rest)
    # Copy complete independently tested A03/A04 packages, including source
    # bytes and receipts. Check same-world provenance and exact canonical inputs.
    terrain_receipt=json.loads(tp.read("SHA256SUMS.json"))
    assert len(terrain_receipt)==36 and set(terrain_receipt)==set(tp.namelist())-{"SHA256SUMS.json"}
    for n,h in terrain_receipt.items():assert sha(tp.read(n))==h,n
    history_receipt={}
    for line in hp.read("SHA256SUMS.preview").decode().splitlines():
        h,n=line.split(None,1);n=n.removeprefix("./")
        assert n not in history_receipt;history_receipt[n]=h
    assert len(history_receipt)==90 and set(history_receipt)==set(hp.namelist())-{"SHA256SUMS.preview"}
    for n,h in history_receipt.items():assert sha(hp.read(n))==h,n
    assert json.loads(tp.read("preview-receipt.json"))["world"]==WORLD
    assert json.loads(hp.read("provenance.json"))["world"]==WORLD
    assert tp.read("source/genesis/manifest.bin")==hp.read("source/manifest.bin")==w.read("building/manifest.bin")
    assert tp.read("source/history/selected-parcel.bin")==hp.read("source/selected-parcel.bin")==w.read("history/selected-parcel.bin")
    for region in ("west","east"):
        for layer in (0,1):
            n=f"terrain/{region}-{layer}.bin";assert tp.read("source/"+n)==w.read(n)
    for n in ("history.json","handoff.json","records.json"):
        assert hp.read("source/"+n)==w.read("history/"+n),n
    for z,folder in [(tp,"terrain"),(hp,"history")]:
        for n in z.namelist():take(z,n,folder+"/"+n)
    for n in w.namelist():
        if n.startswith("building/") and not n.endswith("/"):
            take(w,n,n)
    # Fail before browser startup if any immutable building file is omitted.
    building_names={n for n in w.namelist() if n.startswith("building/") and not n.endswith("/")}
    assert len(building_names)>40
    assert {p.relative_to(out).as_posix() for p in (out/"building").rglob("*") if p.is_file()}==building_names
    for n in building_names:assert sha((out/n).read_bytes())==hashes[n],n
    for name in ["native/a07-trace.csv","native/contact-events.csv","native/route-status.txt","native/renderer-sources-native.json","parity-cpu-diagnostic.json"]:
        take(route,name,"route/"+name)
    assert w.read("building/renderer-sources-native.json")==route.read("native/renderer-sources-native.json")
    status=route.read("native/route-status.txt").decode()
    assert all(name+": PASS" in status for name in ["street","entry","stairs","apartment","return"])
    manifest=w.read("building/manifest.bin");assert len(manifest)==160 and domain("STRATA/world/C1",manifest)==WORLD
    assert manifest==w.read("terrain/manifest.bin")==w.read("history/manifest.bin")
    building=w.read("building/building.c1");rec(4,building,PLAN)
    scene=json.loads(w.read("building/physics-scene.json"));cat=json.loads(w.read("building/renderer-sources-native.json"))
    assert scene["worldId"]==cat["worldId"]==WORLD and scene["plan"]["sourceHash"]==cat["planHash"]==PLAN
    components={c["id"]:c for c in scene["plan"]["components"]}
    assert len(components)==len(scene["colliders"])==1196 and len(scene["plan"]["portals"])==115
    rows=list(csv.DictReader(w.read("building/mesh-source.csv").decode().splitlines()))
    roles={c["component"]:int(c["role"]) for c in rows};assert set(roles)==set(components)
    for c in rows:
        cc=components[c["component"]];assert int(c["material"])==cc["material"]
        for side in ["min","max"]:assert [int(c[side+"_"+k]) for k in "xyz"]==cc[side]
    foundation=[components[k] for k,v in roles.items() if v==6];assert len(foundation)==1
    lo,hi=foundation[0]["min"],foundation[0]["max"]
    def exterior(c):
        return roles[c["id"]]==1 and any(c["max"][i]-c["min"][i]==10 and (c["min"][i]+c["max"][i]) in (2*lo[i],2*hi[i]) for i in (0,2))
    bounds={k:{"min":c["min"],"max":c["max"],"role":roles[k],"exterior":exterior(c)} for k,c in components.items()}
    batches=[];covered=set();tiles={}
    for row in csv.DictReader(w.read("building/mesh-batches.csv").decode().splitlines()):
        raw=w.read("building/"+row["record"]);rec(6,raw,row["mesh_hash"]);assert raw[50:82].hex()==row["source_hash"]
        origin=list(struct.unpack_from("<qqq",raw,82));assert origin==[int(row["origin_"+k]) for k in "xyz"]
        off=107;nv=struct.unpack_from("<I",raw,off)[0];off+=4+nv*14
        ni=struct.unpack_from("<I",raw,off)[0];off+=4+ni*4
        ns=struct.unpack_from("<I",raw,off)[0];off+=4
        assert len(raw)==off+40*ns and ni==int(row["indices"])
        spans=[];last=0
        for i in range(ns):
            pos=off+i*40;first,count=struct.unpack_from("<II",raw,pos);cid=raw[pos+8:pos+40].hex()
            assert first==last and count>0 and count%3==0;last=first+count
            if row["kind"]=="building":
                assert cid in components;covered.add(cid);spans.append([first,count,cid])
        assert last==ni
        gpu=w.read("building/"+row["gpu_material"]);assert len(gpu)==ni*28
        k=4 if row["kind"]=="building" else 10
        batches.append(dict(kind=k,origin=origin,count=ni,sourceHash=row["source_hash"],sha256=sha(gpu),spans=spans))
    assert covered==set(components) and len(batches)==6
    records=[dict(kind=4,path="building/building.c1",sourceHash=PLAN)]
    for row in csv.DictReader(w.read("building/terrain-tiles.csv").decode().splitlines()):
        path="building/"+row["record"];raw=w.read(path);rec(10,raw,row["source_hash"])
        key=row["chunk_x"]+","+row["chunk_z"];tiles[key]=row["source_hash"]
        records.append(dict(kind=10,path=path,sourceHash=row["source_hash"]))
    assert len(tiles)==4 and tiles==cat["tileHashes"]
    prefix="preview/strata/experiments/a02/"
    meta=json.loads(render.read(prefix+"build.json"));assert meta["source"]=="18a398a3ff513790b8057f233fba9f854c0cb143"
    for name,h in meta["files"].items():assert sha(render.read(prefix+name))==h
    for name in ["records.mjs","strata_a02.wasm"]:take(render,prefix+name,name)
    original=render.read(prefix+"renderer.js").decode()
    a='if(matrix&&(query.get("cull")==="off"||visible(matrix,c)))list.push({...c,matrix});'
    b='''if(matrix&&(query.get("cull")==="off"||visible(matrix,c))){
    const ranges=options.previewRanges?options.previewRanges(c):[[0,c.count]];
    for(const [first,count] of ranges){
      if(!Number.isInteger(first)||!Number.isInteger(count)||first<0||count<=0||first%3||count%3||first+count>c.count)throw Error("Invalid preview draw range");
      list.push({...c,matrix,first:c.first+first,count});
    }
  }'''
    assert original.count(a)==1;patched=original.replace(a,b)
    a='options.onFrame?.(state);';assert patched.count(a)==1
    patched=patched.replace(a,'options.onPreviewMatrix?.(matrix,anchor);'+a)
    a='sky=wasm.sky_gray();';assert patched.count(a)==1
    patched=patched.replace(a,'sky=options.previewSky??wasm.sky_gray();')
    (out/"renderer.js").write_text(patched)
    # Diagnostic flat palette, NOT A06.
    colors=[(214,211,201),(109,117,116),(94,103,103),(160,133,103),(160,174,175),(215,205,185)]
    rgba=bytes(v for y in range(204) for x in range(408) for v in (*colors[min(x//68,5)],255))
    rough=bytes([110])*(408*204)
    (out/"neutral.rgba").write_bytes(rgba);(out/"neutral.r8").write_bytes(rough)
    info=dict(worldId=WORLD,planHash=PLAN,origin=scene["origin"],bounds=bounds,portals=scene["plan"]["portals"],
              records=records,batches=batches,terrain=tiles,footprint=[lo,hi],atlas=dict(albedoSha256=sha(rgba),roughnessSha256=sha(rough)),routeStatus=status,
              provenance={"artifacts":PINS,"renderer":meta["source"],"originalRendererSha256":sha(original.encode()),"previewRendererSha256":sha(patched.encode()),"palette":"neutral diagnostic; not A06","canonicalRecordsUnchanged":True})
    dump(out/"preview.json",info)
    for name in ["index.html","viewer.mjs"]:shutil.copyfile(HERE/name,out/name)
    dump(out/"package.json",{"scope":"world preview 004, inspection camera only","worldId":WORLD,"planHash":PLAN,
         "files":{p.relative_to(out).as_posix():sha(p.read_bytes()) for p in sorted(out.rglob("*")) if p.is_file()}})
    after={p.relative_to(site).as_posix():sha(p.read_bytes()) for p in site.rglob("*") if p.is_file() and out not in p.parents}
    assert before==after,"legacy root or existing catalog changed"
    print("verified 220 archive hashes; 1196 components, 115 portals, six canonical batches, four tiles; no generation")
    print("preserved",len(before),"existing site files byte-for-byte")
if __name__=="__main__":main()
