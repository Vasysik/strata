"""Run against the original populated #47 release inputs (not fabricated shells)."""
import argparse
import copy
import unittest
from pathlib import Path
from unittest.mock import patch

from export_dev_historic_houses import build, canonical, sha

EXPECTED="4e7ced8ea86b4adee658207819c8711cfcb6081602ab1eb224870ebf7bad2f79"

class HistoricHousing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)

    def test_exact_native_source(self):
        self.assertEqual(sha(canonical(self.out)),EXPECTED)
        self.assertEqual(canonical(self.out),canonical(build(*INPUTS)))
        for i in range(len(INPUTS)):
            modified=list(INPUTS)
            modified[i]+=b'\n'
            with self.assertRaises(ValueError):
                build(*modified)

    def test_differing_width_depth_and_wet_program(self):
        houses=self.out['houses']
        self.assertEqual([x['floors'] for x in houses],[3,5,5])
        self.assertEqual([x['mode'] for x in houses],[
            'compact-two-room','broad-separated-wet-two-room','deep-two-room-with-pantry'])
        self.assertEqual([x['source_epoch'] for x in houses],[1,2,2])
        for k,house in enumerate(houses):
            uses={r['use'] for r in house['room_program']}
            self.assertIn('separate-wc',uses) if k else self.assertNotIn('separate-wc',uses)
            self.assertIn('dry-service-storage',uses) if k==2 else self.assertNotIn('dry-service-storage',uses)
            for room in house['room_program']:
                if room['use'] in ('kitchen','living','bedroom'):
                    self.assertTrue(room['daylight'])
                if room['use']=='kitchen':
                    self.assertGreaterEqual(room['area_cm2'],70000)
            self.assertFalse(house['runtime_admitted'])
        self.assertIn('none',self.out['norms']['edition_assignment'])
        self.assertIn('no lift',self.out['norms']['height_note'])

    def test_every_ceiling_opening_approach_and_door(self):
        for h in self.out['houses']:
            self.assertEqual(len(h['removed_collider_record_sha256']),h['floors']-1)
            self.assertEqual(len(h['stair_paths']),h['floors']-1)
            self.assertEqual(len(h['apartment_routes']),h['floors'])
            self.assertEqual(h['street_route'][0][-1],'natural-street-approach')
            self.assertEqual(h['street_route'][-1][-1],'common-vestibule')
            self.assertEqual(h['street_route'][-1][:3],h['stair_paths'][0][0][:3])
            self.assertTrue(all(p[-1][2]-p[0][2]==280 and p[-1][3]=='common-vestibule' for p in h['stair_paths']))
            doors={d['name']:d for d in h['doors']}
            self.assertEqual(set(doors),set(h['closed_door_geometric_witnesses']))
            self.assertEqual(doors['entry-building']['material'],'weathered-entrance-timber')
            for d in doors.values():
                self.assertTrue(d['fixed_states_only'])
                self.assertNotEqual(d['state_payloads']['open'],d['state_payloads']['closed'])
                for variant in d['state_payloads'].values():
                    self.assertEqual(len(variant['positions_xzy_cm']),8)
                    self.assertEqual(len(variant['triangles_with_material']),12)
                    self.assertEqual(len(variant['raw_development_collision_solids']),1)

    def test_rejects_missing_stair_source(self):
        from export_dev_historic_houses import open_ensemble
        def stripped(*args):
            a,b,c,load=open_ensemble(*args)
            def altered(parcel):
                s,k=load(parcel)
                s=copy.deepcopy(s)
                for i,r in enumerate(s['raw_development_collision_solids']):
                    if r['role']=='interior-deck-no-stairs':
                        del s['raw_development_collision_solids'][i]
                        break
                return s,k
            return a,b,c,altered
        with patch('export_dev_historic_houses.open_ensemble',stripped):
            with self.assertRaisesRegex(ValueError,'unsupported inherited slabs'):
                build(*INPUTS)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','cohort_index'):
        parser.add_argument(name,type=Path)
    p=parser.parse_args()
    INPUTS=[getattr(p,k).read_bytes() for k in ('archive','assignments','cohort_index')]
    unittest.main(argv=[__file__],verbosity=2)
