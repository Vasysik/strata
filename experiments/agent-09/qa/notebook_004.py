"""Independent A09 notebook acceptance. No runtime edits, no E1, no seed export.
Diagnostic: actual 004 manifest/route + frozen A09 + A10 verified projection.
Package: actual game, keyboard route and three UI saves; no position injection.
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import tempfile
import threading
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from playwright.sync_api import sync_playwright

WORLD = "347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"
A09 = "eb5dce26048a5244f3135b7b0ac47738c75f62ea"
PLAN = "5196d6ca2249ca3218e3f59906842aea7898468a5e82b8b429c072c299a0b5b1"
GENESIS = {
    "manifest.bin": "78d623e423a654c8272bac3db6e1d980c5a1c2331815655185954d516a10f08d",
    "generator.txt": "a48505e2161be29101f9d1ef78fe036e8a52d358438c2823cb55dded5232af60",
    "params.txt": "e02c56581a67a0f9c429ceb3326ab576c57cf5490c9be15e644a8d8afb5425a5",
}
STORAGE = {
    "outbox.mjs": "521c1e60d6f95c7c3bab4a59bc291e5d2527170fb05f65d2dba8b5df5385162d",
    "strata_a09_signed_log.wasm": "3d9a6540f0800a42fa3b2215d875f7d570eb281ad9995a14a89d30199fb9ee84",
}
ZIP = {
    "genesis": "34c7bba68be0ccfedfe3e68196e56cb248d4782aff2a9709a28eacfa496ce1c6",
    "building": "e79beed79dbd7f0f5860160147e725444d0030b35315b3565ea49290e097bf83",
    "storage": "367c24163ee16a113f963dc16d90d85efbb63d826b2423181da76b2b2c683668",
}
TEXTS = ["S1 historical field note <img src=x onerror=alert(1)>",
         "004 second field note: лестница",
         "004 third field note: архив"]
FEET = [49500, 24640, 175425]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def need(value, message):
    if not value:
        raise AssertionError(message)

def read_exact(path, digest):
    data = path.read_bytes()
    need(sha(data) == digest, f"hash mismatch {path.name}")
    return data

def verify_root(root):
    for name, digest in GENESIS.items():
        read_exact(root / name, digest)
    m = (root / "manifest.bin").read_bytes()
    need(len(m) == 160 and m[:8] == b"STRATAC1" and m[16:32] == b"STRATA-S1-DEV001",
         "official manifest framing")
    need(sha(b"STRATA/world/C1\0" + m) == WORLD, "WorldId")
    need(m[64:96].hex() == GENESIS["generator.txt"] and
         m[96:128].hex() == GENESIS["params.txt"], "genesis commitments")
    for name, digest in STORAGE.items():
        read_exact(root / "storage" / name, digest)

def prepare_diagnostic(root, args):
    for label in ZIP:
        read_exact(getattr(args, label + "_zip"), ZIP[label])
    with zipfile.ZipFile(args.genesis_zip) as z:
        for name in GENESIS:
            (root / name).write_bytes(z.read("genesis/" + name))
    with zipfile.ZipFile(args.building_zip) as z:
        for name in GENESIS:
            need(z.read("genesis/" + name) == (root / name).read_bytes(), "upstream genesis mismatch")
        route = z.read("building/route.json")
        need(sha(route) == "fb6274c7897181030e703d278af514c3649bee2a8be1b203f00a1e54ff6c1eff",
             "actual route bytes")
        points = [x["feet"] for x in json.loads(route) if x["phase"] == "apartment" and x["strict"]]
        need(points == [FEET], "actual apartment coordinate")
    (root / "storage").mkdir()
    with zipfile.ZipFile(args.storage_zip) as z:
        need(z.read("source.txt").decode().strip() == A09, "storage source")
        for name in STORAGE:
            (root / "storage" / name).write_bytes(z.read("site/" + name))
    projection = args.a10_dir / "s1-notebook.mjs"
    (root / projection.name).write_bytes(projection.read_bytes())
    # This is deliberately not a game or an invented BuildingPlan/room.
    (root / "index.html").write_text(
        '<!doctype html><meta charset="utf-8"><title>004 notebook QA</title>'
        '<h1>Official 004 / notebook diagnostic</h1><p>Not a composed game.</p>'
        '<pre id="result"></pre>')
    verify_root(root)

def verify_package(root):
    verify_root(root)
    b = json.loads((root / "build.json").read_text())
    need(b["stage"] == "s1-offline-candidate" and b["network"] == "offline", "offline package")
    need(b["world_id"] == WORLD and b["plan_hash"] == PLAN, "package identity")
    need(b["storage"]["sha"] == A09 and b["storage"]["artifact"] == 15542580370
         and b["storage"]["files"] == STORAGE and b["storage"]["replicated"] == 0, "storage provenance")
    for name, digest in b["assets"].items():
        p = (root / name).resolve()
        need(p.is_relative_to(root) and p.is_file(), "asset outside package or absent")
        read_exact(p, digest)
    for name in ("s1-app.mjs", "s1-notebook.mjs", "runtime.mjs", "scene.json", "index.html"):
        need(name in b["assets"], "missing packaged asset " + name)
    return b

def verify_chain(notes, expected_texts, feet=None):
    """Independent SHA-256, Ed25519 and byte-level field audit (no private key)."""
    need(len(notes) == len(expected_texts), "note count")
    previous, author = "0" * 64, None
    ids = set()
    for i, (n, expected) in enumerate(zip(notes, expected_texts), 1):
        frame = bytes.fromhex(n["frameHex"])
        body, signature = frame[:-64], frame[-64:]
        need(232 <= len(frame) <= 1512 and body[:8] == b"STSE\x01\x00\x00\x00", "frame framing")
        need(body[8:40].hex() == WORLD, "frame world")
        key = body[56:88]
        key_hex = key.hex()
        author = author or key_hex
        need(author == key_hex == n["author"], "same author")
        event_id = sha(b"STRATA/event-id/C1\0" + body)
        need(event_id == n["id"] and event_id not in ids, "event id")
        ids.add(event_id)
        need(int.from_bytes(body[88:96], "little") == i and n["counter"] == str(i), "counter")
        need(body[96:128].hex() == previous == n["prev"], "prev EventId")
        need(body[160:164] == b"\x01\x01\x00\x00", "note/create/no deps")
        size = int.from_bytes(body[164:168], "little")
        position = [int.from_bytes(body[k:k+8], "little", signed=True) for k in (168,176,184)]
        region = [int.from_bytes(body[k:k+8], "little", signed=True) for k in (40,48)]
        need(region == [position[0]//400000, position[2]//400000] == [0,0], "region")
        need(position == n["feet"] and (feet is None or position == feet), "position")
        length = int.from_bytes(body[192:194], "little")
        need(size == 26 + length and len(body) == 194 + length, "payload length")
        need(body[194:].decode("utf-8") == expected == n["text"], "text")
        need(n["replicated"] == 0 and n["status"] == "signed-local-pending", "local-only")
        Ed25519PublicKey.from_public_bytes(key).verify(signature, b"STRATA/event-sign/C1\0" + body)
        bad = bytearray(signature)
        bad[-1] ^= 1
        try:
            Ed25519PublicKey.from_public_bytes(key).verify(bytes(bad), b"STRATA/event-sign/C1\0" + body)
        except InvalidSignature:
            pass
        else:
            raise AssertionError("independent tamper check")
        previous = event_id
    return {"author": author, "ids": [n["id"] for n in notes],
            "counters": [n["counter"] for n in notes], "prev": [n["prev"] for n in notes],
            "frame_sha256": [sha(bytes.fromhex(n["frameHex"])) for n in notes]}

# Real IDB mutation in the disposable browser profile. Never read or return seed.
# No database deletion/repair. Snapshot only the public frames, counter and prev.
IDB = """async ({world,flip}) => {
  const request=indexedDB.open('strata-a09-c1',1);
  const db=await new Promise((ok,no)=>{request.onsuccess=()=>ok(request.result);request.onerror=()=>no(request.error);request.onupgradeneeded=()=>{request.transaction.abort();};});
  const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
  try {return await new Promise((ok,no)=>{
    const tx=db.transaction('outbox',flip?'readwrite':'readonly');
    const store=tx.objectStore('outbox'),key=world+':0:0',get=store.get(key);
    let result;
    get.onsuccess=()=>{
      const r=get.result;
      if(!r||r.frames.length!==3){tx.abort();return;}
      if(flip){r.frames[1][r.frames[1].length-1]^=1;store.put(r,key);}
      result={frames:r.frames.map(hex),counter:String(r.counter),prev:hex(r.prev)};
    };
    tx.oncomplete=()=>ok(result);tx.onabort=()=>no(tx.error||Error('IDB abort'));
  });} finally {db.close();}
}"""
DIAG_OPEN = """async ({world,feet})=>{
 const {EventCodec,IndexedOutbox}=await import('./storage/outbox.mjs');
 const {displayVerifiedNote}=await import('./s1-notebook.mjs');
 const manifest=new Uint8Array(await (await fetch('./manifest.bin')).arrayBuffer());
 const codec=await EventCodec.load('./storage/strata_a09_signed_log.wasm',manifest,[0n,0n]);
 const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,'0')).join('');
 if(hex(codec.world)!==world)throw Error('wrong WorldId');
 window.qaCodec=codec; window.qaBox=await IndexedOutbox.open(codec);
 window.qaPending=async()=> (await qaBox.pending()).map(e=>displayVerifiedNote(codec,e));
 window.qaAppend=async t=> displayVerifiedNote(codec,await qaBox.appendNote(feet.map(BigInt),t));
}"""

def export_notes(page, path):
    with page.expect_download() as dl:
        page.locator("#export").click()
    dl.value.save_as(str(path))
    data = json.loads(path.read_text())
    need(data["world"] == WORLD and data["replicated"] == 0, "export identity")
    return data["notes"]

def run_browser(root, args, engine, out, build):
    out.mkdir(parents=True, exist_ok=False)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    errors, external = [], []
    result = {"mode": args.mode, "world_id": WORLD, "a09": A09, "engine": engine,
              "storage_sha256": STORAGE, "genesis_sha256": GENESIS, "status": "FAIL",
              "E1_enabled": False, "game_acceptance": False}
    try:
        with sync_playwright() as pw:
            browser = getattr(pw, engine).launch()
            result["browser_version"] = browser.version
            ctx = browser.new_context(viewport={"width":1280,"height":720},accept_downloads=True)
            ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base) or route.request.url.startswith("blob:")
                      else (external.append(route.request.url), route.abort()))
            ctx.on("request", lambda r: external.append(r.url) if not r.url.startswith(base)
                   and not r.url.startswith("blob:") else None)
            page = ctx.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("websocket", lambda ws: external.append(ws.url))
            page.on("dialog", lambda d: (errors.append("unexpected dialog"), d.dismiss()))
            page.goto(base + "?qa=1")
            if args.mode == "diagnostic":
                page.evaluate(DIAG_OPEN, {"world":WORLD,"feet":FEET})
                need(page.evaluate("qaPending()") == [], "fresh profile")
                notes = [page.evaluate("t=>qaAppend(t)", t) for t in TEXTS]
                need(page.evaluate("qaPending()") == notes, "pending history")
                page.evaluate("notes=>document.querySelector('#result').textContent=JSON.stringify(notes,null,2)",notes)
            else:
                result["package_commit"] = build["commit"]
                result["route_driver"] = "A10 d71479e read-only QA driver; immutable game e9991979"
                page.wait_for_function("window.STRATA_S1_QA && STRATA_S1_QA().ready",timeout=60000)
                s = page.evaluate("STRATA_S1_QA()")
                need(s["world"] == WORLD and s["planHash"] == PLAN and s["notes"] == 0, "game identity")
                need(page.evaluate("STRATA_S1_GPU_AUDIT()")["backend"] == "WebGL2","actual GPU")
                page.locator("#play").click()
                page.wait_for_function("STRATA_S1_QA().phase===1")
                # Reuse A10's keyboard-only route driver, stop after the first actual note.
                spec = importlib.util.spec_from_file_location("a10_smoke", args.a10_dir/"s1-smoke.py")
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                cps = json.loads((root/"scene.json").read_text())["route"]["checkpoints"]
                stop = next(i for i,c in enumerate(cps) if c["phase"]=="apartment" and c["strict"])
                evidence = []
                module.drive_route(page,cps[:stop+1],lambda:page.evaluate("STRATA_S1_QA()"),
                                   lambda name:page.screenshot(path=str(out/f"route-{name}.png")),evidence)
                page.keyboard.press("n")
                for i,t in enumerate(TEXTS[1:],2):
                    page.locator("#note").fill(t)
                    page.locator("#save-note").click()
                    page.wait_for_function("n=>STRATA_S1_QA().notes===n",arg=i)
                notes = export_notes(page,out/"notebook-before.json")
                need(page.locator("#notes img").count()==0,"unsafe note HTML")
                for t in TEXTS:
                    need(t in page.locator("#notes").inner_text(),"display text")
                result["route_to_apartment"] = {"checkpoints":stop+1, "final":page.evaluate("STRATA_S1_QA()")}
                # Do not export trace objects with internal secrets (QA snapshot contains only public state).
            result["chain"] = verify_chain(notes,TEXTS,FEET if args.mode=="diagnostic" else None)
            raw = page.evaluate(IDB,{"world":WORLD,"flip":False})
            need(raw["frames"]==[n["frameHex"] for n in notes] and raw["counter"]=="3" and raw["prev"]==notes[-1]["id"],"raw committed IDB")
            (out/"notebook-before.json").write_text(json.dumps({"world":WORLD,"replicated":0,"notes":notes},indent=2))
            page.screenshot(path=str(out/"before-reload.png"))
            page.reload()
            if args.mode=="diagnostic":
                page.evaluate(DIAG_OPEN,{"world":WORLD,"feet":FEET})
                after=page.evaluate("qaPending()")
                page.evaluate("notes=>document.querySelector('#result').textContent=JSON.stringify(notes,null,2)",after)
            else:
                page.wait_for_function("STRATA_S1_QA().ready",timeout=60000)
                page.locator('[data-tab="notebook"]').click()
                after=export_notes(page,out/"notebook-after.json")
                need(page.evaluate("STRATA_S1_QA().replicated") == 0,"game replicated")
            need(after==notes and page.evaluate(IDB,{"world":WORLD,"flip":False})==raw,"reload exact all history")
            result["reload_exact"] = True
            (out/"notebook-after.json").write_text(json.dumps({"world":WORLD,"replicated":0,"notes":after},indent=2))
            page.screenshot(path=str(out/"after-reload.png"))
            # Fault injection after positive capture, in this fresh disposable context only.
            damaged=page.evaluate(IDB,{"world":WORLD,"flip":True})
            need(damaged["frames"][0]==raw["frames"][0] and damaged["frames"][2]==raw["frames"][2]
                 and damaged["frames"][1]!=raw["frames"][1] and damaged["counter"]==raw["counter"]
                 and damaged["prev"]==raw["prev"],"tamper changed exactly middle signature")
            page.reload()
            if args.mode=="diagnostic":
                page.evaluate(DIAG_OPEN,{"world":WORLD,"feet":FEET})
                reject=page.evaluate("""async()=>{const out=[];for(const f of [()=>qaPending(),()=>qaAppend('must not commit')]){try{await f();out.push(false);}catch(e){out.push(String(e).includes('A09 rejected input'));}}return out;}""")
                need(reject==[True,True],"tampered read/append rejected")
                page.evaluate("()=>document.querySelector('#result').textContent='Tampered middle signature: read and append rejected'")
            else:
                page.wait_for_function("document.querySelector('#status').textContent.includes('S1 недоступен')",timeout=60000)
                need(not page.evaluate("STRATA_S1_QA().ready") and page.locator("#play").is_disabled()
                     and "A09 rejected input" in page.locator("#error").inner_text(),"tampered game fails closed")
            need(page.evaluate(IDB,{"world":WORLD,"flip":False})==damaged,"no repair/deletion after corruption")
            page.screenshot(path=str(out/"tamper-rejected.png"))
            result.update(tamper_rejected=True, damaged_history_retained=True, replicated=0,
                          external_requests=external, page_errors=errors)
            need(not external and not errors,"external traffic or page errors")
            result["status"]="PASS"
            result["game_acceptance"]=args.mode=="package"
            ctx.close()
            browser.close()
    finally:
        (out/"result.json").write_text(json.dumps(result,indent=2))
        server.shutdown()
        server.server_close()
    print(engine,args.mode,"PASS",json.dumps(result["chain"]),flush=True)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--mode",choices=["diagnostic","package"],required=True)
    p.add_argument("--a10-dir",type=pathlib.Path,required=True)
    p.add_argument("--out",type=pathlib.Path,required=True)
    p.add_argument("--browser",choices=["chromium","firefox","both"],default="both")
    p.add_argument("--genesis-zip",type=pathlib.Path)
    p.add_argument("--building-zip",type=pathlib.Path)
    p.add_argument("--storage-zip",type=pathlib.Path)
    p.add_argument("--package",type=pathlib.Path)
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="a09-004-") as tmp:
        if args.mode=="diagnostic":
            root=pathlib.Path(tmp)
            prepare_diagnostic(root,args)
            build=None
        else:
            need(args.package is not None,"actual package required")
            root=args.package.resolve()
            build=verify_package(root)
        for engine in (["chromium","firefox"] if args.browser=="both" else [args.browser]):
            run_browser(root,args,engine,args.out/engine,build)

if __name__=="__main__":
    main()
