"""Exact ELS successor fixture, independent preservation and steering witnesses."""
import argparse
import unittest
from pathlib import Path
from copy import deepcopy
from export_dev_els_clear_passage import (BODY,HALL_Z,adjust,original,sha,door_state,body_sweep,hit)

EXPECTED='2e0b36e3a85dabed89ccc2b87db5c4982112acbc9759e9b17c59238d227a029a'

class ActualWidePassage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prior=original(*INPUTS)
        cls.out=adjust(cls.prior)

    def test_exact_pins_and_total_successor_map(self):
        self.assertEqual(sha(self.out),EXPECTED)
        self.assertEqual(self.out,adjust(self.prior))
        self.assertEqual(self.prior['joint_geometry'],self.out['joint_geometry'])
        for before,after in zip(self.prior['sections'],self.out['sections']):
            for key in ('positions_xzy_cm','triangles_with_material','raw_development_collision_solids',
                    'street_route','vertical_routes','room_records','actual_facade_openings'):
                self.assertEqual(before[key],after[key])
            for a,b in zip(before['doors'],after['doors']):
                key=a['name']
                if not key.endswith('/C/unit-door'):
                    self.assertEqual(a,b)
                else:
                    self.assertEqual(a['door_id'],b['door_id'])
                    self.assertEqual(a['state_payloads']['closed'],b['state_payloads']['closed'])
                    self.assertNotEqual(a['state_payloads']['open'],b['state_payloads']['open'])
                    self.assertEqual(b['held_open_angle_deg'],180)
            for a,b in zip(before['apartment_routes'],after['apartment_routes']):
                for key in a:
                    if not key.startswith('C/'):
                        self.assertEqual(a[key],b[key])

    def test_old_trap_and_new_real_steering_tolerance(self):
        for prev,next in zip(self.prior['sections'],self.out['sections']):
            for i,(before,after) in enumerate(zip(prev['apartment_routes'],next['apartment_routes'])):
                d0=next_door(prev,i)
                d1=next_door(next,i)
                old=door_state(d0,'open')
                new=door_state(d1,'open')
                self.assertEqual((old[4],new[4],BODY),(34537,34455,30))
                self.assertEqual(34600-old[4]-BODY*2,3)
                self.assertEqual(34600-new[4]-BODY*2,85)
                a,b=find_wide_section(after['C/living'])
                for shift in (-25,0,25):
                    self.assertFalse(hit(body_sweep(a,b,offset_z=shift),new))
                self.assertTrue(hit(body_sweep(a,b),old))
                closed=door_state(d1,'closed')
                self.assertTrue(any(hit(body_sweep(a,b),closed) for a,b in zip(after['C/living'],after['C/living'][1:])))

    def test_rejects_mutated_source_and_never_admits_runtime(self):
        bad=deepcopy(self.prior)
        bad['sections'][0]['doors'][0]['name']='another doorway'
        with self.assertRaisesRegex(ValueError,'unrecognized original ELS source'):
            adjust(bad)
        self.assertFalse(self.out['runtime_admitted'])
        self.assertFalse(self.out['playability_revision']['runtime_admitted'])

def next_door(section,i):
    return next(d for d in section['doors'] if d['name']==f'{i:02d}/C/unit-door')

def find_wide_section(path):
    return next((a,b) for a,b in zip(path,path[1:]) if (a[1],b[1])==(HALL_Z,HALL_Z))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','east_assignments','parent_reserve'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    INPUTS=[getattr(a,k).read_bytes() for k in ('archive','east_assignments','parent_reserve')]
    unittest.main(argv=[__file__],verbosity=2)
