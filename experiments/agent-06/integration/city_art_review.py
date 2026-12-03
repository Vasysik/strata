"""A06 presentation-only successor of exact playable DEV city, never a new renderer/world."""
import argparse
import collections
import csv
import hashlib
import json
import math
import shutil
import struct
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from acoustics import MATERIALS

HERE=Path(__file__).resolve().parent
CTX="23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70"
WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
CITY="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
ZERO="0"*64
def need(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def digest(p):return sha(p.read_bytes())
def doc(p):return json.loads(p.read_bytes())
def put(p,d):p.write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")
def rows(p):
    with p.open() as f:return list(csv.DictReader(f,delimiter="\t"))
def replace(s,a,b):
    need(s.count(a)==1,"exact source insertion: "+a[:80])
    return s.replace(a,b)
def hashes(root):
    return {p.relative_to(root).as_posix():digest(p) for p in root.rglob("*") if p.is_file()}
def periodic(a):
    for axis in (0,1):
        a=(np.roll(a,1,axis)+2*a+np.roll(a,-1,axis)+2)//4
    return a
def style(folder,profile,terrain=False):
    """Integer, periodic postprocess of actual v3 bytes; history rows retained."""
    raw=np.frombuffer((folder/"albedo.rgba").read_bytes(),dtype=np.uint8).reshape(204,408,4)
    rough=np.frombuffer((folder/"roughness.r8").read_bytes(),dtype=np.uint8).reshape(204,408)
    rgba=raw.copy(); r8=rough.copy()
    # Restrained gray modernism; ground has muted earth and moss rather than concrete.
    palettes=[(159,157,147),(96,100,94),(82,84,82),(117,105,95),(99,120,125),(176,174,156)]
    for row,h in enumerate(profile):
        age,moisture,exposure,maintenance,abandoned=h
        wear=(min(age,100)*(1000-maintenance))//1000+12*abandoned
        for m,palette in enumerate(palettes):
            y,x=row*68+2,m*68+2
            tile=raw[y:y+64,x:x+64,:3].astype(np.int32)
            low=periodic(periodic(periodic(tile)))
            dev=low-low.mean(axis=(0,1),dtype=np.int64)
            if terrain and m==0:
                # Broad-scale grass/soil pigment from the actual representative query.
                # Not per-cell vegetation, and never a semantic material-ID change.
                field=periodic(periodic(periodic(low[:,:,0])))
                v=field-int(field.mean())
                moss=np.clip(50+v*5+(moisture-400)//4,0,100)
                soil=np.array([112,104,86]);green=np.array([94,112,79])
                rgb=(soil[None,None,:]*(100-moss[:,:,None])+green[None,None,:]*moss[:,:,None])//100
                rgb+=np.clip(dev,-8,8)
            else:
                rgb=np.array(palette)[None,None,:]+np.clip(dev,-20,20)//2-wear//7
                if m==0:
                    # Preserve historic low-frequency runoff without the sandpaper noise.
                    runoff=np.maximum(0,-dev[:,:,0]-2)
                    rgb-=runoff[:,:,None]//2
                if m==1:
                    mask=np.zeros((64,64),dtype=bool)
                    mask[:2]=True;mask[-2:]=True;mask[:,:2]=True;mask[:,-2:]=True
                    rgb[mask]-=26
                if m==3:
                    rust=np.clip((tile[:,:,0]-tile[:,:,1]+wear//2-8)*3,0,80)
                    rgb=(rgb*(100-rust[:,:,None])+np.array([116,76,51])*rust[:,:,None])//100
                if m==2 and terrain:
                    rgb=np.array([73,75,73])[None,None,:]+np.clip(dev,-14,14)//2
            rgba[y-2:y+66,x-2:x+66,:3]=np.pad(np.clip(rgb,0,255).astype(np.uint8),((2,2),(2,2),(0,0)),mode="wrap")
            rgba[y-2:y+66,x-2:x+66,3]=255
            r8[y-2:y+66,x-2:x+66]=np.pad(rough[y:y+64,x:x+64],2,mode="wrap")
    (folder/"albedo.rgba").write_bytes(rgba.tobytes());(folder/"roughness.r8").write_bytes(r8.tobytes())
    for y in range(3):
        for x in range(6):
            a=rgba[y*68:y*68+68,x*68:x*68+68];need(np.array_equal(a,np.pad(a[2:66,2:66],((2,2),(2,2),(0,0)),mode="wrap")),"periodic gutter")
    return digest(folder/"albedo.rgba"),digest(folder/"roughness.r8")

def acoustics(a05,catalog,profiles):
    result={}
    room_total=portal_total=0
    for parcel,p in sorted(catalog["plans"].items()):
        path=a05/"buildings"/parcel
        kinds={v["id"]:v["kind"] for v in rows(path/"rooms.tsv")}
        ports=rows(path/"portals.tsv")
        need(len(kinds)==len(p["rooms"]) and len(ports)==len(p["portals"]),"A05 acoustic count")
        graph=collections.defaultdict(list)
        by={v["id"]:v for v in p["portals"]}
        port_meta=[]
        for v in ports:
            q=by[v["id"]];a,b=v["from"],v["to"]
            need(q["from"]==a and q["to"]==b and q["blocked"]==(v["blocked"]=="true") and q["kind"]==int(v["kind"]),"A05 portal identity")
            lo,hi=json.loads(v["opening_min"]),json.loads(v["opening_max"])
            dims=sorted((hi[i]-lo[i])/100 for i in range(3))
            area=dims[1]*dims[2]
            # Bounded illustrative transmission, not measured occlusion.
            t=0 if q["blocked"] else min(.85,max(.08,area/5))
            graph[a].append((b,t));graph[b].append((a,t))
            port_meta.append(dict(id=v["id"],fromRoom=a,toRoom=b,blocked=q["blocked"],area_m2=round(area,3),transmission=round(t,4)))
        # Maximum transmission over actual unblocked room graph; cycles decay.
        leak={ZERO:1.0}
        for _ in range(len(kinds)+1):
            changed=False
            for a,edges in graph.items():
                for b,t in edges:
                    value=leak.get(a,0)*t
                    if value>leak.get(b,0)+1e-8:leak[b]=value;changed=True
            if not changed:break
        rooms=[]
        for v in p["rooms"]:
            kind=kinds[v["id"]]
            dims=[(b-a)/100 for a,b in zip(v["min"],v["max"])]
            need(all(0<x<=1000 for x in dims),"room dimensions")
            x,y,z=dims;vol=x*y*z;area=2*(x*y+x*z+y*z)
            absorption=.055 if kind in ("apartment_living","apartment_bedroom","worker_living") else .035
            exterior=kind in ("roof","balcony")
            rt=.15 if exterior else min(3,max(.15,.161*vol/(area*absorption)))
            rooms.append(dict(id=v["id"],kind=kind,bounds_cm=v["min"]+v["max"],volume_m3=round(vol,3),surface_m2=round(area,3),
                              rt60_hint_ms=round(rt*1000),exteriorLeak=1 if exterior else round(max(.025,leak.get(v["id"],0)),4)))
        result[p["sourceHash"]]=dict(building=p["building"],parcel=parcel,sourceBuilding=p["sourceBuilding"],stateEvent=p["stateEvent"],rooms=rooms,portals=port_meta,environment=profiles[parcel]["environment"])
        room_total+=len(rooms);portal_total+=len(ports)
    need(room_total==1747 and portal_total==1782,"complete actual rooms/portals")
    return dict(schema="strata-a06-dev-acoustics-v1",canonicalWorld=False,contextId=CTX,sourceCitySha256=CITY,sourceWorld=WORLD,
                materials=MATERIALS,plans=result,terrainEnvironment={"cloud":604,"rain":58},scope="heuristic RT60 and portal graph transmission; not measured acoustics or ray-traced occlusion")

def renderer_patch(p):
    s=p.read_text()
    # Explicit opt-in; actual renderer, same vertex/record/texture checks.
    s=replace(s,'const landscape=options.landscape===true&&!fixture;', 'const landscape=options.landscape===true&&!fixture;\nconst cityArt=options.cityArt??null;\nif(cityArt&&(!landscape||options.backend!=="webgl"||fixture||options.scene?.development?.contextId!==cityArt.contextId))throw Error("DEV city art scope");')
    s=replace(s,'uniform vec3 uvPhase;\nout float gray;', 'uniform vec3 uvPhase;\nuniform float art;uniform float repeatM;\nout vec3 surfacePos;out vec3 surfaceNormal;\nout float gray;')
    s=replace(s,'vec3 worldPhase=p+uvPhase;', 'vec3 worldPhase=p+uvPhase;\n surfacePos=worldPhase;surfaceNormal=n;\n if(art>.5){light=.40+.60*max(0.,dot(normalize(n),normalize(vec3(-.6,.72,.35))));gray=a*light;}')
    s=replace(s,'uv=q.y>=max(q.x,q.z)?worldPhase.xz:(q.x>q.z?worldPhase.zy:worldPhase.xy);','uv=(q.y>=max(q.x,q.z)?worldPhase.xz:(q.x>q.z?worldPhase.zy:worldPhase.xy))/max(1.,repeatM);')
    s=replace(s,'uniform float sky;uniform int atlasRow;uniform float landscape;','in vec3 surfacePos;in vec3 surfaceNormal;\nuniform float art;uniform float panel;uniform float ground;uniform float sky;uniform int atlasRow;uniform float landscape;')
    s=replace(s,'if(material==0){','if(art>.5)f=1.-exp(-max(0.,distanceZ)*.0018)*(1.-smoothstep(185.,255.,distanceZ));\n if(material==0){')
    s=replace(s,'vec3 linear=mix(base*light*(1.-.1*rough),decodeSrgb(vec3(sky)),f);','''if(art>.5&&panel>.5&&material==1&&abs(surfaceNormal.y)<.2){
  float u=abs(surfaceNormal.x)>abs(surfaceNormal.z)?surfacePos.z:surfacePos.x;
  vec2 seam=abs(fract(vec2(u/4.,surfacePos.y/3.)+.5)-.5);
  base*=mix(.60,1.,smoothstep(.004,.016,min(seam.x,seam.y)));
 }
 if(art>.5&&ground>.5){
  float macro=sin(surfacePos.x*0.2094395102)*sin(surfacePos.z*0.1570796327);
  base*=.91+.14*(macro*.5+.5);
 }
 vec3 linear=mix(base*light*(1.-.1*rough),decodeSrgb(vec3(sky)),f);''')
    s=replace(s,'gl.uniform1f(gl.getUniformLocation(prog,"landscape"),landscape?1:0);','''gl.uniform1f(gl.getUniformLocation(prog,"landscape"),landscape?1:0);
 const artU=gl.getUniformLocation(prog,"art"),repeatU=gl.getUniformLocation(prog,"repeatM"),panelU=gl.getUniformLocation(prog,"panel"),groundU=gl.getUniformLocation(prog,"ground");
 gl.uniform1f(artU,cityArt?1:0);gl.uniform1f(repeatU,1);''')
    s=replace(s,'gl.uniformMatrix4fv(vp,false,c.matrix);gl.uniform3fv(phase,c.origin?worldUvPhase(c.origin):[0,0,0]);gl.drawArrays(gl.TRIANGLES,c.first,c.count);','''const ground=c.kind===10,repeat=cityArt?(ground?12:4):1;
   gl.uniform1f(repeatU,repeat);gl.uniform1f(groundU,cityArt&&ground?1:0);
   gl.uniform1f(panelU,cityArt&&c.part==="exterior"&&cityArt.panels.includes(c.sourceHash)?1:0);
   // Integer modulo for exact negative global origins. 120m phase aligns 12/4/3m periods.
   const phaseV=cityArt&&c.origin?c.origin.map(v=>Number((v%12000n+12000n)%12000n)*.01):c.origin?worldUvPhase(c.origin):[0,0,0];
   gl.uniformMatrix4fv(vp,false,c.matrix);gl.uniform3fv(phase,phaseV);gl.drawArrays(gl.TRIANGLES,c.first,c.count);''')
    s=replace(s,'sky=wasm.sky_gray();','sky=cityArt ? .66 : wasm.sky_gray();')
    p.write_text(s)

def stage(original,a05,out):
    old=doc(original/"build.json");oldhash=hashes(original)
    need(old["contextId"]==CTX and old["sourceWorld"]==WORLD and old["citySha256"]==CITY and old["commit"]=="092cc7ec852f0d2ed19b0b22f22dd51ddc409e7d","exact original game")
    need(len(old["assets"])==751 and all(oldhash[k]==v for k,v in old["assets"].items()),"original asset receipt")
    receipt=doc(a05/"SHA256SUMS.json");need(len(receipt)==898 and all(digest(a05/k)==v for k,v in receipt.items()),"A05 receipt")
    need(digest(a05/"city.json")==CITY and digest(original/"history.json")==CITY and (original/"context.bin").read_bytes()==(a05/"context/context.bin").read_bytes(),"city/context exact")
    catalog=doc(original/"city-catalog.json");scene=doc(original/"scene.json")
    index=doc(original/"materials/city-materials.json");binding=doc(original/"materials/plan-bindings.json")
    profiles={v["parcel"]:v for v in index["profiles"]};sources={v["parcel"]:v for v in rows(a05/"buildings.tsv")}
    need(len(profiles)==len(sources)==len(catalog["plans"])==len(binding["bindings"])==63,"complete plan binding")
    need(set(profiles)==set(sources)==set(catalog["plans"]),"exact lot set")
    need(binding["contextId"]==CTX and binding["sourceCitySha256"]==CITY and binding["canonicalWorld"] is False,"binding context")
    for parcel,p in catalog["plans"].items():
        v=profiles[parcel];r=sources[parcel];b=binding["bindings"][p["sourceHash"]]
        need(all(p[k]==r[j] for k,j in (("sourceBuilding","source_building"),("construction","construction"),("stateEvent","state_event"),("building","building_id"),("sourceHash","source_hash"))),"A05 identity")
        need(p["contextId"]==CTX and v["source_city_sha256"]==CITY and v["building"]==p["sourceBuilding"] and v["history"]==p["stateEvent"] and v["build_event"]==p["construction"],"history lineage")
        need(b==dict(parcel=parcel,sourceBuilding=p["sourceBuilding"],construction=p["construction"],stateEvent=p["stateEvent"],albedoSha256=v["albedo_sha256"],roughnessSha256=v["roughness_sha256"]),"material binding identity")
        for f,k in (("albedo.rgba","albedo_sha256"),("roughness.r8","roughness_sha256")):
            need(digest(original/"materials/lots"/parcel/f)==v[k],"original material bytes")
        path="buildings/"+parcel+"/plan.dev"
        need((original/"city-buildings"/parcel/"plan.dev").read_bytes()==(a05/path).read_bytes(),"actual plan bytes")
    tr=doc(original/"materials/terrain-materials.json");q=(original/"materials/terrain/source-terrain-query.c1").read_bytes()
    need(tr["sourceHashes"]==[] and tr["scope"]=="terrain-v1" and tr["contextId"]==CTX and tr["sourceWorld"]==WORLD and tr["sourceCitySha256"]==CITY and tr["visualAge"]==0 and tr["visualMaintenance"]==1000 and not tr["visualAbandoned"],"neutral terrain history")
    need(q[:34]==b"\1\0"+bytes.fromhex(WORLD) and sha(q)==tr["querySha256"] and sha(b"STRATA/record/C1\0"+struct.pack("<H",1)+q)==tr["terrainSource"],"original A03 query")
    need(list(struct.unpack_from("<qq",q,34))==tr["positionCm"] and q[54]==0,"actual query location/layer")
    need(all(digest(original/"materials"/tr[k])==tr[k+"Sha256"] for k in ("albedo","roughness")),"original terrain bytes")
    shutil.copytree(original,out)
    for parcel,v in profiles.items():
        folder=out/"materials/lots"/parcel
        a,r=style(folder,v["history_rows"])
        v["albedo_sha256"]=a;v["roughness_sha256"]=r
        v["artRevision"]="A06-dev-art-v5";v["inputAtlasVersion"]=3
        put(folder/"profile.json",v)
        b=binding["bindings"][catalog["plans"][parcel]["sourceHash"]]
        b["albedoSha256"]=a;b["roughnessSha256"]=r
    a,r=style(out/"materials/terrain",[[0,tr["moisture"],tr["exposure"],1000,0]]*3,True)
    tr.update(albedoSha256=a,roughnessSha256=r,artRevision="A06-dev-art-v5",policy="A06 reviewed neutral unknown terrain history; representative A03 moisture only; natural ground pigment and distinct asphalt are cosmetic, not biome/vegetation geometry")
    put(out/"materials/terrain-materials.json",tr);put(out/"materials/terrain/receipt.json",tr)
    put(out/"materials/city-materials.json",index);put(out/"materials/plan-bindings.json",binding)
    audio=acoustics(a05,catalog,profiles)
    audio["terrainEnvironment"]={"cloud":300+tr["moisture"]*7//10,"rain":max(0,tr["moisture"]-400)*5//3}
    put(out/"materials/city-acoustics.json",audio)
    shutil.copyfile(HERE/"city_acoustics.mjs",out/"materials/city-acoustics.mjs")
    scene["materials"].update(indexSha256=digest(out/"materials/city-materials.json"),bindingsSha256=digest(out/"materials/plan-bindings.json"),terrainReceiptSha256=digest(out/"materials/terrain-materials.json"),acousticsSha256=digest(out/"materials/city-acoustics.json"))
    scene["cityArt"]={"contextId":CTX,"panels":[p["sourceHash"] for p in catalog["plans"].values() if p["use"].startswith("panel")],"revision":"A06-dev-art-v5"}
    put(out/"scene.json",scene)
    runtime=out/"city-runtime.mjs";s=runtime.read_text()
    s=replace(s,"import {openCitySource,readAsset}","import {createCityAcoustics} from './materials/city-acoustics.mjs';\nimport {openCitySource,readAsset,readJSON}")
    s=replace(s,"  const initial=await source.build","  const acoustics=createCityAcoustics(await readJSON('./materials/city-acoustics.json',4*1024*1024,scene.materials.acousticsSha256),scene,source.catalog.plans);\n  const initial=await source.build")
    s=replace(s,"backend:'webgl',landscape:true","backend:'webgl',landscape:true,cityArt:scene.cityArt")
    s=replace(s,"acoustic:{wind:found?0.12:0.65,rain:0,hum:0,pan:0,stepHz:null,stepDecayMs:null,rt60Ms:0}","acoustic:acoustics.sample(found,pose.material,feet,pose.grounded,stream.active().parcels)")
    runtime.write_text(s)
    renderer_patch(out/"render/renderer.js")
    old["acceptance"]="A06 presentation successor; browser and manual art gate pending"
    old["artRevision"]="A06-dev-art-v5";old["baselineBuildSha256"]=digest(original/"build.json")
    after=hashes(out)
    changed=[k for k,v in oldhash.items() if after[k]!=v]
    need(all(k.startswith("materials/") or k in ("scene.json","city-runtime.mjs","render/renderer.js") for k in changed),"nonvisual asset mutation")
    need(hashes(original)==oldhash,"baseline mutation")
    old["assets"]={k:v for k,v in after.items() if k!="build.json"}
    put(out/"build.json",old)
    print(json.dumps(dict(contextId=CTX,bindings=63,rooms=1747,portals=1782,baselineAssets=751,producerAssets=898,changed=changed,artRevision=old["artRevision"]),indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    for n in ("original","a05","out"):p.add_argument(n,type=Path)
    a=p.parse_args();stage(a.original,a.a05,a.out)
