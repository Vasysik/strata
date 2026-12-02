"""Exact native west extension tests."""
import argparse
import unittest
from pathlib import Path
from export_dev_new_west_houses import build, canonical, sha

class NewWest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)

    def test_native_houses_and_distinct_program(self):
        self.assertEqual(sha(canonical(self.out)),'a0cfbcc8b19a9982e9096292bc2cbb8f12402bbc6b0764f40041452b279ebdca')
        a,b=self.out['houses']
        self.assertEqual([a['parcel_id'][:4],b['parcel_id'][:4]],['43bd','69e4'])
        self.assertEqual([a['floors'],b['floors']],[3,5])
        self.assertEqual([a['room_count_per_unit'],b['room_count_per_unit']],[1,2])
        self.assertEqual(len([r for r in a['room_program'] if r['use']=='sleeping-alcove']),3)
        self.assertEqual(len([r for r in b['room_program'] if r['use']=='family-bath-with-laundry']),5)
        self.assertFalse(any(d['name'].endswith('-bedroom') for d in a['doors']))
        for x in (a,b):
            self.assertFalse(x['runtime_admitted'])
            self.assertEqual(len(x['removed_collider_record_sha256']),x['floors']-1)
        self.assertTrue(all(p['transverse_body_steering_margin_cm']==20
                            for p in a['source_program_revision']['change']))
        roles=[q['role'] for q in b['raw_development_collision_solids']]
        self.assertEqual(roles.count('deep-enamel-bath-lip'),20)
        self.assertEqual(roles.count('separate-laundry-basin-lip'),20)

    def test_both_source_stair_and_negative_controls(self):
        for h,rooms in zip(self.out['houses'],[['01-alcove','01-kitchen'],['01-wet-room','01-kitchen']]):
            r=h['source_program_revision']['qa_paths']
            self.assertEqual([p['target'] for p in r],rooms)
            self.assertEqual(h['stair_paths'][0][-1][2]-h['street_route'][-1][2],280)
            for p in r:
                self.assertEqual(p['path'][0],h['street_route'][0])
                self.assertEqual(p['path'][-1][2],h['stair_paths'][0][-1][2])
                self.assertTrue(p['front_closed_has_blocking_effect'])
                self.assertTrue(p['interior_closed_has_blocking_effect'])

    def test_unpinned_sources_fail_closed(self):
        for i in range(3):
            wrong=list(INPUTS);wrong[i]+=b'\n'
            with self.assertRaises(ValueError):
                build(*wrong)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','assignment','index'):p.add_argument(k,type=Path)
    a=p.parse_args()
    INPUTS=[getattr(a,k).read_bytes() for k in ('archive','assignment','index')]
    unittest.main(argv=[__file__],verbosity=2)
