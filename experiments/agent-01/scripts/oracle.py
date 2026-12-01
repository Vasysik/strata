"""Independent stdlib oracle; stdout is the canonical golden text."""
import hashlib
import struct

MAX = 10**12
REGION = 400000
U64_MAX = 2**64 - 1
CASES = [(-400001,-1,1,0,0),(-400000,0,1,0,0),(-1,399999,2,7,3),
         (0,400000,2,7,3),(MAX,-MAX,3,U64_MAX,U64_MAX)]

for seed in (bytes(32),bytes(range(32))):
    manifest = (b'STRATA01' + struct.pack('<HIH',1,1,1)
                + b'strata-dev-a01\0\0' + seed + struct.pack('<qII',MAX,100,REGION))
    assert len(manifest) == 80
    world = hashlib.sha256(manifest).digest()
    print('world='+world.hex())
    for x,z,s,o,c in CASES:
        key=world+struct.pack('<IqqQ',s,x,z,o)
        sample=hashlib.sha256(b'STRATA/sample/v1\0'+key+struct.pack('<Q',c)).digest()
        obj=hashlib.sha256(b'STRATA/object/v1\0'+key).hexdigest()
        print(f'{x},{z},{s},{o},{c}:{x//REGION},{z//REGION}:{int.from_bytes(sample[:8],"little"):016x}:{obj}')
