import gzip, json, unittest
from fractions import Fraction as F
from wire_graph import HERE, WEST, digest, model, run_west, segment_hits, west

class WireStudy(unittest.TestCase):
    def setUp(self): self.d=json.loads((HERE/"test-courtyard.json").read_bytes())
    def state(self,t=4): return model(self.d,t)
    def test_exact_west_refusal(self):
        r=run_west()
        self.assertEqual(r,json.loads((HERE/"west-ewg1-receipt.json").read_bytes()))
        self.assertEqual([(h['parcel'][:4],h['birth_epoch'],h['historic_demand_slots'],h['fixed_entry_reveals'],h['overhead_support_records']) for h in r['houses']],
                         [('b481',2,40,2,0),('736c',2,40,2,0)])
        self.assertEqual(len(r['straight_mouth_to_mouth_crossed_street_centrelines']),4)
        self.assertEqual(r['straight_mouth_to_mouth_lot_envelope_screen'],[])
        self.assertEqual(r['west_spans'],[]); self.assertEqual(r['verified_energized_sites'],[])
        self.assertEqual(r['modelled_fixture']['operation'],'off')
    def test_exact_inputs(self):
        inputs=[(HERE.parent/"cyl1/west-frontage-receipt.json").read_bytes(),(HERE/"west-lg1-receipt.json").read_bytes(),
                (HERE.parent/"cyl1/fixture-cyl1.zip").read_bytes(),gzip.decompress((HERE/"house-736c.json.gz").read_bytes())]
        for j,k in enumerate(['cyl','lg','pack','house2']):
            self.assertEqual(digest(inputs[j]), WEST[k])
            a=inputs.copy();a[j]=a[j]+b' '
            with self.subTest(k=k), self.assertRaisesRegex(ValueError,'wrong source'):west(*a)
    def test_life_cycle(self):
        timeline=[(0,[],[]),(1,[],[]),(2,['feed'],[]),(3,['extension','feed'],['annex','court']),
                  (4,['extension','feed'],['annex','court']),(5,['extension','feed'],['court']),
                  (6,['extension','feed'],[]),(7,['feed'],[])]
        for t,spans,lit in timeline:
            with self.subTest(epoch=t):
                r=self.state(t)
                self.assertEqual([x['id'] for x in r['model_spans']],spans); self.assertEqual(r['scenario_supplied_dwellings'],lit)
                self.assertEqual(r['runtime_light_emission'],0);self.assertEqual(r['runtime_meshes'],0);self.assertFalse(r['world_mutated'])
        self.assertEqual(self.state(5)['model_spans'][0]['phase'],'retired-attached')
        self.assertEqual(self.state(7)['refused']['extension'],'not-built-or-removed')
    def test_three_distinct_end_states(self):
        self.d['sources']=[];r=self.state()
        self.assertEqual(len(r['model_spans']),2);self.assertEqual(r['scenario_supplied_dwellings'],[])
    def test_no_implicit_bus(self):
        self.d['services']=[q for q in self.d['services'] if q['role']!='through']
        self.assertEqual(self.state()['scenario_supplied_dwellings'],['court'])
    def test_lamp_binding_and_epoch(self):
        self.d['services'][0]['event']=self.d['services'][2]['event']
        self.assertEqual(self.state()['scenario_supplied_dwellings'],['annex'])
        self.d['sources'][0]['on']=1
        self.assertEqual(self.state()['scenario_supplied_dwellings'],[])
    def test_source_on_different_host(self):
        self.d['sources'][0]['port']='court-in'
        self.assertEqual(self.state()['scenario_supplied_dwellings'],[])
    def test_crossed_actor_or_project(self):
        self.d['edges'][0]['construction']=self.d['edges'][1]['construction']
        r=self.state();self.assertIn('feed',r['refused']);self.assertEqual(r['scenario_supplied_dwellings'],[])
    def test_missing_port_role(self):
        self.d['ports'][0]['role']='door-luminaire'
        self.assertEqual(self.state()['refused']['feed'],'incompatible-demand-or-anchor-role')
    def test_wrong_support_event(self):
        self.d['ports'][1]['install_event']=self.d['ports'][0]['install_event']
        with self.assertRaisesRegex(ValueError,'support identity'):self.state()
    def test_positive_demand(self):
        self.d['hosts'][2]['demand']=0
        self.assertEqual(self.state()['refused']['extension'],'incompatible-demand-or-anchor-role')
    def test_future_port_removal_leaves_dangling_span_out(self):
        p=self.d['ports'][1];p.update(removed=4,removal_event='c-in-gone')
        self.d['events'].append(dict(id='c-in-gone',type='support-removed',epoch=4,subjects=[p['id']]))
        r=self.state();self.assertEqual(r['refused']['feed'],'host-or-anchor-unavailable');self.assertEqual(r['scenario_supplied_dwellings'],[])
    def test_unwritten_retirement(self):
        self.d['edges'][1]['retirement']='missing'
        self.assertEqual(self.state(5)['refused']['extension'],'missing-dated-purpose-or-construction')
    def test_real_path_not_chord(self):
        # Art endpoints are both y=10; sag touches the protected envelope y=8.
        self.d['survey']['avoid'][0]['box']=[[4,0,3],[6,8,7]]
        self.assertEqual(self.state()['refused']['feed'],'blocked:walk-envelope')
    def test_no_vertex_sampling(self):
        # x=2 occurs strictly between rational mesh vertices 5/4 and 5/2.
        self.d['survey']['avoid'].append(dict(id='narrow-protected-volume',box=[[2,0,5],[2,11,5]]))
        self.assertEqual(self.state()['refused']['feed'],'blocked:narrow-protected-volume')
    def test_parallel_near_miss(self):
        self.assertFalse(segment_hits([0,5,0],[10,5,0],[[0,0,1],[9,9,3]]))
        self.assertTrue(segment_hits([0,5,1],[10,5,1],[[0,0,1],[9,9,3]]))
        self.assertFalse(segment_hits([0,0,0],[10,10,0],[[1,8,0],[2,9,0]]))
    def test_unknown_survey_stale_survey_wet(self):
        for k,v in [('completeness','unknown'),('dry',False),('until',4),('from',5)]:
            init=self.d['survey'][k];self.d['survey'][k]=v
            with self.subTest(key=k):
                self.assertEqual(set(self.state()['refused'].values()),{'wet-unknown-or-stale-survey'})
            self.d['survey'][k]=init
    def test_off_volume(self):
        self.d['survey']['volume'][0][1]=9
        self.assertEqual(set(self.state()['refused'].values()),{'outside-survey'})
    def test_anchored_to_surface_and_outward(self):
        self.d['ports'][0]['face']=[0,-1]
        self.assertEqual(self.state()['refused']['feed'],'no-outward-span')
        self.d['ports'][0]['face']=[0,1];self.d['ports'][0]['xyz'][0]=4
        self.assertEqual(self.state()['refused']['feed'],'no-outward-span')
    def test_polyline_preserves_real_ends(self):
        path=self.state()['polyline_xyz_exact']['feed']
        self.assertEqual(path[0],['0','10','5']);self.assertEqual(path[-1],['10','10','5'])
        self.assertEqual(len(path),9);self.assertEqual(min(F(v[1]) for v in path),8)
    def test_order_and_purity(self):
        before=json.dumps(self.d,sort_keys=True); r=self.state()
        self.assertEqual(before,json.dumps(self.d,sort_keys=True))
        for cat in ['sources','services','hosts','events','ports','edges']:self.d[cat].reverse()
        self.d['survey']['avoid'].reverse()
        self.assertEqual(r,self.state())
    def test_world_inputs_not_treated_as_positive_fixture(self):
        self.d['scope']='STRATA_DEV_EWG1_WEST'
        with self.assertRaisesRegex(ValueError,'untrusted scenario'):self.state()
    def test_duplicate_identity(self):
        self.d['edges'].append(self.d['edges'][0])
        with self.assertRaisesRegex(ValueError,'duplicate'):self.state()
    def test_port_wrong_date_or_host(self):
        self.d['ports'][0]['born']=0
        with self.assertRaisesRegex(ValueError,'support identity'):self.state()
if __name__=="__main__":unittest.main()
