#!/usr/bin/env python3
"""Actual-source contract and negative tests; pass frozen zip and west native assignment TSV."""
import io
import sys
import unittest
import zipfile
from dataclasses import replace
from pathlib import Path
import plan_dev_service_mobility as m

EXPECTED='ef6a8680bd3cbefa97f2bc94150ecf255de3c06b1e095e6e14f874d571af0251'

class ProgramTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.aa=Path(ZIP).read_bytes(); cls.bb=Path(TSV).read_bytes()
        cls.data=m.read(cls.aa,cls.bb)
        cls.out=m.plan(cls.data)
        cls.public,cls.base=m.prepare(cls.data)

    def test_pins_tamper(self):
        for a,b,reason in [(self.aa+b' ',self.bb,'ARCHIVE'),(self.aa,self.bb+b' ','ASSIGNMENT')]:
            with self.assertRaisesRegex(ValueError,reason+'_HASH_MISMATCH'):m.read(a,b)

    def test_pinned_output_and_original_pair(self):
        self.assertEqual(m.sha(m.canonical(self.out)+b'\n'), EXPECTED)
        self.assertEqual(self.out['choice_limits']['crossing_decision'],'BLOCKED_NO_ATTESTED_CROSSING_NEED')
        self.assertFalse(self.out['choice_limits']['engineering_admission'])
        self.assertIsNone(self.out['choice_limits']['observed_trips'])
        ids=[p['destination_lot'][:8] for p in self.out['proposals']]
        self.assertEqual(ids,['dabbbdc7','4222fff6'])
        self.assertTrue({'68cd6c29','f9b33a65'}.isdisjoint(ids))

    def test_invariant_after_record_reordering(self):
        with zipfile.ZipFile(io.BytesIO(self.aa)) as z:
            rr=z.read('-1_0/metro.tsv').decode().splitlines()
        aa=self.bb.decode().splitlines()
        self.assertEqual(m.plan(m.decode([r.split('\t') for r in reversed(rr)],
                                         [r.split('\t') for r in reversed(aa)])),self.out)

    def test_sensitivity_and_actual_frontage(self):
        self.assertEqual([self.out['sensitivity'][str(b)][1]['scenario_totals']
                          for b in (20000,30000,40000)],[[1,2,4],[5,10,20],[6,12,24]])
        matches=[r for p in self.out['proposals'] for r in p['od'] if r['opposite_sides_same_frontage']]
        self.assertEqual(len(matches),1)
        r,=matches
        self.assertEqual((r['origin_lot'][:8],r['walking_alignment_cm'],r['scenario_bookings'],
                          r['conditional_arrivals_range'],len(r['street_ids'])),
                         ('2fdde0a8',2000,[1,2,4],[0,4],1))

    def test_routes_and_appointments_conserved(self):
        h,f,e,roads,lots=self.data
        for p in self.out['proposals']:
            self.assertIsNone(p['active_portal'])
            s=[0,0,0]; seen=set()
            for r in p['od']:
                src,dst=lots[r['origin_lot']],lots[r['destination_lot']]
                self.assertNotIn(src.id,seen);seen.add(src.id)
                self.assertEqual(dst.id,p['destination_lot'])
                rr=r['street_ids']
                self.assertEqual((rr[0],rr[-1]),(src.road,dst.road))
                for u,v in zip(rr,rr[1:]):
                    self.assertTrue(set(roads[u][0]) & set(roads[v][0]))
                self.assertTrue(all(roads[i][1]<=3 for i in rr))
                vals=r['scenario_bookings']
                self.assertEqual(sorted(vals),vals)
                group=m.POLICY['profiles'][p['proposal']]['slot_group']
                for j,k in enumerate([1,2,4]):
                    self.assertLessEqual(vals[j],k*src.units//group);s[j]+=vals[j]
                self.assertLessEqual(r['walking_alignment_cm'],30000)
            self.assertEqual(s,p['scenario_totals']);self.assertTrue(all(a<=b for a,b in zip(s,[6,12,24])))

    def test_absence_partial_fill_and_missing_resource_refuse(self):
        h,f,e,roads,lots=self.data; f=f.copy(); e=e.copy()
        f[1]-=1;e[4]=0
        out=m.proposal_set((h,f,e,roads,lots),(self.public,self.base),30000)
        self.assertEqual([p['refusal'] for p in out],
                         ['UNKNOWN_RESIDENTIAL_COHORT_DISTRIBUTION','NO_ACTIVE_EXTRACTION_AND_WORKSHOP_CONTEXT'])
        f[4]=f[0]//4
        self.assertTrue(all(p['refusal']=='NO_MODELED_PUBLIC_SHORTFALL_OR_SERVICE_ECONOMY'
                            for p in m.proposal_set((h,f,e,roads,lots),(self.public,self.base),30000)))

    def test_no_reachable_and_indistinguishable_refusals(self):
        self.assertTrue(all(p['refusal']=='NO_REACHABLE_ELIGIBLE_DISTINCT_FRONTAGE'
                          for p in m.proposal_set(self.data,(self.public,self.base),1)))
        a=self.public[0];b=replace(a,id='only_for_equal_site_unit_test')
        equal=( [a,b],{a.id:self.base[a.id],b.id:self.base[a.id]})
        self.assertTrue(all(p['refusal']=='INDISTINGUISHABLE_PROGRAM_SITES'
                          for p in m.proposal_set(self.data,equal,30000)))

if __name__=='__main__':
    if len(sys.argv)!=3:raise SystemExit('usage: test_dev_service_mobility.py SOURCE47.zip WEST_ASSIGNMENTS.tsv')
    ZIP,TSV=sys.argv[1:];unittest.main(argv=[sys.argv[0]],verbosity=2)
