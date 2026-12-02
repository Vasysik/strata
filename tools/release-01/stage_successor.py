"""Admit exact A03 producer archive and stage bounded region-streaming consumer."""
import hashlib
import pathlib
import shutil
import subprocess
import tempfile
import zipfile

ROOT=pathlib.Path(__file__).resolve().parent
ARCHIVE='a2a754318a63a9c16ed88e634a0b603616b3b81174f7eac3b1b1df969be6aa7c'
PINS={'nature-regions.mjs':('e755316e19af2392b8a00e70b45e10b43e38ea10fd29feb3d8abfa869ec197da',2660),
      'nature_wasm.wasm':('80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5',92886)}
RUNTIME=('region-cache.mjs','region-client.mjs','region-worker.mjs','successor-map.mjs')
TESTS=('test-region.mjs','test-region-worker.mjs')
def stage_successor(archive,site):
    assert hashlib.sha256(archive.read_bytes()).hexdigest()==ARCHIVE,'A03 archive digest'
    dest=site/'successor';dest.mkdir(exist_ok=False)
    with zipfile.ZipFile(archive) as z:
        names=z.namelist();assert len(names)==len(set(names))==14 and sum(i.file_size for i in z.infolist())<1024*1024
        for name,(expected,size) in PINS.items():
            b=z.read(name);assert len(b)==size and hashlib.sha256(b).hexdigest()==expected,name
            (dest/name).write_bytes(b)
    for name in RUNTIME:shutil.copyfile(ROOT/'successor'/name,dest/name)
    with tempfile.TemporaryDirectory() as d:
        work=pathlib.Path(d)
        for name in (*PINS,*RUNTIME):shutil.copyfile(dest/name,work/name)
        for name in TESTS:shutil.copyfile(ROOT/'successor'/name,work/name)
        for name in RUNTIME:subprocess.run(['node','--check',str(work/name)],check=True)
        subprocess.run(['node',str(work/'test-region.mjs')],check=True)
