"""Independent exact 08da contour and material batch tests."""
import argparse
import unittest
from pathlib import Path
from export_dev_08da_interior_contours import build, canonical, sha, HOUSE, BASE

class HouseContours(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)

    def test_exact_source_no_physics_or_runtime_replacement(self):
        q=self.out
        self.assertEqual(sha(canonical(q)),'48c3df1672971ab26e6b450452985ed78a689c4782f3a793e38f5af3b2fdd906')
        self.assertEqual((q['base_raw_sha256'],q['house_raw_sha256']),(BASE,HOUSE))
        self.assertEqual(q['raw_development_collision_solids'],[])
        self.assertTrue(q['route_collision_unchanged'])
        self.assertFalse(q['physically_admitted_glazing'])
        self.assertFalse(q['raw_door_leaf_or_stair_mesh_replacement'])

    def test_old_slab_registration_and_face_normal(self):
        q=self.out
        mesh=q['opaque']
        verts=mesh['vertices_xzy_mixed_cm']
        planes={t[3] for t in mesh['triangles_with_material'][:4]}
        self.assertEqual(planes,{'08da-worn-terrazzo-ground-surface','08da-plaster-ceiling-soffit'})
        self.assertEqual(set(verts[:4]),set(q['source_ground_floor_exact_support_world_xzy_mixed_cm']))
        self.assertEqual({p[2] for p in verts[:4]},{76785})
        self.assertEqual({p[2] for p in verts[4:8]},{77625})
        for a,b,c,t in mesh['triangles_with_material'][:4]:
            x,z,_=verts[a]
            U,V=(verts[b][0]-x,verts[b][1]-z)
            X,Z=(verts[c][0]-x,verts[c][1]-z)
            nz=V*X-U*Z
            self.assertEqual(nz>0,t=='08da-worn-terrazzo-ground-surface')

    def test_window_count_and_standing_sightlines(self):
        q=self.out
        self.assertEqual(len(q['measured_window_spans']),29)
        chosen=[r for r in q['measured_window_spans'] if r['glass_candidate_room']]
        self.assertEqual(len(chosen),1)
        self.assertEqual(chosen[0]['aperture_cm'],[240,133])
        self.assertEqual(chosen[0]['wall_depth_numerator_cm'],18540000)
        self.assertEqual(len(q['translucent']['triangles_with_material']),8)
        self.assertEqual(q['top_partition_visual_caps'],18)
        V=q['standing_sightline_receipt']
        self.assertEqual((V['opaque_blockers_on_center_pane'],V['glass_hit_count']),(0,1))
        self.assertEqual(V['vestibule_floor_contact_cm'],76785)

    def test_mismatched_sources_fail_closed(self):
        for i in range(3):
            args=list(INPUTS);args[i]+=b'\n'
            with self.assertRaises(ValueError):
                build(*args)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','index'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    INPUTS=[getattr(a,k).read_bytes() for k in ('archive','assignments','index')]
    unittest.main(argv=[__file__],verbosity=2)
