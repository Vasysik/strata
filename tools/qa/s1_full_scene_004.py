"""Diagnostic-only full SceneInput::build trace on frozen 004 actual DTOs."""
import collections,difflib,hashlib,json,os,shutil,subprocess,sys
from pathlib import Path
geometry,probe,checkout,out,work=map(lambda p:Path(p).resolve(),sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
work.mkdir(parents=True,exist_ok=False)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def tree(root):
    assert not any(p.is_symlink() for p in root.rglob("*"))
    return {p.relative_to(root).as_posix():digest(p) for p in root.rglob("*") if p.is_file()}
def verify(root,n,sha):
    assert digest(root/"hashes.json")==sha
    expected=json.loads((root/"hashes.json").read_text())
    actual=tree(root)
    assert len(expected)==n and set(actual)==set(expected)|{"hashes.json"}
    assert all(actual[k]==v for k,v in expected.items())
    return expected
g=verify(geometry,240,"52ff06c81fc809236ccc3ba14ed47b36f5324b56b846fb3c30c35f87c0ef7a21")
p=verify(probe,220,"a9b7b48ea17513cc7f5477338b644af08a4e90ab169227f19d714415ded04f45")
for folder in ("genesis","natural","history","terrain","building","engineering-execution"):
    assert tree(geometry/folder)==tree(probe/folder),folder
world="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
assert (probe/"genesis/world-id.txt").read_text().strip()==world
assert (probe/"building/s1-status.txt").read_text()=="FAIL: Bounds\n"
assert not (probe/"building/a07-trace.csv").exists()
state=json.loads((probe/"gates.json").read_text())
assert state["history"]["status"]=="fail" and state["history-data"]["strict"]["adapter-fmt"]=="1"
assert state["building-canonical"]["status"]=="pass" and state["building-route"]["status"]=="fail"
(out/"upstream-receipt.json").write_text(json.dumps({"world":world,"artifacts":[{"id":15549667377,"files":g},{"id":15550447795,"files":p}],"canonical_geometry":"unchanged","physical_route":"failed"},indent=2))
for name in state:
    state[name]=dict(state[name],mode="verified-upstream-artifact",source_artifact=15550447795,source_run=46767684477)
def save():
    (out/"gates.json").write_text(json.dumps(state,indent=2))
def run(name,cmd,env=None):
    with (out/(name+".log")).open("w") as log:
        log.write(repr(cmd)+"\n");log.flush()
        rc=subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,env=env,timeout=900).returncode
    state[name]={"status":"pass" if rc==0 else "fail","exit":rc}
    save()
    if rc:raise SystemExit(rc)
