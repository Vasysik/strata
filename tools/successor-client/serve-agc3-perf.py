"""Profile exact server producer calls without editing the served runtime."""
import importlib
import importlib.util
import json
import sys
from pathlib import Path
from time import perf_counter_ns, time_ns


def run():
    if len(sys.argv) < 8:
        raise SystemExit("usage: serve-agc3-perf.py EXACT_SERVER LOG PLAYER PRODUCER ZIP ASSIGNMENTS INDEX [...]")
    script, logfile, *argv = sys.argv[1:]
    exact = Path(script).resolve()
    source = Path(argv[1]).resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(exact.parent))
    sys.path.insert(0, str(source / "tools/metro"))
    spec = importlib.util.spec_from_file_location("exact_agc3_server", exact)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    original_open_source = m.open_source
    original_open_street = m.open_street
    producer = importlib.import_module("export_dev_heavy_ensemble")
    original_open_ensemble = producer.open_ensemble
    last = {}
    out = Path(logfile).open("w", buffering=1, encoding="utf-8")

    def record(kind, parcel, start, real, status, details):
        out.write(json.dumps({"kind": kind, "parcel": parcel, "epochStartMs": real / 1e6,
                              "durationMs": (perf_counter_ns()-start) / 1e6,
                              "status": status, **details})+"\n")

    def wrapped_ensemble(*a, **kw):
        meta, roster, prior, load = original_open_ensemble(*a, **kw)

        def generate(parcel):
            start = perf_counter_ns()
            try:
                return load(parcel)
            finally:
                last[parcel] = (perf_counter_ns()-start)/1e6

        return meta, roster, prior, generate

    def wrapped_source(*a, **kw):
        start, real = perf_counter_ns(), time_ns()
        get = original_open_source(*a, **kw)
        record("source-open", None, start, real, "ok", {})

        def parcel(pid):
            s, t = perf_counter_ns(), time_ns()
            status = "error"
            output = None
            try:
                output = get(pid)
                status = "ok"
                return output
            finally:
                generate_ms = last.pop(pid, None)
                record("parcel", pid, s, t, status,
                       {"generatorMs": generate_ms, "bytes": len(output) if output is not None else None})

        return parcel

    def wrapped_street(*a, **kw):
        get = original_open_street(*a, **kw)
        seen = False

        def street():
            nonlocal seen
            s, t = perf_counter_ns(), time_ns()
            status = "error"
            try:
                data = get()
                status = "ok"
                return data
            finally:
                record("street", None, s, t, status, {"cached": seen})
                if status == "ok":
                    seen = True

        return street

    producer.open_ensemble = wrapped_ensemble
    m.open_source = wrapped_source
    m.open_street = wrapped_street
    sys.argv = [script, *argv]
    m.main()


if __name__ == "__main__":
    run()
