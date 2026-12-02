"""Serve the exact indexed AGC3 cluster on request; development loopback only."""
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

CLUSTER_COMMIT="7536a821bf7e4f6ea630fe3071079353d9d9f578"
INDEX_SHA="188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
BASELINE_SHA="954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da"
CONTENT_SHA="76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6"
ROUTE=re.compile(r"/successor-input/agc3/([0-9a-f]{64})\.json")
MAX_RESPONSE=512*1024
STREET_COMMIT="76394658396ec3325e43446f6f990aaee11c44f3"
STREET_SHA="dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c"
STREET_PATH="/successor-input/street-rational.json"

INTERIOR_PATH="/successor-input/authored-interiors.json"
INTERIOR_COMMIT="ea45c8a6092ad72ea70c27d3193263c9b782cfb2"
INTERIOR_SHA="be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2"

def open_interior(checkout, source_path, assignments_path):
    def git(*args):
        return subprocess.check_output(["git","-C",str(checkout),*args],text=True).strip()
    require(git("rev-parse","HEAD")==INTERIOR_COMMIT and not git("status","--porcelain","--untracked-files=all","--","tools/metro"),
            "Require exact authored interior checkout")
    metro=checkout/"tools/metro"
    raw=read_bounded(source_path,32*1024*1024)
    assignments=read_bounded(assignments_path,4*1024*1024)
    baseline=read_bounded(metro/"agc2-cluster-index.json",32*1024)
    result=None
    def load():
        nonlocal result
        if result is None:
            sys.path.insert(0,str(metro))
            try:
                m=importlib.import_module("export_dev_heavy_apartments")
                data=m.canonical(m.build(raw,assignments,baseline))
            finally:
                sys.path.pop(0)
            require(len(data)==483175 and sha(data)==INTERIOR_SHA,"Generated tower interiors fail independent source digest")
            result=data
        return result
    return load

def open_street(checkout, source_path, assignments_path):
    def git(*args):
        return subprocess.check_output(["git","-C",str(checkout),*args],text=True).strip()
    require(git("rev-parse","HEAD")==STREET_COMMIT and
            not git("status","--porcelain","--untracked-files=all","--","tools/metro"),
            "Require exact clean official City source candidate for unengineered road layer")
    metro=checkout/"tools/metro"
    raw=read_bounded(source_path,32*1024*1024)
    tsv=read_bounded(assignments_path,4*1024*1024)
    prior=read_bounded(metro/"agc2-cluster-index.json",32*1024)
    mod=None
    result=None
    def load():
        nonlocal mod,result
        if result is None:
            sys.path.insert(0,str(metro))
            try:
                mod=importlib.import_module("export_dev_rational_street")
                package=mod.build(raw,tsv,prior)
                content=mod.canonical(package)
            finally:
                sys.path.pop(0)
            require(len(content)==17928 and sha(content)==STREET_SHA and package["has_new_collision"] is False,
                    "Exact natural road overlay independently rejected")
            result=content
        return result
    return load

