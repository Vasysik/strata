"""Strict A04 revised-schema adapter for the pinned A06 exporter.
Only extend the schema gate on a disposable source copy; the exact revised city
bytes (including source hash) go into A06 Rust unchanged. All A06 checks remain."""
import hashlib,json,sys
from pathlib import Path
src,city,out=map(Path,sys.argv[1:])
raw=city.read_bytes();assert hashlib.sha256(raw).hexdigest()=="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
d=json.loads(raw);assert d["schema"]=="strata-urban-development-v2-diagnostic" and d["source_city_sha256"]=="94f0f42761ae6a3e0b3b259f5785c41c80789dd6f20210d68532fe1655dc994c"
assert all(l["state_event"]==l["event"] for f in d["frames"] for t in f["towns"] for l in t["lots"])
text=src.read_text();old='assert d["schema"] == "strata-urban-development-v1"'
assert text.count(old)==1
out.write_text(text.replace(old,'assert d["schema"] == "strata-urban-development-v2-diagnostic"'))
print("Revised city source unchanged; A06 schema-only compatibility adapter")
