"""Independent candidate C0 oracle; not production code. Python 3.9+."""
import hashlib
import random
import struct
import unittest

LIMIT = 1 << 40
REGION = 409600
CHUNK = 6400
MAX_PAYLOAD = 65536
HEADER = struct.Struct('<4sHHI32s32sQ')
GENESIS = struct.Struct('<4sHHHH32s32sqqIIi32s')


def digest(domain, payload):
    return hashlib.sha256(domain + b'\0' + payload).digest()


def manifest(seed=bytes(range(32)), generator=bytes(range(32, 64))):
    return GENESIS.pack(b'STGM', 0, 1, 0, 0, seed, generator,
                        -LIMIT, LIMIT, REGION, CHUNK, 2100, bytes(32))


def world_id(raw):
    if len(raw) != GENESIS.size:
        raise ValueError('BadLength')
    magic, major, minor, pmajor, pminor, seed, gen, lo, hi, region, chunk, epoch, params = GENESIS.unpack(raw)
    if (magic, major, minor, pmajor, pminor) != (b'STGM', 0, 1, 0, 0):
        raise ValueError('UnsupportedVersion')
    if (lo, hi, region, chunk) != (-LIMIT, LIMIT, REGION, CHUNK) or not gen.strip(b'\0'):
        raise ValueError('InvalidManifest')
    return digest(b'STRATA/world/C0', raw)


def cell(x, size):
    if not -LIMIT <= x < LIMIT:
        raise ValueError('OutOfBounds')
    if size not in (REGION, CHUNK):
        raise ValueError('InvalidGrid')
    return divmod(x, size)


def grid_id(wid, kind, x, z):
    if len(wid) != 32 or kind not in (b'region', b'chunk'):
        raise ValueError('InvalidId')
    size = REGION if kind == b'region' else CHUNK
    if not all((-LIMIT // size) <= v <= (LIMIT - 1) // size for v in (x, z)):
        raise ValueError('OutOfBounds')
    return digest(b'STRATA/' + kind + b'/C0', wid + struct.pack('<qq', x, z))


def edge_id(wid, a, b):
    if len(a) != 32 or len(b) != 32 or a == b:
        raise ValueError('InvalidEdge')
    return digest(b'STRATA/edge/C0', wid + min(a, b) + max(a, b))


def decode_frame(raw, wid):
    if len(raw) < HEADER.size:
        raise ValueError('BadLength')
    magic, version, kind, length, world, sender, seq = HEADER.unpack_from(raw)
    if magic != b'STRF' or version != 0:
        raise ValueError('UnsupportedVersion')
    if kind not in (1, 2):
        raise ValueError('UnknownKind')
    if length > MAX_PAYLOAD or len(raw) != HEADER.size + length:
        raise ValueError('BadLength')
    if world != wid:
        raise ValueError('WorldMismatch')
    return kind, sender, seq, raw[HEADER.size:]


class ContractTests(unittest.TestCase):
    def test_world_identity(self):
        self.assertEqual(world_id(manifest()).hex(), GOLDEN)
        self.assertNotEqual(world_id(manifest(bytes(32))), world_id(manifest()))
        for raw in (manifest()[:-1], manifest()+b'\0', b'FAIL'+manifest()[4:], manifest(generator=bytes(32))):
            with self.assertRaises(ValueError):
                world_id(raw)

    def test_negative_boundary(self):
        self.assertEqual(cell(-1, CHUNK), (-1, CHUNK-1))
        self.assertEqual(cell(-CHUNK, CHUNK), (-1, 0))
        self.assertEqual(cell(0, CHUNK), (0, 0))
        for x in (-LIMIT-1, LIMIT):
            with self.assertRaises(ValueError):
                cell(x, CHUNK)

    def test_grid_property(self):
        rng = random.Random(20261201)
        for _ in range(10000):
            x = rng.randrange(-LIMIT, LIMIT)
            q, r = cell(x, CHUNK)
            self.assertEqual(q*CHUNK+r, x)
            self.assertTrue(0 <= r < CHUNK)
            self.assertEqual(q//(REGION//CHUNK), cell(x, REGION)[0])

    def test_id_and_edge_order(self):
        w = world_id(manifest())
        coords = [(-1,0),(0,0),(1,0),(0,-1)]
        expected = {p:grid_id(w,b'region',*p) for p in coords}
        self.assertEqual(expected, {p:grid_id(w,b'region',*p) for p in reversed(coords)})
        self.assertEqual(len(set(expected.values())), len(coords))
        a,b = expected[coords[0]],expected[coords[1]]
        self.assertEqual(edge_id(w,a,b), edge_id(w,b,a))
        self.assertNotEqual(a, grid_id(w,b'chunk',*coords[0]))
        with self.assertRaises(ValueError):
            grid_id(w,b'chunk',LIMIT,0)

    def test_frame(self):
        w = world_id(manifest())
        raw = HEADER.pack(b'STRF',0,1,3,w,bytes(32),9)+b'abc'
        self.assertEqual(decode_frame(raw,w),(1,bytes(32),9,b'abc'))
        for bad in (raw[:-1],raw+b'!',raw[:4]+b'\x01\x00'+raw[6:],
                    HEADER.pack(b'STRF',0,1,MAX_PAYLOAD+1,w,bytes(32),0),
                    HEADER.pack(b'STRF',0,99,0,w,bytes(32),0)):
            with self.assertRaises(ValueError):
                decode_frame(bad,w)
        with self.assertRaisesRegex(ValueError,'WorldMismatch'):
            decode_frame(raw,bytes(32))


GOLDEN = '96a1f5d290a7b2ae4d3fc5e6686a6f7d41ccf6fc70813257f9aceee156984768'
if __name__ == '__main__':
    unittest.main()
