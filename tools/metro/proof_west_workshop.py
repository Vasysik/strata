"""Local-only Chromium proof from generated buffers; does not launch/change the game."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

def proof(native,payload,out,chromium):
    root=Path(__file__).parent
    served={"/":(root/"west-workshop-proof.html","text/html"),"/west-workshop-room.mjs":(root/"west-workshop-room.mjs","text/javascript"),
            "/native.json":(native,"application/json"),"/west-workshop-fitout.json":(payload,"application/json")}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path not in served:self.send_error(404);return
            p,m=served[self.path];b=p.read_bytes()
            self.send_response(200);self.send_header("Content-Type",m);self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
        def log_message(self,*a):pass
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path=chromium,args=["--use-angle=swiftshader","--enable-unsafe-swiftshader"])
            p=b.new_page(viewport={"width":1450,"height":760},device_scale_factor=1);errors=[]
            p.on("pageerror",lambda e:errors.append(str(e)))
            p.goto("http://127.0.0.1:"+str(server.server_port));p.wait_for_function("window.proofReady === true")
            before=p.screenshot(path=str(out));assert p.evaluate("window.proofState().service")=="open"
            assert p.evaluate("window.proofToggle(1).service")=="closed"
            after=p.screenshot();assert before!=after
            assert p.evaluate("window.proofToggle(1).service")=="open"
            assert p.screenshot()==before and not errors
            b.close();return {"screenshot_sha256":hashlib.sha256(before).hexdigest(),"reopened_frame_equals_original":True,"scope":"isolated diagnostic WebGL, not game or A07"}
    finally:server.shutdown();server.server_close()
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("native",type=Path);p.add_argument("payload",type=Path);p.add_argument("out",type=Path);p.add_argument("--chromium",default="/usr/bin/chromium")
    a=p.parse_args();print(json.dumps(proof(a.native,a.payload,a.out,a.chromium)))

