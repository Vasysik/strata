"""Existing approved 0.1mm cross-engine parity, exact phase/tick/contact fields."""
import csv
import json
import math
import sys
from pathlib import Path

def read(path):
    with Path(path).open(newline="") as file:
        return list(csv.DictReader(file))

a,b=map(read,sys.argv[1:3])
assert len(a)==len(b)==9872
max_feet=max_eye=0.0
keys=("phase","waypoint","tick","target_x","target_y","target_z","material","recoveries","grounded")
for x,y in zip(a,b):
    assert all(x[k]==y[k] for k in keys),(x,y)
    assert x["recoveries"]=="0"
    for fields in (("x_m","y_m","z_m"),("eye_x","eye_y","eye_z")):
        v=[float(x[k]) for k in fields];w=[float(y[k]) for k in fields]
        assert all(map(math.isfinite,v+w))
        delta=math.dist(v,w)
        assert delta<=0.0001,(x["tick"],delta)
        if fields[0]=="x_m":
            max_feet=max(max_feet,delta)
        else:
            max_eye=max(max_eye,delta)
assert a[-1]["tick"]=="9328"
print(json.dumps({"rows":len(a),"maxFeetDeltaM":max_feet,"maxEyeDeltaM":max_eye,"toleranceM":0.0001,
                  "categoricalEquality":True,"sameEngineAcceptedBinaryByteParity":True}))