def open_source(checkout, source_path, assignments_path, index_path):
    def git(*args):
        return subprocess.check_output(["git","-C",str(checkout),*args],text=True).strip()
    require(git("rev-parse","HEAD")==CLUSTER_COMMIT, "unexpected AGC3 generator commit")
    require(not git("status","--porcelain","--untracked-files=all","--","tools/metro"),
            "dirty AGC3 generator checkout")
    raw=read_bounded(source_path,32*1024*1024)
    tsv=read_bounded(assignments_path,4*1024*1024)
    index_bytes=read_bounded(index_path,64*1024)
    baseline=read_bounded(checkout/"tools/metro/agc2-cluster-index.json",32*1024)
    require(sha(baseline)==BASELINE_SHA,"Exact original City parcel source index required")
    require(sha(index_bytes)==INDEX_SHA,"certified AGC3 index digest mismatch")
    index=json.loads(index_bytes)
    require(index["schema"]=="STRATA_A07_AGC2_ENSEMBLE_SOURCE_V1" and
            index["ensemble_content_sha256"]==CONTENT_SHA and
            index["input_zip_sha256"]==sha(raw) and index["assignment_sha256"]==sha(tsv),
            "index, source and native assignments do not agree")
    pins={p["parcel_id"]:p for p in index["parcels"]}
    require(len(pins)==len(index["parcels"])==37 and
            all(one_id(p) and one_id(i["raw_sha256"]) for p,i in pins.items()),
            "invalid certified AGC3 parcel index")
    sys.dont_write_bytecode=True
    sys.path.insert(0,str(checkout/"tools"/"metro"))
    mod=importlib.import_module("export_dev_heavy_ensemble")
    meta,roster,_prior,load=mod.open_ensemble(raw,tsv,baseline)
    require(meta["planning_context"]==index["planning_context"] and set(pins)==set(roster),
            "Wrong ensemble planning context or source roster")
    def get(parcel):
        p=pins.get(parcel)
        if p is None:
            raise KeyError(parcel)
        g,_role=load(parcel)  # No aggregate generation in the request server and no mesh disk cache.
        data=mod.canonical(g)
        require(0<len(data)<=MAX_RESPONSE and sha(data)==p["raw_sha256"] and g["parcel_id"]==parcel and
                len(g["raw_development_collision_solids"])==p["solid_count"],
                "AGC3 emitted geometry does not match independent source SHA")
        if p["record_kind"]=="civic_access_draft_v1":
            require("decision" not in g and g["content_sha256"]==p["civic_access_content_sha256"] and
                    g["source_tile_sha256"]==p["source_nature_tile_sha256"],"Typed civic source mismatch")
        else:
            require(p["record_kind"]=="building_draft_v1" and g["decision"]["decision_id"]==p["decision_id"] and
                    g["decision"]["source_nature_sha256"]==p["source_nature_tile_sha256"],"Ordinary source mismatch")
        return data
    return get

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("root","producer","source","assignments","index"):
        p.add_argument(n,type=Path)
    p.add_argument("--street-producer",type=Path,required=False)
    p.add_argument("--interior-producer",type=Path,required=False)
    p.add_argument("--port",type=int,default=8080)
    a=p.parse_args()
    root=a.root.resolve()
    require((root/"index.html").is_file() and (root/"successor-entry.mjs").is_file(),"stage the shared player first")
    get=open_source(a.producer.resolve(),a.source,a.assignments,a.index)
    street=open_street(a.street_producer.resolve(),a.source,a.assignments) if a.street_producer else None
    interior=open_interior(a.interior_producer.resolve(),a.source,a.assignments) if a.interior_producer else None

    class Handler(SimpleHTTPRequestHandler):
        extensions_map={**SimpleHTTPRequestHandler.extensions_map,".mjs":"text/javascript",".js":"text/javascript",".wasm":"application/wasm"}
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
            if url.path in (STREET_PATH,INTERIOR_PATH):
                build=street if url.path==STREET_PATH else interior
                if build is None or head or url.query:
                    self.send_error(404,"Overlay source not enabled")
                    return
                try:data=build()
                except ValueError as e:
                    self.log_error("Street overlay source digest rejected: %s",e)
                    self.send_error(409,"Source terrain rejected")
                    return
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(data)))
                self.send_header("Cache-Control","no-store")
                self.end_headers();self.wfile.write(data)
                return
            m=ROUTE.fullmatch(url.path)
            if not m:
                if url.path.startswith("/successor-input/agc3/"):
                    self.send_error(404,"Unknown AGC3 request")
                elif head:
                    super().do_HEAD()
                else:
                    super().do_GET()
                return
            if head or url.query:
                self.send_error(404,"Unknown AGC3 request")
                return
            try:
                data=get(m.group(1))
            except KeyError:
                self.send_error(404,"Parcel absent from certified AGC3 index")
                return
            except ValueError as e:
                self.log_error("AGC3 source digest rejected: %s",e)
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
