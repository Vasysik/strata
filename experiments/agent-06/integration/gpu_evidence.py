"""Validate A02 actual GPU audit against independent producer expectations."""
import re


def batch_keys(batches):
    return sorted((b["kind"], b["sourceHash"], tuple(b["origin"]), b["count"], b["sha256"])
                  for b in batches)


def validate_gpu(audit, review, digests):
    gpu = audit["gpu"]
    uv = audit["uv"]
    if gpu["backend"] != "WebGL2" or gpu["worldId"] != review["expected"]["world"]:
        raise ValueError("GPU backend/world mismatch")
    if gpu["sourceCatalog"] != review["sourceCatalog"]:
        raise ValueError("GPU source catalog mismatch")
    actual, expected = batch_keys(gpu["batches"]), batch_keys(review["expectedBatches"])
    if not actual or len(actual) != len(set(actual)) or actual != expected:
        raise ValueError("actual GPU batch bytes differ from independent native A05 catalog")
    if gpu["meshBytes"] != sum(b["count"] * 28 for b in gpu["batches"]):
        raise ValueError("GPU vertex byte count mismatch")
    for batch in gpu["batches"]:
        if (batch["count"] <= 0 or batch["count"] % 3
                or not re.fullmatch(r"[0-9a-f]{64}", batch["sha256"])):
            raise ValueError("invalid GPU batch")
        counts = batch["materials"]
        if (not counts or any(k not in {"1","2","3","4","5","6"} or type(v) is not int or v <= 0
                              for k,v in counts.items()) or sum(counts.values()) != batch["count"]):
            raise ValueError("GPU material counts mismatch")
    if (gpu["albedoSha256"] != digests["albedo"]
            or gpu["roughnessSha256"] != digests["roughness"]):
        raise ValueError("GPU atlas bytes differ from intended version")
    if uv["negativeCases"] != 2 or len(uv["actualOrigins"]) != len(gpu["batches"]):
        raise ValueError("missing UV phase checks")
    for item,batch in zip(uv["actualOrigins"],gpu["batches"],strict=True):
        expected_phase = [(int(v) % 100)/100 for v in batch["origin"]]
        if (item["origin"] != batch["origin"] or len(item["phase"]) != 3
                or not all(abs(a-b)<1e-10 for a,b in zip(item["phase"],expected_phase,strict=True))):
            raise ValueError("UV phase differs from exact world centimetres")
