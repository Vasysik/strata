"""Reproduce the exact hash-verified ATW2 ZIP in CI using text source patches; no runtime network."""
import hashlib,io,sys,tempfile,zipfile,subprocess
from pathlib import Path
from build import H,ck,load,BASE,BASEP,repl
d=Path(__file__).parent;b=load(sys.argv[1],BASE);all={n:b.read(n) for n in b.namelist()};u=BASEP+'unified/';rr='player/render/renderer.js';ss='START_UNIFIED.py'
with tempfile.TemporaryDirectory() as t:
 p=Path(t)/'renderer.js';p.write_bytes(all[u+rr]);subprocess.run(['patch','--batch','--forward','--fuzz=0',str(p),str(d/'renderer.patch')],check=True);r=p.read_bytes()
ck(H(r)=='39b7e056288a093adf542e33c055ed1db8bd8a5d32a5952e709f082f40ebe4b1','changed renderer')
n=zipfile.ZipFile(io.BytesIO(all[u+'source/source47.zip'])).read('-1_0/nature.bin');a=(d/'atmosphere.mjs').read_bytes();sv=all[u+ss].decode()
sv=repl(sv,H(all[u+rr]),H(r));sv=repl(sv,'HOME=Path(__file__)',"PINS.update("+repr({'player/render/atmosphere.mjs':H(a),'player/render/atw-west.bin':H(n)})+")\nHOME=Path(__file__)")
all.update({u+rr:r,u+ss:sv.encode(),u+'player/render/atmosphere.mjs':a,u+'player/render/atw-west.bin':n,BASEP+'ПОГОДА.txt':(d/'PLAY.txt').read_bytes()})
with zipfile.ZipFile(sys.argv[2],'x',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
 for name,raw in sorted(all.items()):
  i=zipfile.ZipInfo(name,(1980,1,1,0,0,0));i.compress_type=zipfile.ZIP_DEFLATED;i.external_attr=0o100644<<16;z.writestr(i,raw,compresslevel=9)
ck(H(Path(sys.argv[2]).read_bytes())=='f640af796a63d5c6ae154c7aca87dc55e339f477ce6a24ed8b247700378470a1','not the independently joined weather+homes');print('exact join PASS')
