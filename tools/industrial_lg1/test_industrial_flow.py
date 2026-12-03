import os
from pathlib import Path
import copy
import unittest
import zipfile
from dataclasses import replace
import plan_dev_industrial_flow as m


def sample():
    p=(0,0); r='r'; s='s'
    proc=m.Shop('one','event-one',r,2,0,32,(1250,0),(1250,1000))
    store=m.Shop('two','event-two',s,2,32,32,(3750,0),(3750,1000))
    d={'context':'fixture','roads':{r:(2,800,(p,(2500,0))),s:(2,800,((2500,0),(5000,0)))},
       'shops':{'one':proc,'two':store},'sources':{p:{'index':[0,0],'xz_cm':p}},'n':1,
       'rail_proposals':0,'F':{},'E':{}}
    reserve=240
    for ep,t in enumerate((0,0,20,45,65,90,90)):
        t=min(t,reserve); reserve-=t
        d['F'][ep]=(0,0,0,64 if ep>=2 else 0,0,0,0)
        d['E'][ep]=(0,0,2*t,0,t,reserve,0,0)
    return d


class Flow(unittest.TestCase):
    def setUp(self): self.d=sample()
    def test_escrow_exact_members_and_tamper(self):
        fixture=Path(__file__).with_name('west-lg1-members.zip')
        with zipfile.ZipFile(fixture) as z:
            members=[z.read(f) for f in ('metro.tsv','nature.bin','lot-assignments.tsv')]
        receipt=Path(__file__).with_name('west-lg1-receipt.json').read_bytes()
        self.assertEqual(m.wire(m.plan(m.read_members(*members)))+b'\n',receipt)
        for i in range(3):
            bad=list(members); bad[i]=bad[i][:-1]
            with self.assertRaisesRegex(ValueError,'MEMBER_DIGEST'): m.read_members(*bad)
    def test_supply_partition_and_lifetime(self):
        r=m.plan(self.d)
        self.assertIsNone(r['refusal'])
        self.assertEqual([e['received_and_sorted'] for e in r['eras']], [0,0,8,8,8,8,8])
        for e in r['eras']:
            self.assertEqual(e['district_extracted'],e['received_and_sorted']+e['district_output_not_assigned_here'])
            self.assertEqual(e['received_and_sorted'],e['bulk_end']-e['bulk_open']+e['store_end']-e['store_open'])
            self.assertEqual(e['one_cell_open'],e['one_cell_reserve_end']+e['one_cell_extracted'])
        self.assertEqual((r['eras'][-1]['store_end'],r['eras'][-1]['bulk_end'],r['eras'][-1]['one_cell_reserve_end']), (10,30,0))
        self.assertEqual(r['present_abandoned_world']['active_shipments'],0)
        self.assertFalse(r['physical_admission'] or r['public_network'] or r['world_mutated'])
    def test_path_endpoints(self):
        r=m.plan(self.d); p=self.d['shops']['one']; s=self.d['shops']['two']
        for k,src,dst,n in [('source_to_sort',(0,0),p.mouth,2250),('sort_to_store',p.mouth,s.mouth,4500)]:
            l=r['legs'][k]; ss=l['segments']; self.assertEqual(l['distance_cm'],n)
            self.assertEqual((ss[0]['from_xz_cm'],ss[-1]['to_xz_cm']),(src,dst))
            self.assertEqual(sum(m.cm(e['from_xz_cm'],e['to_xz_cm']) for e in ss),n)
            for x,y in zip(ss,ss[1:]):self.assertEqual(x['to_xz_cm'],y['from_xz_cm'])
    def test_unreachable_and_early_street(self):
        self.d['roads']['s']=(3,800,((2500,0),(5000,0)))
        self.assertEqual(m.plan(self.d)['refusal'],'NO_TWO_CONNECTED_LEGS_WITHIN_CARRY_BUDGET')
    def test_budget_and_no_cell(self):
        self.assertEqual(m.plan(self.d,4499)['refusal'],'NO_TWO_CONNECTED_LEGS_WITHIN_CARRY_BUDGET')
        self.assertIsNone(m.plan(self.d,4500)['refusal'])
        self.d['sources']={(170,40):{}}
        r=m.plan(self.d);self.assertEqual((r['refusal'],r['fixtures']),('NO_DRY_ORE_SAMPLE_AT_STREET_NODE',[]))
    def test_no_workshop_reassignment(self):
        d=self.d; d['shops']['two']=replace(d['shops']['two'],lot=m.REPAIR)
        self.assertEqual(m.plan(d)['refusal'],'NO_TWO_DISTINCT_WORKSHOP_ALLOCATIONS')
    def test_stock_and_caps(self):
        d=self.d; a,b=d['shops'].values()
        for op,bulk,expect in [(16,0,'REFERENCE_STORE_FULL'),(0,30,'BULK_BIN_FULL')]:
            e=m.allocate(2,d,a,b,op,bulk,240)
            self.assertEqual((e['refusal'],e['received_and_sorted'],e['store_end'],e['bulk_end']), (expect,0,op,bulk))
        with self.assertRaisesRegex(ValueError,'CELL_ACCOUNTING'): m.allocate(2,d,a,b,0,0,241)
        with self.assertRaisesRegex(ValueError,'STORE_OPENING'): m.allocate(2,d,a,b,0,-1,240)
    def test_no_or_late_jobs(self):
        d=self.d; a,b=d['shops'].values()
        e=m.allocate(2,d,replace(a,epoch=3),b,0,0,240)
        self.assertEqual(e['refusal'],'FACILITIES_NOT_YET_ALLOCATED')
        d['F'][2]=(0,0,0,0,0,0,0)
        self.assertEqual(m.allocate(2,d,a,b,0,0,240)['refusal'],'NO_INDUSTRIAL_LABOUR_CONTEXT')
    def test_order_and_bad_bytes(self):
        d=copy.deepcopy(self.d)
        d['roads']=dict(reversed(d['roads'].items()));d['shops']=dict(reversed(d['shops'].items()))
        self.assertEqual(m.wire(m.plan(d)),m.wire(m.plan(self.d)))
        with self.assertRaisesRegex(ValueError,'SOURCE_DIGEST'): m.read(b'fake',b'fake')
    def test_unreachable_no_geometric_teleport(self):
        self.d['roads']['s']=(2,800,((3750,-1250),(3750,1250)))
        self.assertEqual(m.plan(self.d)['refusal'],'NO_TWO_CONNECTED_LEGS_WITHIN_CARRY_BUDGET')


