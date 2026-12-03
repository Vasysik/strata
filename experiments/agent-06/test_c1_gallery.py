"""Adapter tests use small explicit synthetic records; not art evidence."""
import hashlib
import struct
import unittest

from c1_gallery import match_history, source_components, triangles


def fixture():
    world, building, parcel, birth, decline, component = [f"{i:064x}" for i in range(1, 7)]
    data = {"schema": "a04-s1-v2", "world": world, "events": [
        {"id": birth, "parcel": parcel, "kind": 6, "epoch": 3,
         "maintenance": 1000, "abandoned": False, "predecessors": []},
        {"id": decline, "parcel": parcel, "kind": 9, "epoch": 6,
         "maintenance": 150, "abandoned": True, "predecessors": [birth]},
    ], "epochs": []}
    for epoch, age, history, maintenance, abandoned in [
        (3, 0, birth, 1000, False), (5, 50, birth, 1000, False), (6, 85, decline, 150, True)
    ]:
        data["epochs"].append({"epoch": epoch, "parcels": [
            {"id": parcel, "history": history, "c1_typology": 1,
             "age_years": age, "maintenance": maintenance, "abandoned": abandoned}
        ]})
    record = (b"\x01\x00" + bytes.fromhex(world+building+parcel+decline) +
              bytes(72) + struct.pack("<HHI", 1, 9, 1) +
              struct.pack("<32sHH6q", bytes.fromhex(component), 1, 2, 0, 0, 0, 100, 200, 300))
    csv = ("component,role,material,min_x,min_y,min_z,max_x,max_y,max_z\n"
           + f"{component},1,2,0,0,0,100,200,300\n").encode()
    source = hashlib.sha256(b"STRATA/record/C1\0\x04\x00" + record).hexdigest()
    metadata = f"building={building}\nsource_hash={source}\n"
    return data, record, csv, metadata


class TestAdapter(unittest.TestCase):
    def test_same_parcel_and_material(self):
        data, record, csv, metadata = fixture()
        world, parcel, history, _, components = source_components(record, csv, metadata)
        rows, _, _ = match_history(data, world, parcel, history, 750, 850)
        self.assertEqual([x[0] for x in rows], [0, 50, 85])
        self.assertEqual(rows[-1], [85, 750, 850, 150, 1])
        points, mesh = triangles(components)
        self.assertEqual(len(points), 8)
        self.assertEqual(len(mesh), 12*21)
        self.assertEqual(set(mesh[6::7]), {2})

    def test_reject_tampering(self):
        data, record, csv, metadata = fixture()
        for bad in [csv.replace(b",1,2,", b",1,0,"), csv.replace(b",100,200,", b",101,200,")]:
            with self.assertRaises(ValueError):
                source_components(record, bad, metadata)
        with self.assertRaises(ValueError):
            source_components(record[:-1]+b"\xff", csv, metadata)
        world, parcel, history, _, _ = source_components(record, csv, metadata)
        with self.assertRaises(ValueError):
            match_history(data, "f"*64, parcel, history, 750, 850)
        data["events"][-1]["predecessors"] = []
        with self.assertRaises(ValueError):
            match_history(data, world, parcel, history, 750, 850)


if __name__ == "__main__":
    unittest.main()
