"""Exact b481/736c visual-only regression with ambiguity controls."""
import argparse
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch
import export_dev_west_interior_contours as contours


class ExactContours(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=contours.build(*INPUTS)
        cls.old=contours.original(*INPUTS)
        cls.load=contours.open_ensemble(*INPUTS)[-1]

    def test_pinned_floor_soffit_and_original_status(self):
        self.assertEqual(contours.sha(contours.canonical(self.out)),
                         '5df0242699e57b83ddd48817719a1314945753c904ab226c756c7fae5dd0f8b9')
        self.assertTrue(self.out['unmodified_physics_and_paths'])
        self.assertTrue(self.out['retains_original_hen3_08da'])
        self.assertEqual([d['verified_ground_top_plane_cm'] for d in self.out['houses']],[76963,76746])
        self.assertEqual([d['roof_soffit_world_y_cm'] for d in self.out['houses']],[78363,78146])
        self.assertEqual([d['top_partition_visual_caps'] for d in self.out['houses']],[21,24])
        for d in self.out['houses']:
            self.assertEqual(d['raw_development_collision_solids'],[])
            self.assertFalse(d['raw_door_leaf_or_stair_mesh_replacement'])

    def test_different_service_and_material_appearance_with_an_actual_sightline(self):
        b,r=self.out['houses']
        self.assertNotEqual(b['material_family'],r['material_family'])
        for g,program,faces in ((b,{'kitchen','wc'},80),(r,{'kitchen','pantry'},60)):
            self.assertEqual(len(g['measured_window_spans']),49)
            self.assertEqual(len(g['measured_service_portals']),10)
            self.assertEqual(len(g['service_door_reveals']['triangles_with_material']),faces)
            self.assertEqual({d['door_name'].split('-',1)[1] for d in g['measured_service_portals']},program)
            self.assertEqual(g['standing_sightline_receipt']['opaque_blockers_on_center_pane'],0)
            self.assertEqual(g['standing_sightline_receipt']['glass_hit_count'],1)
            self.assertFalse(g['physically_admitted_glazing'])

    def test_ambiguous_service_lintel_fails_closed_after_source_pin(self):
        h=deepcopy(self.old['houses'][1])
        base,_=self.load.__func__(h['parcel_id']) if hasattr(self.load,'__func__') else self.load(h['parcel_id'])
        s=next(r for r in h['raw_development_collision_solids'] if r['role']=='demountable-partition' and
               r['y_range_cm']==[77455,77513] and any(p[0]==-104093680000 for p in r['corners_xz_numerator_cm']))
        h['raw_development_collision_solids'].append(s)
        B,_,F,D=contours.TARGET[h['parcel_id']]
        with patch.dict(contours.TARGET,{h['parcel_id']:(B,contours.sha(contours.canonical(h)),F,D)}):
            with self.assertRaises(contours.GeometryRejected) as caught:
                contours.pick(h,base)
        self.assertEqual(caught.exception.reason,'AMBIGUOUS_SERVICE_LINTEL')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','assignments','index'):
        p.add_argument(k,type=Path)
    a=p.parse_args()
    INPUTS=[getattr(a,k).read_bytes() for k in ('archive','assignments','index')]
    unittest.main(argv=[__file__],verbosity=2)
