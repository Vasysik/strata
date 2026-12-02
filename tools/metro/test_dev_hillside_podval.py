"""Source and negative geometry tests for the isolated hillslope cut contract."""
import argparse
import unittest
from pathlib import Path
from unittest.mock import patch

from export_dev_hillside_podval import build, canonical, digest, sha, surface_clear, assert_swept_route

class ActualPodval(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)

    def test_exact_reproducibility_and_history(self):
        out=self.out
        self.assertEqual(canonical(out),canonical(build(*INPUTS)))
        self.assertEqual(sha(canonical(out)),"0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b")
        material=out.copy()
        embedded=material.pop('content_sha256')
        self.assertEqual(embedded,digest(b'STRATA/a05-hillside-podval/v1',material))
        self.assertEqual((out['source_epoch'],out['unmet_housing_before'],out['raw_housing_capacity_added']),(2,3228,40))
        self.assertFalse(out['placeholder_in_candidate_game'])

    def test_foundation_geometry_route(self):
        out=self.out
        self.assertEqual(out['clear_height_cm'],238)
        self.assertEqual(out['storage_portal_clear_cm'],[125,215])
        cut=out['terrain_cut_requirement']
        self.assertEqual(cut['chunk'],(-9,5))
        self.assertEqual(cut['cut_target_bottom_y_cm'],76510)
        self.assertTrue(cut['runtime_state'].startswith('not-admitted'))
        self.assertEqual(cut['cut_mask_xz_cm'],[(-88650,51950),(-88650,50550),(-89700,50550),(-89700,51950)])
        solids=out['raw_development_collision_solids']
        self.assertEqual(len(solids)*8,len(out['positions_xzy_cm']))
        self.assertEqual(len(solids)*12,len(out['triangles_with_material']))
        roles={s['role']:s for s in solids}
        self.assertEqual(len(roles),len(solids))
        self.assertEqual(roles['foundation-bearing-raft']['y_range_cm'],[76510,76540])
        self.assertEqual(roles['storage-door-lintel']['y_range_cm'],[76755,76778])
        self.assertTrue({'resident-cellar-shelving','repair-bench'}<=set(roles))
        route=out['route_xzy_cm']
        self.assertTrue(all(abs(p[2]-q[2])<=17 for p,q in zip(route,route[1:])))
        self.assertEqual(route[-1],[-89455,51250,76540])
        for _,_,_,m in out['triangles_with_material']:
            self.assertIn(m,('poured-concrete','aged-painted-timber'))
        with self.assertRaisesRegex(ValueError,'obstructed swept stair'):
            assert_swept_route([(750,840,850,870,76540,76700,'blocking-wall')],route,lambda _u,_v:(-88500,52050))

    def test_no_tampered_sources(self):
        for i in range(len(INPUTS)):
            vals=list(INPUTS)
            vals[i]+=b'\n'
            with self.assertRaisesRegex(ValueError,'unrecognized source'):
                build(*vals)

    def test_reject_groundwater_proxy_flag_and_surface_water(self):
        # A wet/flood-flagged source cannot be treated as excavatable merely
        # because the triangle geometry appears dry.
        from export_dev_hillside_podval import support
        def wet(*args):
            lo,hi,_,area=support(*args)
            return lo,hi,True,area
        with patch('export_dev_hillside_podval.support',wet):
            with self.assertRaisesRegex(ValueError,'wet/unsupported hillside'):
                build(*INPUTS)
        water=dict(vertices_rational_cm=[[-88700,51000,1,76999],[-88800,51000,1,76999],
             [-88700,51200,1,76999]],triangles=[[0,1,2,4]],channel_edges=[])
        bounds=(-89700,50550,-88650,51950)
        with self.assertRaisesRegex(ValueError,'standing-water'):
            surface_clear(water,bounds)
        water=dict(vertices_rational_cm=[],triangles=[],
                   channel_edges=[[-89800,76000,51500,-89000,76000,51500,232,605,3,0]])
        with self.assertRaisesRegex(ValueError,'modeled channel'):
            surface_clear(water,bounds)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','natural_carrier'):
        parser.add_argument(name,type=Path)
    p=parser.parse_args()
    INPUTS=[getattr(p,k).read_bytes() for k in ('archive','assignments','natural_carrier')]
    unittest.main(argv=[__file__],verbosity=2)
