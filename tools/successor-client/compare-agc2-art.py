"""Compare exact same position and view, while enforcing identical source and geometry inventories."""
import hashlib
import json
from pathlib import Path
import sys
a,b=map(Path,sys.argv[1:])
def load(p,n):return json.loads((p/n).read_text())
def camera(result):
    return {"feet":result["feet"],"view":result["view"],"yawCd":result["engine"]["yawCd"],
            "visibleRawParcels":result["engine"]["visibleRawParcels"]}
assert all(load(p,"result.json")["pass"] for p in (a,b))
for n in ("west-readback.json","middle-readback.json"):
    x,y=load(a,n),load(b,n)
    for k in ("batches","meshBytes","sourceCatalog","nearSourceCatalog","terrainWorldId","contextId"):
        assert x[k]==y[k],(n,k)
    assert x["albedoSha256"]!=y["albedoSha256"] and x["roughnessSha256"]!=y["roughnessSha256"]
    assert all(b["albedoSha256"]!=c["albedoSha256"] for b,c in zip(x["materialPages"],y["materialPages"],strict=True))
pairs={}
for label,camera_path,image in (("courtyard","result.json","west-generated-streets.png"),("avenue","avenue-camera.json","west-avenue.png")):
    x,y=[load(p,camera_path) for p in (a,b)]
    if label=="courtyard":x,y=x["before"],y["before"]
    cx,cy=camera(x),camera(y)
    drift_cm=max(abs(i-j) for i,j in zip(cx.pop("feet"),cy.pop("feet"),strict=True))
    assert cx==cy and drift_cm<=(0 if label=="courtyard" else 2),(label,camera(x),camera(y))
    ph=[hashlib.sha256((p/image).read_bytes()).hexdigest() for p in (a,b)]
    assert ph[0]!=ph[1]
    pairs[label]={"baselineCamera":camera(x),"weatherCamera":camera(y),"maxAxisDriftCm":drift_cm,"beforePNG":ph[0],"afterPNG":ph[1]}
print(json.dumps({"exactCourtyardCamera":True,"sameSourceAndGeometry":True,"artChanged":True,"comparisons":pairs},indent=2))
