"""Serve the exact indexed AGC2 cluster on request; development loopback only."""
import argparse
from http.server import HTTPServer, SimpleHTTPRequestHandler
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit
from serve_raw_successor import sha, read_bounded, require, one_id

CLUSTER_COMMIT="d8a0a3bf3d5c954d33151a92718e32323773a15d"
INDEX_SHA="954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da"
CONTENT_SHA="7faa2b3310cbade4df9748b711f11c08185b7b3fa670727344b0b541868b3119"
ROUTE=re.compile(r"/successor-input/agc2/([0-9a-f]{64})\.json")
MAX_RESPONSE=256*1024

def open_source(checkout, source_path, assignments_path, index_path):
    def git(*args):
        return subprocess.check_output(["git","-C",str(checkout),*args],text=True).strip()
    require(git("rev-parse","HEAD")==CLUSTER_COMMIT, "unexpected AGC2 generator commit")
    require(not git("status","--porcelain","--untracked-files=all","--","tools/metro"),
            "dirty AGC2 generator checkout")
    raw=read_bounded(source_path,32*1024*1024)
    tsv=read_bounded(assignments_path,4*1024*1024)
    index_bytes=read_bounded(index_path,32*1024)
    require(sha(index_bytes)==INDEX_SHA,"certified AGC2 index digest mismatch")
    index=json.loads(index_bytes)
    require(index["schema"]=="STRATA_A07_AGC2_CLUSTER_SOURCE_V1" and
            index["cluster_content_sha256"]==CONTENT_SHA and
            index["input_zip_sha256"]==sha(raw) and index["assignment_sha256"]==sha(tsv),
            "index, source and native assignments do not agree")
    pins={p["parcel_id"]:p for p in index["parcels"]}
    require(len(pins)==len(index["parcels"])==37 and
            all(one_id(p) and one_id(i["raw_sha256"]) for p,i in pins.items()),
            "invalid certified AGC2 parcel index")
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(checkout/"tools"/"metro"))
    mod=importlib.import_module("export_dev_causal_block")
    receipt,load,sites=mod.open_cluster(raw,tsv,radius_cm=11000)
    require(receipt["planning_context"]==index["planning_context"] and
            receipt["source_tile_sha256"]==index["source_tile_sha256"] and
            set(pins)<=set(sites),"unexpected cluster or source terrain")
    def get(parcel):
        p=pins.get(parcel)
        if p is None:
            raise KeyError(parcel)
        # No geometry disk cache: compute only the requested parcel from lot and actual ground on each GET.
        g=load(parcel)
        mod.ensure_inside_source(sites[parcel]["ordered_corners_xz_cm"],g["raw_development_collision_solids"])
        data=mod.canonical(g)
        require(0<len(data)<=MAX_RESPONSE and sha(data)==p["raw_sha256"] and
                g["decision"]["source_nature_sha256"]==index["source_tile_sha256"] and
                g["decision"]["decision_id"]==p["decision_id"] and
                g["a05_admission"] is None and g["a07_admission"] is None,
                "AGC2 generated parcel failed its independent source digest")
        return data
    return get

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("root","producer","source","assignments","index"):
        p.add_argument(n,type=Path)
    p.add_argument("--port",type=int,default=8080)
    a=p.parse_args()
    root=a.root.resolve()
    require((root/"index.html").is_file() and (root/"successor-entry.mjs").is_file(),"stage the shared player first")
    get=open_source(a.producer.resolve(),a.source,a.assignments,a.index)

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kw):
            super().__init__(*args,directory=str(root),**kw)
        def allowed_host(self):
            return self.headers.get("Host","").lower() in {
                f"127.0.0.1:{self.server.server_port}",f"localhost:{self.server.server_port}"}
        def serve_request(self,head=False):
            if not self.allowed_host():
                self.send_error(403,"Matching loopback host required")
                return
            url=urlsplit(self.path)
            m=ROUTE.fullmatch(url.path)
            if not m:
                if url.path.startswith("/successor-input/agc2/"):
                    self.send_error(404,"Unknown AGC2 request")
                elif head:
                    super().do_HEAD()
                else:
                    super().do_GET()
                return
            if head or url.query:
                self.send_error(404,"Unknown AGC2 request")
                return
            try:
                data=get(m.group(1))
            except KeyError:
                self.send_error(404,"Parcel absent from certified AGC2 index")
                return
            except ValueError as e:
                self.log_error("AGC2 source digest rejected: %s",e)
                self.send_error(409,"Authentic parcel failed its pinned source validation")
                return
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.end_headers();self.wfile.write(data)
        def do_GET(self):
            self.serve_request()
        def do_HEAD(self):
            self.serve_request(head=True)
    with HTTPServer(("127.0.0.1",a.port),Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/",flush=True);server.serve_forever()

if __name__=="__main__":
    main()
