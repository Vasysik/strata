"""Stage a PRIVATE connected copy of the exact A10 gameplay artifact.
No rebuild of world, no writes to upstream checkout, no public deployment.
"""
import argparse, hashlib, json, pathlib, shutil, zipfile
ROOT = pathlib.Path(__file__).resolve().parents[1]
A10 = "e999197905f8b03193042ae8600257567bc104c4"
WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
ARCHIVE = "cc0f7f91b69677a2ecb9300a12b17f18916b4333ce550b4793c49c282dc97dd7"
def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()
def patch(p, replacements):
    s = p.read_text()
    for old,new in replacements:
        if s.count(old)!=1:
            raise ValueError(f"{p.name}: seam missing or ambiguous: {old}")
        s=s.replace(old,new)
    p.write_text(s)
def stage(archive, bridge, dest):
    if digest(archive)!=ARCHIVE:
        raise ValueError("A10 original artifact digest mismatch")
    dest.mkdir(parents=True,exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        names=[n for n in z.namelist() if n.startswith("site/") and not n.endswith("/")]
        if len(set(names))!=len(names):
            raise ValueError("duplicate site entries")
        for n in names:
            rel=pathlib.PurePosixPath(n).relative_to("site")
            if rel.is_absolute() or ".." in rel.parts:
                raise ValueError("unsafe archive path")
            target=dest / str(rel)
            target.parent.mkdir(parents=True,exist_ok=True)
            with z.open(n) as src,target.open("wb") as out:
                shutil.copyfileobj(src,out)
    build=json.loads((dest/"build.json").read_text())
    if build["commit"]!=A10 or build["world_id"]!=WORLD or build["network"]!="offline":
        raise ValueError("A10 source identity")
    for p,h in build["assets"].items():
        if digest(dest/p)!=h: raise ValueError("A10 asset mismatch "+p)
    for p,h in build["legacy"]["files"].items():
        if digest(dest/"legacy"/p)!=h: raise ValueError("A10 legacy asset mismatch "+p)
    before={str(p.relative_to(dest)):digest(p) for p in dest.rglob("*") if p.is_file()}
    # A10 already holds the exact A07 WASM sample (global cm, integer tick,
    # centidegrees, velocity, stance). Expose only copies, never a setter.
    patch(dest/"runtime.mjs",[
        ("   openNotebook(){return openNotebook(manifest,physics.worldId,physics,scene.route.room);},",
         "   networkManifest(){return manifest.slice();},\n   networkPose(){const p=pose.pose;return p?{...p,feet:[...p.feet],velocity:[...p.velocity]}:null;},\n   openNotebook(){return openNotebook(manifest,physics.worldId,physics,scene.route.room);},")
    ])
    patch(dest/"s1-app.mjs",[
        ("import {Ambience} from './audio.mjs';","import {Ambience} from './audio.mjs';\nimport {installPresence} from './a08/presence.mjs';\nlet presence=null;"),
        ("   runtime.draw({snapshot,yaw:sample.yaw,pitch:sample.pitch,fov:settings.fov,reducedMotion:settings.reduced});",
         "   runtime.draw({snapshot,yaw:sample.yaw,pitch:sample.pitch,fov:settings.fov,reducedMotion:settings.reduced});\n   presence?.observe();"),
        ("bootReady=true;showSettings();","bootReady=true;try{presence=installPresence(runtime,bound.world);}catch(e){console.warn('A08 unavailable',e.message);}showSettings();"),
        ("window.STRATA_S1_GPU_AUDIT=()=>runtime.auditGpu();","window.STRATA_S1_GPU_AUDIT=()=>runtime.auditGpu();window.STRATA_A08_QA=()=>presence?.snapshot()??null;")
    ])
    patch(dest/"index.html",[
        ('<script type="module" src="./s1-app.mjs"></script>',
         '<script src="./a08/client.js"></script><script src="./a08/codec.js"></script><script type="module" src="./s1-app.mjs"></script>')
    ])
    patch(dest/"s1-app.mjs",[
        ("Реплицировано: 0. Сеть отключена.","Реплицировано: 0. Репликация выключена."),
        ("Rust/WASM · WebGL2 · offline. Сеть не подключена.","Rust/WASM · WebGL2 · локальный C1 по явному выбору."),
        ("const [cx,cz]=cell(p).split(',').map(Number),marked=new Set(stored.map(n=>cell(n.feet)));","const [cx,cz]=cell(p).split(',').map(Number),marked=new Set(stored.map(n=>cell(n.feet)));const remote=new Set((presence?.snapshot().network?.peers??[]).map(q=>cell(q.pose.feet.map(Number))));"),
        ("if(x===cx&&z===cz){e.classList.add('here');e.textContent='@';}","if(remote.has(k)){e.classList.add('peer');e.textContent='+';}if(x===cx&&z===cz){e.classList.add('here');e.textContent='@';}")
    ])
    patch(dest/"index.html",[
        ("@ — игрок, рамка — заметка.","@ — игрок, рамка — заметка, + — участник C1 (последняя полученная позиция)."),
        (".map .marker{",".map .peer{outline:2px solid #77bb99;outline-offset:-2px;color:#a8e7c4}.map .marker{")
    ])
    a08=dest/"a08";a08.mkdir()
    for file in ("client.js","codec.js"):
        shutil.copyfile(ROOT/"web"/file,a08/file)
    shutil.copyfile(ROOT/"game-presence/presence.mjs",a08/"presence.mjs")
    shutil.copyfile(bridge,a08/"a08-bridge.wasm")
    after={str(p.relative_to(dest)):digest(p) for p in dest.rglob("*") if p.is_file()}
    changed={k for k in before if before[k]!=after[k]}
    if changed!={"index.html","runtime.mjs","s1-app.mjs"}:
        raise ValueError(f"unexpected modified original bytes: {changed}")
    # Original receipt remains evidence of the input, not a receipt for the overlay.
    (dest/"a08-local-overlay.json").write_text(json.dumps({
        "stage":"local-connected-regression-not-release","a10":A10,"world":WORLD,
        "archive_sha256":ARCHIVE,"modified":sorted(changed),"original":before,"overlay":after,
        "E1":False,"replicated":0,"public":False},indent=2)+"\n")
    print("A10 original assets verified",len(build["assets"]),"original site files",len(before),"overlay changes",sorted(changed))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("archive",type=pathlib.Path);p.add_argument("bridge",type=pathlib.Path);p.add_argument("dest",type=pathlib.Path)
    a=p.parse_args();stage(a.archive,a.bridge,a.dest)
