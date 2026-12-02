"""Independent byte-level oracle; no Rust/WASM invocation."""
from hashlib import sha256
from struct import pack


def digest(data):
    return sha256(data).digest()


def domain(name, data):
    return digest(name + b"\0" + data)


def manifest(namespace, seed, generator, params):
    return (b"STRATAC1" + pack("<4H", 1, 0, 1, 0) + namespace + seed
            + generator + params + pack("<qqIIII", 10**12, 10**7, 400000, 10000, 100, 1))


def vec(x, y, z):
    return pack("<3q", x, y, z)


def box(a, b):
    return vec(*a) + vec(*b)


def ident(n):
    return bytes([n]) * 32


params = digest(b"fixture-parameters-v1")
source = manifest(b"strata-dev-a01\0\0", bytes(32), digest(b"fixture-generator-v1"), params)
context = b"STRDEV01" + source + digest(b"fixture-city-v1") + digest(b"fixture-grammar-v1")
dev = manifest(b"STRATA-CITY-DEV1", bytes(32), digest(context), params)
world = domain(b"STRATA/world/C1", dev)
anchor = vec(-50, 0, 250)
building = domain(b"STRATA/object/C1", world + pack("<I", 8) + ident(11) + anchor + pack("<IQ", 5, 0))
plan = (pack("<H", 2) + world + building + ident(11) + ident(12)
        + vec(-100, 0, 200) + box((0, -300, 0), (600, 4000, 800)) + pack("<HH", 0, 13)
        + pack("<I", 1) + ident(7) + pack("<HH", 1, 1) + box((0, 0, 0), (10, 300, 800))
        + pack("<I", 1) + ident(8) + box((10, 0, 0), (600, 300, 800))
        + pack("<I", 1) + ident(9) + ident(0) + ident(8) + box((0, 0, 50), (10, 200, 100))
        + pack("<BBI", 1, 0, 1) + vec(0, 0, 75)
        + ident(13) + ident(14) + anchor + pack("<III", 1, 5, 6)
        + b"\1" + ident(15) + ident(16) + pack("<I", 2)
        + digest(b"fixture-brief-v1") + ident(17) + pack("<HHHQI", 4, 3, 2, 1234567890, 2)
        + pack("<HIHI", 1, 123, 5, 10))
source_hash = domain(b"STRATA/record/DEV-CITY-v1", pack("<H", 4) + plan)
mesh = (pack("<H", 2) + world + pack("<qq", -1, 0) + source_hash + vec(-100, 0, 200)
        + pack("<BI", 0, 3) + pack("<iiiH", 0, 0, 0, 1)
        + pack("<iiiH", 0, 300, 0, 1) + pack("<iiiH", 0, 0, 800, 1)
        + pack("<IIII", 3, 0, 1, 2) + pack("<III", 1, 0, 3) + ident(7))
collider = (pack("<H", 2) + world + ident(19) + ident(7) + source_hash + vec(-100, 0, 200)
            + pack("<B", 0) + box((0, 0, 0), (10, 300, 800)) + pack("<I", 0))
for key, data in [("context", context), ("manifest", dev), ("context_id", world), ("plan", plan),
                  ("source_hash", source_hash), ("mesh", mesh),
                  ("mesh_hash", domain(b"STRATA/record/DEV-CITY-v1", pack("<H", 6) + mesh)),
                  ("collider", collider),
                  ("collider_hash", domain(b"STRATA/record/DEV-CITY-v1", pack("<H", 7) + collider))]:
    print(f"{key}={data.hex()}")
