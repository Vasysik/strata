"""C1 independent stdlib oracle, not a second production implementation."""
import hashlib
import struct
def digest(domain, payload):
    return hashlib.sha256(domain.encode() + b'\0' + payload).digest()
LIMIT = 1 << 40
REGION = 409600
CHUNK = 6400
CASES = [(-REGION-1,-1,1,0,0),(-REGION,0,1,0,0),
         (-1,CHUNK-1,2,7,3),(0,CHUNK,3,7,3),
         (LIMIT-1,-LIMIT,4,2**64-1,2**64-1)]
for seed in (bytes(range(32)), bytes(32)):
    manifest = struct.pack('<4sHHHH32s32sqqIIi32s16s', b'STGM',0,2,0,0,
        seed,bytes(range(32,64)),-LIMIT,LIMIT,REGION,CHUNK,2100,
        digest('STRATA/params/C1',bytes([1,0,0,0])),b'strata-dev-a01\0\0')
    assert len(manifest) == 152
    world = digest('STRATA/world/C1',manifest)
    print('world='+world.hex())
    print('manifest='+manifest.hex())
    for x,z,s,slot,draw in CASES:
        reg = digest('STRATA/region/C1',world+struct.pack('<qq',x//REGION,z//REGION))
        chunk = digest('STRATA/chunk/C1',world+struct.pack('<qq',x//CHUNK,z//CHUNK))
        semantic = struct.pack('<qqQ',x,z,slot)
        key = world+struct.pack('<H',s)+reg+struct.pack('<I',len(semantic))+semantic
        obj = digest('STRATA/object/C1',key)
        sample = int.from_bytes(digest('STRATA/sample/C1',key+struct.pack('<QI',draw,0))[:8],'little')
        print(f'{x},{z},{s},{slot},{draw}:{reg.hex()}:{chunk.hex()}:{obj.hex()}:{sample:016x}')
