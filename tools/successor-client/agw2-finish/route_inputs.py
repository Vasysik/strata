import importlib.util,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve();out=Path(__file__).parent
spec=importlib.util.spec_from_file_location('offline_west',root/'unified/START_UNIFIED.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.verify();make=m.generated_assets()
for key,role in [('b481','agw2-house-b481.json'),('736c','agw2-house-736c.json'),('lower','hillside-lower.json')]:
 (out/(key+'-route-input.json')).write_bytes(make(role))
