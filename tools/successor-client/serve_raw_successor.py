"""Serve verified, on-demand #47 DEV raw geometry on loopback; never admit it to physics."""
import argparse
import hashlib
from http.server import SimpleHTTPRequestHandler, HTTPServer
import importlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

GENERATOR_COMMIT = "254c0f0c2b244caf951609de2bae41d64c1a32bb"
SCHEMA = "strata-a10-raw-producer-v1"
RAW_ROUTE = re.compile(r"/successor-input/raw-exteriors/([0-9a-f]{64})\.json")
ID = re.compile(r"[0-9a-f]{64}")
MAX_RESPONSE = 2 * 1024 * 1024
MAX_PINNED_PARCELS = 4

def sha(b):
    return hashlib.sha256(b).hexdigest()

def one_id(value):
    return isinstance(value, str) and ID.fullmatch(value) is not None

def require(test, message):
    if not test:
        raise ValueError(message)

def read_bounded(path, cap):
    require(0 < path.stat().st_size <= cap, f"invalid source length: {path.name}")
    return path.read_bytes()

def producer(checkout):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(checkout), *args], text=True).strip()
    require(git("rev-parse", "HEAD") == GENERATOR_COMMIT, "unexpected generator commit")
    require(not git("status", "--porcelain", "--untracked-files=all", "--", "tools/metro"),
            "dirty producer files")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(checkout / "tools" / "metro"))
    return importlib.import_module("export_dev_exteriors")

def source(producer_module, raw, assignments, region, district, radius):
    site = producer_module.intake(raw, region, district, radius)
    load = producer_module.open_region(raw, assignments, region, district, radius)
    return site, load

def load_bound(module, load, parcel, nature_sha=None):
    value = load(parcel)
    require(value["parcel_id"] == value["decision"]["parcel_id"] == parcel,
            "wrong generated parcel")
    require(value["a05_admission"] is None and value["a07_admission"] is None and
            value["decision"]["engineered_foundation_accepted"] is False and
            value["decision"]["access"]["foot_access_accepted"] is False,
            "raw producer cannot emit admission")
    require(nature_sha is None or value["decision"]["source_nature_sha256"] == nature_sha,
            "wrong source terrain")
    data = module.canonical(value)
    require(0 < len(data) <= MAX_RESPONSE, "raw generated response exceeds byte bound")
    return value, data

def make_pins(module, raw, assignments, region, district, radius, parcels):
    require(0 < len(parcels) <= MAX_PINNED_PARCELS and len(parcels) == len(set(parcels)) and
            all(one_id(p) for p in parcels), "invalid pinned parcel set")
    site, load = source(module, raw, assignments, region, district, radius)
    records, nature_ids = {}, set()
    for parcel in parcels:
        value, data = load_bound(module, load, parcel)
        nature_ids.add(value["decision"]["source_nature_sha256"])
        records[parcel] = sha(data)
    require(len(nature_ids) == 1, "raw producer pins span multiple source terrain receipts")
    return {"schema":SCHEMA, "producerCommit":GENERATOR_COMMIT, "archiveSha256":sha(raw),
            "assignmentSha256":sha(assignments), "planningContextId":site["planning_context"],
            "natureSha256":nature_ids.pop(), "region":list(region), "district":district,
            "radiusCm":radius, "parcels":records}

def serve(root, module, raw, assignments, pins, port):
    require(pins.get("schema") == SCHEMA and pins.get("producerCommit") == GENERATOR_COMMIT,
            "raw producer pin schema/commit")
    for field in ("archiveSha256", "assignmentSha256", "planningContextId", "natureSha256"):
        require(one_id(pins.get(field)), f"missing exact source pin: {field}")
    require(sha(raw) == pins["archiveSha256"] and sha(assignments) == pins["assignmentSha256"],
            "raw artifact or native assignments hash mismatch")
    region, district, radius = pins.get("region"), pins.get("district"), pins.get("radiusCm")
    require(isinstance(region,list) and len(region) == 2 and
            all(type(v) is int and abs(v)<=1000000 for v in region) and
            type(district) is int and 0<=district<=31 and type(radius) is int and 1<=radius<=100000,
            "invalid pinned intake coordinates")
    parcels = pins.get("parcels")
    require(isinstance(parcels, dict) and 0<len(parcels)<=MAX_PINNED_PARCELS and
            all(one_id(p) and one_id(h) for p,h in parcels.items()), "invalid pinned raw parcels")
    site, load = source(module, raw, assignments, tuple(region), district, radius)
    require(site["planning_context"] == pins["planningContextId"] and
            set(parcels) <= {s["parcel_id"] for s in site["sites"]}, "foreign planning context or parcel")
    require((root / "index.html").is_file() and (root / "successor-entry.mjs").is_file(),
            "Stage the real A10 successor entry before serving")

    class Handler(SimpleHTTPRequestHandler):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,directory=str(root),**kwargs)
        def allowed_host(self):
            return self.headers.get("Host","").lower() in {
                f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
        def serve_request(self, head=False):
            if not self.allowed_host():
                self.send_error(403,"Development server requires the matching loopback host")
                return
            parsed = urlsplit(self.path)
            match = RAW_ROUTE.fullmatch(parsed.path)
            if not match:
                if parsed.path.startswith("/successor-input/raw-exteriors/"):
                    self.send_error(404,"Unknown raw request")
                elif head:
                    super().do_HEAD()
                else:
                    super().do_GET()
                return
            parcel = match.group(1)
            if head or parsed.query or parcel not in parcels:
                self.send_error(404,"Unregistered raw parcel")
                return
            try:
                # The actual producer is called per request. No mesh was generated or cached at server startup.
                _, data = load_bound(module,load,parcel,pins["natureSha256"])
                require(sha(data)==parcels[parcel],"raw parcel digest differs from its independent pin")
            except (ValueError, KeyError) as e:
                self.log_error("Raw geometry rejected for %s: %s",parcel,e)
                self.send_error(409,"Raw parcel failed source-bound generation")
                return
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Length",str(len(data)))
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            self.wfile.write(data)
        def do_GET(self):
            self.serve_request()
        def do_HEAD(self):
            self.serve_request(head=True)

    # Single request worker bounds CPU use; no arbitrary world coordinates are accepted.
    with HTTPServer(("127.0.0.1",port),Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/",flush=True)
        server.serve_forever()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--producer-checkout",type=Path,required=True)
    p.add_argument("--archive",type=Path,required=True)
    p.add_argument("--assignments",type=Path,required=True)
    sub=p.add_subparsers(dest="action",required=True)
    start=sub.add_parser("serve")
    start.add_argument("root",type=Path)
    start.add_argument("pins",type=Path)
    start.add_argument("--port",type=int,default=8080)
    make=sub.add_parser("make-pins")
    make.add_argument("rx",type=int)
    make.add_argument("rz",type=int)
    make.add_argument("district",type=int)
    make.add_argument("--radius-cm",type=int,default=18000)
    make.add_argument("--parcel",action="append",required=True)
    a=p.parse_args()
    module=producer(a.producer_checkout.resolve())
    raw=read_bounded(a.archive,32*1024*1024)
    assignment=read_bounded(a.assignments,4*1024*1024)
    if a.action=="make-pins":
        print(json.dumps(make_pins(module,raw,assignment,(a.rx,a.rz),a.district,a.radius_cm,a.parcel),
                         sort_keys=True))
    else:
        serve(a.root.resolve(),module,raw,assignment,json.loads(read_bounded(a.pins,10000)),a.port)

if __name__=="__main__":
    main()
