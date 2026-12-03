import copy
from fractions import Fraction as Q
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from survey import HERE, DIGEST, brief, components, decode, distance2, read, wire

class Survey(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.escrow=Path(os.environ.get('WW1_ESCROW', HERE.parent/'industrial_lg1/west-lg1-members.zip'))
        cls.blobs=read(cls.escrow,None,HERE/'west-water.json')
        cls.d=decode(cls.blobs)
    def test_exact_record_replay(self):
        r=brief(self.d)
        self.assertEqual(wire(r)+b'\n',(HERE/'receipt.json').read_bytes())
        self.assertEqual(r['status'],'SURVEY_BRIEF_ONLY')
        self.assertEqual(r['study']['epoch'],3)
        self.assertEqual(r['study']['district_frame_housed'],6516)
        self.assertEqual(r['study']['housing_capacity_not_metered_demand'],216)
        self.assertEqual(sorted(l['capacity'] for l in r['study']['lots']),[108,108])
        self.assertEqual(r['study']['site_minus_water_extremes_cm'],[1308,1432])
        self.assertEqual(r['natural_channel_edges_not_supply'],460)
        self.assertEqual(r['original_west_lot_assignments_by_purpose'],dict(housing=377,workshop=49,public=32))
        self.assertIsNone(r['waterworks_relation']);self.assertIsNone(r['credited_service'])
        self.assertFalse(r['commissioned'] or r['admitted_to_game'])
    def test_source_geometry_not_a_basin(self):
        s=brief(self.d)['study']['natural_wet_surface']
        self.assertEqual((s['kind'],len(s['original_face_ids']),s['surface_y_cm']),(4,21,75598))
        self.assertEqual(s['coarse_wet_witnesses'][-1],dict(grid=[31,3],ground_y_cm=75580,water_y_cm=75598))
        self.assertEqual(s['touches_window_edges'],['region-south'])
        self.assertEqual(s['nearest_face_id'],44)
        self.assertEqual(s['horizontal_frontage_distance_squared_cm'],'42075251562500/34969')
    def test_requires_housing_and_municipal_context(self):
        for slot in (1,3,4):
            d=copy.deepcopy(self.d)
            for f in d['frames'].values():f[slot]=0
            self.assertEqual(brief(d)['status'],'NO_MUNICIPAL_SURVEY_TRIGGER')
    def test_natural_channels_do_not_stand_in_for_intake(self):
        w=json.loads(self.blobs['water.json']);w['triangles']=[]
        self.assertGreater(len(w['channel_edges']),0)
        ponds=components(w,self.blobs['nature.bin'])
        r=brief(dict(self.d,ponds=ponds));self.assertEqual(r['status'],'NO_HOUSING_OR_WITNESSED_STANDING_WATER')
        self.assertIsNone(r['waterworks_relation'])
    def test_height_witness_and_edge_connectivity(self):
        # Same water level and a shared vertex are not enough to merge patches. Positive submerged corners required.
        raw=bytearray(self.blobs['nature.bin'])
        for idx in range(1681):raw[68+32*idx+30]=0
        self.assertFalse(components(json.loads(self.blobs['water.json']),raw))
        def v(i,j):return [str(-400000+i*10000),str(j*10000),1,100]
        w={'vertices_rational_cm':[v(30,3),v(31,3),v(30,4),v(32,3),v(31,2)],
           'triangles':[[0,1,2,4],[1,3,4,4]],'channel_edges':[]}
        import struct
        for i,j in [(30,3),(31,3),(30,4),(32,3),(31,2)]:
            k=68+32*(41*j+i);struct.pack_into('<ii',raw,k,90,100);raw[k+30]=4
        self.assertEqual([x['ids'] for x in components(w,raw)],[[0],[1]])
    def test_segment_projection_and_containment(self):
        t=((0,0),(10,0),(0,10))
        self.assertEqual(distance2((4,2),t),0);self.assertEqual(distance2((3,0),t),0)
        self.assertEqual(distance2((7,6),t),Q(9,2));self.assertEqual(distance2((3,-2),t),4)
        self.assertEqual(distance2((12,-2),t),8)
    def test_reorder_lots_ponds_or_point_ids_does_not_change_selection(self):
        d=copy.deepcopy(self.d); d['lots'].reverse();d['ponds'].reverse()
        self.assertEqual(brief(self.d),brief(d))
    def test_tamper_and_crossjoin(self):
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)/'wrong';p.write_bytes((HERE/'west-water.json').read_bytes()+b'\n')
            with self.assertRaisesRegex(ValueError,'MEMBER_DIGEST'):read(self.escrow,None,p)
        bad=dict(self.blobs);lines=bad['lot-assignments.tsv'].decode().splitlines();a=lines[1].split('\t')
        a[5]='3';lines[1]='\t'.join(a);bad['lot-assignments.tsv']='\n'.join(lines).encode()
        with self.assertRaisesRegex(ValueError,'LOT_BINDING'):decode(bad)
    def test_grade_is_not_hydraulic_network(self):
        s=brief(self.d);self.assertGreater(s['study']['site_minus_water_extremes_cm'][0],0)
        self.assertIn('NO_MATCHED_ABSTRACT_SERVICE_ZONE_OR_PROJECT_GRADE',s['missing_before_planned_relation'])
        self.assertIsNone(s['credited_service'])

if __name__=='__main__':unittest.main()
