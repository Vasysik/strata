"""Regenerate proof inputs from the game's exact existing producers, not from routes scraped from QA."""
import importlib.util,sys
from pathlib import Path
src,out=map(Path,sys.argv[1:]);out.mkdir(parents=True,exist_ok=True)
s=importlib.util.spec_from_file_location('worldbase',src/'unified/START_UNIFIED.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m);m.verify();lot=m.get_sources();assets=m.generated_assets()
for key,pid in [('b481','b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f'),('736c','736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641')]:
 (out/(key+'-base.json')).write_bytes(lot(pid));(out/(key+'-route-input.json')).write_bytes(assets('agw2-house-'+key+'.json'))
(out/'lower-route-input.json').write_bytes(assets('hillside-lower.json'))
