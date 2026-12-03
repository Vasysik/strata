"""Preserve original 37-lot, five-entry/no-QA launcher, MIME, source, CRLF and physical-W gates. Change only expected archive/wasm IDs and add frontier dependency to refusal checks."""
import hashlib,sys
from pathlib import Path
src=Path(sys.argv.pop(1));assert hashlib.sha256(src.read_bytes()).hexdigest()=='77cbc2c5dd5220b04830db6be89d9a94ff134a9de53c3d12bef66cf83a1c665c'
s=src.read_text().replace('agp1','wtc1').replace('e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b', '8f11a189dcd52b11319b17b85b566a6155c78545318b3ad1cfdce67ce8fa5097').replace('701335','727364').replace('bc4aab31fd714f9af0225d53588f226b53bef5b19a050d2cf696b8e91d68ac3a','37cd58383d4ca49b98894eea6f6b9727ff7bf801a54ef5760e4cfd95f76f79d9').replace('STRATA-West-and-Pond-local-dev','STRATA-west-frontier').replace("'player/successor-input/wtc1.wasm')]","'player/successor-input/wtc1.wasm','player/frontier/nature.wasm','player/frontier/frontier-page-worker.mjs')]")
exec(compile(s,str(src),'exec'),{'__name__':'__main__','__file__':str(src)})