assert subprocess.check_output(["git","-C",str(checkout),"rev-parse","HEAD"],text=True).strip()=="f8aee56bf7686a0b277de67567821b6c39860531"
original=checkout/"experiments/agent-07"
before=tree(original)
assert not subprocess.check_output(["git","-C",str(checkout),"status","--porcelain","--untracked-files=no"])
(out/"a07-source-receipt.json").write_text(json.dumps({"sha":"f8aee56bf7686a0b277de67567821b6c39860531","files":before},indent=2))
# Exact generated native DTO from the previous verified canonical geometry run.
shutil.copyfile(probe/"scene-probe.rs",out/"scene-probe.rs")
shutil.copyfile(probe/"scene-bounds-diagnostic.txt",out/"prior-isolated-diagnostic.txt")
shutil.copyfile(probe/"building-hash.tsv",out/"building-hash.tsv")
shutil.copyfile(probe/"history/diagnostics/adapter-fmt.log",out/"strict-history-adapter-fmt.log")
state["upstream-artifacts"]={"status":"pass","verified_files":[240,220],"world":world}
save()
for mode in ("control","instrumented"):
    crate=work/mode
    shutil.copytree(original,crate)
    assert tree(crate)==before
    if mode=="instrumented":
        f=crate/"src/scene.rs"
        raw=f.read_text()
        text=raw
        def replace(old,new):
            global text
            assert text.count(old)==1,old
            text=text.replace(old,new)
        replace('if !tiles.contains_key(&spawn_chunk) {','if !tiles.contains_key(&spawn_chunk) {\n            eprintln!("A11 full-scene branch=missing_spawn_chunk {:?}", spawn_chunk);')
        replace('let spawn = self.frame.local(self.spawn, [0; 3])?;', 'eprintln!("A11 full-scene branch=before_local_spawn solids={} spawn_global={:?}", world.solids.len(), self.spawn);\n        let spawn = self.frame.local(self.spawn, [0; 3])?;')
        replace('let player = Controller::spawn(&world, spawn).ok_or(Error::Bounds)?;', 'let candidate = Controller::spawn(&world, spawn);\n        eprintln!("A11 full-scene candidate={:?}", candidate.as_ref().map(|p| p.position()));\n        let player = candidate.ok_or(Error::Bounds)?;')
        replace('if (player.position() - spawn).len() > 0.5 {','eprintln!("A11 full-scene anchor={:?} accepted={:?} delta={:?} distance={:.17} grounded={}", spawn, player.position(), player.position()-spawn, (player.position()-spawn).len(), player.grounded());\n        if (player.position() - spawn).len() > 0.5 {\n            eprintln!("A11 full-scene branch=spawn_displacement_guard");')
        f.write_text(text)
        diff="".join(difflib.unified_diff(raw.splitlines(keepends=True),text.splitlines(keepends=True),fromfile="pinned/scene.rs",tofile="instrumented/scene.rs"))
        (out/"instrumentation.diff").write_text(diff)
        after=tree(crate)
        assert [k for k in before if before[k]!=after[k]]==["src/scene.rs"]
        assert set(before)==set(after)
        (out/"instrumented-source-receipt.json").write_text(json.dumps(after,indent=2))
    target=work/("target-"+mode)
    env=dict(os.environ,CARGO_TARGET_DIR=str(target),RUSTUP_TOOLCHAIN="1.85.1")
    run(mode+"-locked-build",["cargo","+1.85.1","build","--locked","--lib","--manifest-path",str(crate/"Cargo.toml")],env)
    assert digest(crate/"Cargo.lock")==before["Cargo.lock"]
    run(mode+"-probe-build",["rustc","+1.85.1","--edition=2021","-L","dependency="+str(target/"debug/deps"),"--extern=strata_a07_controller="+str(target/"debug/libstrata_a07_controller.rlib"),str(out/"scene-probe.rs"),"-o",str(work/(mode+"-probe"))])
    run(mode+"-full-scene",[str(work/(mode+"-probe"))])
    log=(out/(mode+"-full-scene.log")).read_text()
    assert "actual full SceneInput::build reproduced Bounds; diagnostic only" in log
    assert "actual building colliders+portals: PASS" in log
    assert log.count(": PASS")==5
    if mode=="instrumented":
        lines=[l for l in log.splitlines() if l.startswith("A11 full-scene")]
        (out/"full-scene-instrumentation.txt").write_text("\n".join(lines)+"\n")
        assert any("branch=before_local_spawn" in l for l in lines)
        assert any("candidate=" in l for l in lines)
        if any("branch=spawn_displacement_guard" in l for l in lines):
            cause="spawn_displacement_guard"
        elif any("candidate=None" in l for l in lines):
            cause="Controller::spawn returned None"
        else:
            raise AssertionError("unclassified Bounds; preserve trace")
        (out/"full-scene-cause.json").write_text(json.dumps({"cause":cause,"observed":lines,"note":"diagnostic log-only instrumentation; no physics correction or route success"},indent=2))
        state["full-scene-cause"]={"status":"pass","cause":cause,"scope":"exact actual full-scene failure reproduced; not a route pass"}
        save()
assert tree(original)==before
assert verify(geometry,240,"52ff06c81fc809236ccc3ba14ed47b36f5324b56b846fb3c30c35f87c0ef7a21")==g
assert verify(probe,220,"a9b7b48ea17513cc7f5477338b644af08a4e90ab169227f19d714415ded04f45")==p
state["frozen-inputs-after-diagnostic"]={"status":"pass"}
state["scope"]={"status":"blocked","offline_accepted":False,"connected_accepted":False,"reason":"strict history and actual physical route failed; A07 successor requires separate review"}
save()
print(json.dumps(collections.Counter(v["status"] for v in state.values())))
sys.exit(1)
