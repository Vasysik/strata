"""Independently verify the exact terrain-only DEV excavation receipt."""
import argparse
import collections
import json
import unittest
from fractions import Fraction
from pathlib import Path
from unittest.mock import patch

from export_dev_hillside_excavation import build, cut_record, natural_triangles, sha
from export_dev_exteriors import canonical
from export_natural_support import area2, clip

def segments(vertices,triangle):
    return [(vertices[a],vertices[b]) for a,b in
            ((triangle[0],triangle[1]),(triangle[1],triangle[2]),(triangle[2],triangle[0]))]

class ActualExcavation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.out=build(*INPUTS)
        cls.carrier=json.loads(INPUTS[-1])
        cls.mesh=cls.out['geometry']
        cls.points=[tuple(Fraction(*v) for v in p) for p in cls.mesh['positions_xzy_rational_cm']]

    def test_exact_published_packet_and_adjacent_records(self):
        out=self.out
        actual='c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9'
        self.assertEqual(sha(canonical(out)),actual)
        self.assertEqual(canonical(out),canonical(build(*INPUTS)))
        self.assertFalse(out['runtime_admitted'])
        self.assertFalse(out['water_evidence']['modeled_groundwater'])
        self.assertEqual(out['natural_carrier_sha256'],sha(INPUTS[-1]))
        left={tuple(r['chunk']):r for r in self.carrier['chunks']}
        for r in out['immutable_adjacent_record_refs']:
            ref=left.pop(tuple(r['chunk']))
            self.assertEqual((r['raw_sha256'],r['c1_record_hash']),
                             (ref['raw_sha256'],ref['c1_record_hash']))
        self.assertEqual(list(left),[(-9,5)])

    def test_manifold_signed_edges_meet_native_neighbors(self):
        counts=collections.Counter()
        for f in self.mesh['triangles_with_surface']:
            counts.update(segments(self.points,f))
        self.assertTrue(all(k==1 for k in counts.values()))
        reverse=collections.Counter({(b,a):cnt for (a,b),cnt in counts.items()})
        unpaired=counts-reverse
        self.assertEqual(len(unpaired),40)
        neighbors=((-10,5,0,-90000),(-8,5,0,-80000),(-9,4,1,50000))
        for cx,cz,axis,coord in neighbors:
            rec=next(r for r in self.carrier['chunks'] if r['chunk']==[cx,cz])
            other=set()
            for tri in natural_triangles(rec):
                for a,b in zip(tri,tri[1:]+tri[:1]):
                    if a[axis]==b[axis]==coord:other.add((b,a))
            this={e for e in unpaired if e[0][axis]==e[1][axis]==coord}
            self.assertEqual(this,other)
            self.assertEqual(len(this),10)

    def test_no_natural_surface_seals_stairs(self):
        x,z,X,Z=self.out['cut_bounds_xz_cm']
        mask=((x,z),(X,z),(X,Z),(x,Z))
        # Entire mask, not just three path samples, is unobstructed by retained ground.
        totals=collections.Counter()
        for a,b,c,role in self.mesh['triangles_with_surface']:
            coords=[self.points[i] for i in (a,b,c)]
            proj=[p[:2] for p in coords]
            totals[role]+=area2(proj)
            if role=='engineered-bed':
                self.assertEqual({p[2] for p in coords},{76510})
                self.assertTrue(all(x<=p[0]<=X and z<=p[1]<=Z for p in coords))
            elif role=='engineered-cut-wall':
                self.assertTrue(any(all(p[axis]==coord for p in coords)
                                     for axis,coord in ((0,x),(0,X),(1,z),(1,Z))))
            else:
                self.assertEqual(role,'natural-retained')
                for i in range(4):
                    if proj:proj=clip(proj,mask[i],mask[(i+1)%4])
                self.assertFalse(area2(proj))
        self.assertEqual(totals['engineered-bed'],2940000)
        self.assertEqual(totals['natural-retained'],197060000)

    def test_reject_unsupported_shape_depth_binding_and_wet(self):
        rec=next(r for r in self.carrier['chunks'] if r['chunk']==[-9,5])
        x,z,X,Z=self.out['cut_bounds_xz_cm']
        mask=[(x,z),(X,z),(X,Z),(x,Z)]
        with self.assertRaisesRegex(ValueError,'unsupported or open excavation mask'):
            cut_record(rec,mask[:3],76510)
        with self.assertRaisesRegex(ValueError,'native cut bottom outside bearing envelope'):
            cut_record(rec,mask,76000)
        with patch('export_dev_hillside_excavation.basement',lambda *_: {'not_the_source':True}):
            with self.assertRaisesRegex(ValueError,'unsupported basement variant'):
                build(*INPUTS)
        with patch('export_dev_hillside_podval.surface_clear',side_effect=ValueError('standing-water clearance failed')):
            with self.assertRaisesRegex(ValueError,'standing-water'):
                build(*INPUTS)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','natural_carrier'):
        parser.add_argument(name,type=Path)
    p=parser.parse_args()
    INPUTS=[getattr(p,k).read_bytes() for k in ('archive','assignments','natural_carrier')]
    unittest.main(argv=[__file__],verbosity=2)
