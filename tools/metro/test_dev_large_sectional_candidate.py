"""Test the authentic stand-alone section and exact City reserve successor separately."""
import argparse
import unittest
from pathlib import Path
from export_dev_large_sectional_candidate import build, canonical, sha

ONE='f2b16e06dc40ff96e4c2788da779a9ac7f4cd08752d71ade1c03be3c381ea4a1'
TWO='5bf20b20727f7c1dbbd63120b43ce93633d886c5afdcd0a3d1a13d2510aff0b7'

class ActualSectional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.one=build(*INPUTS[:2])
        cls.two=build(*INPUTS)

    def test_pins_and_independent_native_demand(self):
        self.assertEqual(sha(canonical(self.one)),ONE)
        self.assertEqual(sha(canonical(self.two)),TWO)
        self.assertEqual(canonical(self.two),canonical(build(*INPUTS)))
        self.assertEqual(self.two['original_assignment_raw_capacity'],108)
        self.assertEqual(self.two['capacity_reallocated'],0)
        self.assertFalse(self.two['occupancy_asserted'])
        self.assertTrue(self.two['proposed_not_applied'])
        self.assertFalse(self.two['runtime_admitted'])
        self.assertEqual(self.one['second_section']['strip_gap_cm'],700)
        self.assertFalse(self.one['second_section']['selected_for_construction'])
        self.assertTrue(self.one['second_section']['status'].startswith('BLOCKED'))

    def test_actual_envelope_and_disjoint_bearing_sections(self):
        two=self.two
        self.assertEqual(two['nominal_massed_envelope_cm'],[3450,1300])
        self.assertEqual(two['roof_y_cm']-two['shared_sill_y_cm'],1350)
        self.assertFalse(two['inhabitable_join'])
        self.assertEqual(len(two['joint_geometry']['raw_development_collision_solids']),4)
        for i,s in enumerate(two['sections']):
            x0,x1=((56475,58175) if i==0 else (58225,59925))
            for q in s['raw_development_collision_solids']:
                self.assertTrue(all(x0<=p[0]<=x1 for p in q['corners_xz_numerator_cm']))
            self.assertEqual(len([s for s in s['raw_development_collision_solids'] if s['role']=='on-lot-ground-bearing-pier']),15)
            self.assertEqual(s['street_route'][0][0],57325+i*1750)
            self.assertEqual(s['street_route'][0][1],32905)
            self.assertEqual(s['street_route'][-1][2],two['shared_sill_y_cm'])
        self.assertNotEqual(two['sections'][0]['street_id'],two['sections'][1]['street_id'])

    def test_apartment_wet_daylight_stair_and_closed_states(self):
        two=self.two
        ids=set()
        self.assertEqual((two['section_count'],two['modeled_apartments']),(2,30))
        for s in two['sections']:
            self.assertEqual([s['floor_count'],s['vertical_pitch_cm'],s['clear_soffit_cm']],[5,270,250])
            self.assertEqual(len(s['units_per_floor']),3)
            self.assertEqual(len(s['vertical_routes']),4)
            self.assertEqual(len(s['apartment_routes']),5)
            self.assertEqual(len(s['doors']),71)
            self.assertEqual(len(s['room_records']),70)
            self.assertTrue(all(v[-1][2]-v[0][2]==270 for v in s['vertical_routes']))
            wet={}
            for r in s['room_records']:
                if r['use']=='combined-bath':
                    wet.setdefault(r['unit'],set()).add(tuple(r['clear_rect_uv_cm']))
                if r['use'] in ('kitchen','living','bedroom-a','bedroom-b'):
                    self.assertIsNotNone(r['daylight_opening_key'])
            self.assertEqual({k:len(v) for k,v in wet.items()},{'A':1,'B':1,'C':1})
            self.assertEqual({d['name'] for d in s['doors']},set(s['door_closed_witnesses']))
            for d in s['doors']:
                self.assertNotIn(d['door_id'],ids)
                ids.add(d['door_id'])
                self.assertTrue(d['fixed_only'])
            self.assertTrue(all(a[-1][:3]==b[0][:3] for a,b in zip(s['vertical_routes'],s['vertical_routes'][1:])))

    def test_tampered_native_archive_ledger_or_reserve(self):
        for i in range(len(INPUTS)):
            broken=list(INPUTS)
            broken[i]+=b'\n'
            with self.assertRaises(ValueError):
                build(*broken)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','east_assignments','parent_reserve'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    INPUTS=[getattr(a,k).read_bytes() for k in ('archive','east_assignments','parent_reserve')]
    unittest.main(argv=[__file__],verbosity=2)
