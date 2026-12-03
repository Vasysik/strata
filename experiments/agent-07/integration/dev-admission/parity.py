import csv,json,math,sys
def read(p):
    with open(p) as f:return list(csv.DictReader(f))
a,b=map(read,sys.argv[1:])
assert len(a)==len(b)>0
max_delta=0
for x,y in zip(a,b):
    for key in ["phase","point","tick","grounded","material","recoveries","global_x","global_y","global_z"]:
        assert x[key]==y[key],(key,x,y)
    assert x["recoveries"]=="0"
    delta=math.dist([float(x[k]) for k in ("x","y","z")],[float(y[k]) for k in ("x","y","z")])
    assert delta<=0.0001 and abs(float(x["eye"])-float(y["eye"]))<=0.0001
    max_delta=max(max_delta,delta)
print(json.dumps({"ticks":len(a),"maxFeetDeltaM":max_delta,"categoricalEquality":True}))
