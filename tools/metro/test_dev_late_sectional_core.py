"""Source and historical-branch controls for the isolated late sectional core."""
import argparse
import unittest
from pathlib import Path
from unittest.mock import patch

from export_dev_late_sectional_core import BASE, HISTORICAL_PROFILE, assess_profile, build, canonical, sha

EXPECTED="9364fceb648346e1a19de587068b30ff2101a705cab680f4e1d87553d7a67cad"

class LateSectional(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)

    def test_exact_source_and_cut_free_stair_stack(self):
        obj=self.out
        self.assertEqual(sha(canonical(obj)),EXPECTED)
        self.assertEqual(canonical(obj),canonical(build(*INPUTS)))
        self.assertEqual(obj['source_raw_sha256'],BASE)
        self.assertEqual(obj['source_epoch'],3)
        self.assertTrue(obj['original_shell_retained'])
        routes=obj['stair_routes']
        self.assertEqual(len(routes),7)
        self.assertTrue(all(path[-1][2]-path[0][2]==285 for path in routes))
        self.assertTrue(all(a[-1][:3]==b[0][:3] for a,b in zip(routes,routes[1:])))
        self.assertEqual(obj['road_and_forecourt'][-1][:3],routes[0][0][:3])
        self.assertTrue(all(abs(p[2]-q[2])<=18 for path in routes for p,q in zip(path,path[1:])))
        self.assertFalse(obj['gameplay_admitted'])

    def test_available_doors_and_unavailable_lift(self):
        outer,inner,*shaft=self.out['doors']
        self.assertEqual((outer['name'],outer['open_towards_local_v_sign']),('outer-entry',-1))
        self.assertEqual(inner['name'],'interior-lobby-door')
        self.assertNotEqual(outer['door_id'],inner['door_id'])
        self.assertNotEqual(outer['fixed_states']['closed'],outer['fixed_states']['open'])
        self.assertTrue(self.out['climate_lobby']['not_climate_vestibule'])
        self.assertEqual(self.out['climate_lobby']['straight_head_depth_before_stairs_cm'],64)
        self.assertEqual(len(shaft),8)
        self.assertEqual(len(self.out['locked_lift_landing_routes']),8)
        self.assertTrue(all(d['closed_only'] and set(d['fixed_states'])=={'closed'} for d in shaft))
        self.assertNotIn('locked-lift-landing-panel',{
            s['role'] for s in self.out['geometry']['raw_development_collision_solids']})
        self.assertFalse(self.out['lift']['live'])
        self.assertTrue(self.out['lift']['pit']['status'].startswith('BLOCKED'))
        self.assertTrue(self.out['lift']['overhead']['status'].startswith('BLOCKED'))

    def test_reject_wrong_era_or_tower_without_lift(self):
        for date in ('1964-04-01','1978-12-31','1986-07-01'):
            with self.assertRaisesRegex(ValueError,'historical date outside'):
                assess_profile(HISTORICAL_PROFILE,date,8,2110,True)
        with self.assertRaisesRegex(ValueError,'incompatible rules'):
            assess_profile('II-L.1-62','1980-01-01',8,2000,True)
        with self.assertRaisesRegex(ValueError,'cannot pass without separate lift reserve'):
            assess_profile(HISTORICAL_PROFILE,None,8,2000,False)
        allowed=assess_profile(HISTORICAL_PROFILE,None,5,1200,False)
        self.assertFalse(allowed['general_lift_height_signal'])

    def test_conditional_climate_not_inferred(self):
        self.assertIsNone(self.out['historical_profile']['calendar_date'])
        def stamped(temp):
            return assess_profile(HISTORICAL_PROFILE,'1980-01-01',8,2110,True,'II',True,temp)
        self.assertEqual(stamped(-35)['vestibule_clause_5_25'],'single-120cm-required')
        self.assertEqual(stamped(-36)['vestibule_clause_5_25'],'double-required')
        self.assertTrue(self.out['historical_profile']['vestibule_clause_5_25'].startswith('unresolved'))

    def test_refuses_unrecognized_source(self):
        for a,b in ((INPUTS[0]+b'\n',INPUTS[1]),(INPUTS[0],INPUTS[1]+b'\n')):
            with self.assertRaises(ValueError):
                build(a,b)
        with patch('export_dev_late_sectional_core.SourceWorld.load',return_value={}):
            with self.assertRaisesRegex(ValueError,'unrecognized later sectional source geometry'):
                build(*INPUTS)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('assignments',type=Path)
    a=p.parse_args()
    INPUTS=(a.archive.read_bytes(),a.assignments.read_bytes())
    unittest.main(argv=[__file__],verbosity=2)
