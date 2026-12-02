"""Exact Windows producer framing fix; no byte permissiveness or browser bypass."""
from pathlib import Path
import hashlib
def one(s,a,b):
 assert s.count(a)==1,(a,s.count(a))
 return s.replace(a,b,1)
def fix(root:Path):
 script=root/'unified'/'START_UNIFIED.py'
 s=script.read_text(encoding='utf-8')
 a="  else:raw=raw.removesuffix(b'\\n')"
 b="  else:raw=raw[:-2] if raw.endswith(b'\\r\\n') else raw.removesuffix(b'\\n')"
 script.write_text(one(s,a,b),encoding='utf-8')
 # Simulate stdout framing independent of the host. The actual pinned digest remains the gate.
 fixture=b'{"actual":"payload"}'
 h=hashlib.sha256(fixture).digest()
 normalize=lambda raw:raw[:-2] if raw.endswith(b'\r\n') else raw.removesuffix(b'\n')
 assert hashlib.sha256((fixture+b'\r\n').removesuffix(b'\n')).digest()!=h
 for v in [fixture,fixture+b'\n',fixture+b'\r\n']:assert hashlib.sha256(normalize(v)).digest()==h
 for v in [fixture+b'\r',fixture+b'\r\n\r\n',fixture+b'\n\n',fixture+b' \r\n',b'X'+fixture+b'\r\n']:assert hashlib.sha256(normalize(v)).digest()!=h
