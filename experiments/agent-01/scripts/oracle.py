"""Independent A01 C1 golden-vector oracle; production code is Rust only."""
import hashlib
import struct
def digest(domain, payload):
    return hashlib.sha256(domain.encode() + b'\0' + payload).digest()
LIMIT = 10**12
VERTICAL = 10**7
REGION = 400000
CHUNK = 10000
CASES = [(-REGION-1,-1,1,0,0),(-REGION,0,2,0,0),
         (-1,CHUNK-1,3,7,3),(0,CHUNK,8,7,3),
         (LIMIT-1,-LIMIT,13,2**64-1,2**64-1)]
for seed in (bytes(range(32)), bytes(32)):
    manifest = struct.pack('<8sHHHH16s32s32s32sqqIIII', b'STRATAC1',1,0,1,0,
        b'strata-dev-a01\0\0',seed,hashlib.sha256(b'fixture-generator-v1').digest(),
        hashlib.sha256(b'fixture-parameters-v1').digest(),LIMIT,VERTICAL,REGION,CHUNK,100,1)
    assert len(manifest) == 160
    world = digest('STRATA/world/C1',manifest)
    print('world='+world.hex())
    print('manifest='+manifest.hex())
    for x,z,s,slot,draw in CASES:
        reg = digest('STRATA/region/C1',world+struct.pack('<qq',x//REGION,z//REGION))
        chunk = digest('STRATA/chunk/C1',world+struct.pack('<qq',x//CHUNK,z//CHUNK))
        obj = digest('STRATA/object/C1',world+struct.pack('<I',s)+reg+struct.pack('<qqqIQ',x,0,z,1,slot))
        sample = int.from_bytes(digest('STRATA/sample/C1',obj+struct.pack('<Q',draw))[:8],'little')
        print(f'{x},{z},{s},{slot},{draw}:{reg.hex()}:{chunk.hex()}:{obj.hex()}:{sample:016x}')

# Independent C1 extension: clipped macro cells, custom world bounds, semantic lineage.
manifest = struct.pack('<8sHHHH16s32s32s32sqqIIII', b'STRATAC1',1,0,1,0,
    b'strata-dev-a01\0\0',bytes(range(32)),hashlib.sha256(b'fixture-generator-v1').digest(),
    hashlib.sha256(b'fixture-parameters-v1').digest(),6400001,12345,REGION,CHUNK,6,2)
world = digest('STRATA/world/C1',manifest)
print('extended-manifest='+manifest.hex())
print('extended-world='+world.hex())
def grid(kind, x, z):
    return digest('STRATA/'+kind+'/C1', world+struct.pack('<qq', x,z))
def edge(kind, a,b):
    ids=sorted((grid(kind,*a),grid(kind,*b)))
    domain='macro-edge' if kind=='macro' else 'edge'
    return digest('STRATA/'+domain+'/C1',world+b''.join(ids))
print('macro(-2,0)='+grid('macro',-2,0).hex())
print('macro-edge(-2,-1)='+edge('macro',(-2,0),(-1,0)).hex())
print('region-edge(-1,0)='+edge('region',(-1,0),(0,0)).hex())
parent=bytes(32)
for name,stage,y,epoch,slot in [('settlement',3,1234,1,1),('parcel',6,1234,2,2),
                                ('building',8,1234,3,3),('component',9,2345,3,4)]:
    parent=digest('STRATA/object/C1',world+struct.pack('<I',stage)+parent+
                  struct.pack('<qqqIQ',-100,y,100,epoch,slot))
    print(name+'='+parent.hex())
bound=2**63+1
cutoff=(2**64//bound)*bound
draw=4
while True:
    value=int.from_bytes(digest('STRATA/sample/C1',parent+struct.pack('<Q',draw))[:8],'little')
    if value<cutoff:
        break
    draw+=1
print(f'bounded-start=4,bound={bound},accepted={draw},value={value%bound}')
