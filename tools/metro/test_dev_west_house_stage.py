"""Check exact source staging, portal negatives, no accidental 08da intake."""
import argparse
import unittest
from pathlib import Path
from export_dev_west_house_stage import build, canonical, sha

class WestScope(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.o=build(*INPUTS)

    def test_verified_source_manifest_and_two_distinct_shells(self):
        self.assertEqual(sha(canonical(self.o)),'8ccb891ef3475d379727f7e53ba2c694fd06a7d31a5b605320df5ecc75a35466')
        self.assertEqual([x['parcel_id'][:4] for x in self.o['targets']],['b481','736c'])
        self.assertTrue(self.o['supported_no_geometry_mutation'])
        self.assertEqual([[r['chunk'] for r in h['natural_records']] for h in self.o['targets']],
                         [[[-11,5]],[[-10,5]]])

    def test_street_room_and_closed_leaf_controls(self):
        for h,rooms,nn in zip(self.o['targets'],
                [('01-kitchen','01-wc'),('01-pantry','01-kitchen')],[54,52]):
            self.assertEqual([x['room'] for x in h['positive_routes']],list(rooms))
            self.assertEqual(len(h['remove_exact_legacy_decks']),4)
            self.assertNotEqual(h['exact_front_mesh_solids_sha256']['open'],
                                h['exact_front_mesh_solids_sha256']['closed'])
            self.assertFalse(h['physics_admitted'])
            self.assertFalse(h['browser_admitted'])
            self.assertEqual(h['upper_common_pose'][2]-h['vestibule_pose'][2],280)
            for r in h['positive_routes']:
                self.assertEqual(len(r['waypoints']),nn)
                self.assertEqual(r['waypoints'][0],h['street_verge_spawn'])
                self.assertTrue(r['matching_closed_front_crossings'])

    def test_mutation_rejected(self):
        for i in range(len(INPUTS)):
            wrong=list(INPUTS)
            wrong[i]+=b'\n'
            with self.assertRaises(ValueError):
                build(*wrong)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('archive','assignments','index','terrain'):
        p.add_argument(n,type=Path)
    args=p.parse_args()
    INPUTS=[getattr(args,n).read_bytes() for n in ('archive','assignments','index','terrain')]
    unittest.main(argv=[__file__],verbosity=2)