@unittest.skipUnless(os.getenv('LG1_SOURCE47') and os.getenv('LG1_ASSIGNMENTS'),'supply frozen inputs for full replay')
class Exact(unittest.TestCase):
    def test_actual_producer_and_frozen_receipt(self):
        arc=Path(os.environ['LG1_SOURCE47']).read_bytes(); a=Path(os.environ['LG1_ASSIGNMENTS']).read_bytes()
        for p,q in [(arc[:-1],a),(arc,a[:-1])]:
            with self.assertRaisesRegex(ValueError,'SOURCE_DIGEST'):m.read(p,q)
        d=m.read(arc,a);r=m.plan(d); self.assertIsNone(r['refusal'])
        self.assertEqual(m.wire(r)+b'\n',Path(__file__).with_name('west-lg1-receipt.json').read_bytes())
        self.assertEqual((d['n'],r['source_handoff']['index'],d['rail_proposals']),(94,[33,5],0))
        self.assertEqual([x['lot'][:8] for x in r['facilities']],['3eb0deea','7ff5168a'])
        self.assertEqual([r['legs'][k]['distance_cm'] for k in ('source_to_sort','sort_to_store')],[2250,4500])
        self.assertEqual([e['district_reserve_end'] for e in r['eras']],[22560,22560,20680,16450,10340,1880,0])
        for ep in range(7):
            e=r['eras'][ep]; self.assertLessEqual(e['received_and_sorted'],e['one_cell_extracted'])
            self.assertEqual(e['bulk_added']+e['reference_to_store'],e['received_and_sorted'])
        for key in ('roads','shops','sources'): d[key]=dict(reversed(d[key].items()))
        self.assertEqual(m.wire(r),m.wire(m.plan(d)))


if __name__=='__main__': unittest.main()
