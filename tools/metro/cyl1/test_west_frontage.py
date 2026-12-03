"""python -B -m unittest -v test_west_frontage  (fixtures directory beside file)"""
import copy, json, os, unittest, zipfile
from pathlib import Path
import west_frontage as c
F=Path(os.environ.get('CYL1_FIXTURES',Path(__file__).parent/'fixtures'))
NAMES={'archive':'source47.zip','assignments':'assignments.tsv','house':'agw2-house-b481.json',
       'streets':'street-rational.json','north':'agw1-north-paving.json'}
def objects(r):return {o['role']:o for o in r['objects']}
class CYL1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if F.is_dir():
            cls.bs={k:(F/path).read_bytes() for k,path in NAMES.items()}
        else:
            p=Path(__file__).parent/'fixture-cyl1.zip'
            if c.sha(p.read_bytes())!='f475c407fbe4197bf1ce852bb1379c621e1b53f2d556f64b5c629c6d4155c52f': raise ValueError('archived fixture commitment')
            with zipfile.ZipFile(p) as z: cls.bs={k:z.read(path) for k,path in NAMES.items()}
        cls.s=c.parse(cls.bs)
    def test_exact_default_and_stable_replay(self):
        r=c.generate(self.s);self.assertEqual(r,json.loads((Path(__file__).parent/'west-frontage-receipt.json').read_text()))
        x=copy.deepcopy(self.s)
        for k in ('roads','others','paving','parcels','solids','mount'):x[k].reverse()
        self.assertEqual(c.tree(r),c.tree(c.generate(x)))
    def test_no_demand_or_not_yet_built(self):
        self.assertFalse(c.generate(self.s,epoch=1)['objects'])
        self.assertFalse(c.generate(dict(self.s,demand=0))['objects'])
    def test_sources_reject_each_tamper_or_absence(self):
        for k in c.PINS:
            for data in ({j:v for j,v in self.bs.items() if j!=k},dict(self.bs,**{k:self.bs[k][:-1]})):
                with self.subTest(k=k),self.assertRaisesRegex(ValueError,'untrusted'):c.parse(data)
    def test_unoccupied_passage(self):
        r=objects(c.generate(self.s));self.assertEqual(set(r),{'rest-seat','margin-patch','door-luminaire'})
        for k in ['rest-seat','margin-patch']:
            b=r[k]['footprint_xz_cm'];self.assertIsNone(c.refusal(self.s,b))
            self.assertIsNone(c.suitability(self.s,b));self.assertFalse(c.hit(b,self.s['sweep']))
        self.assertFalse(c.hit(r['rest-seat']['footprint_xz_cm'],r['margin-patch']['footprint_xz_cm']))
        self.assertEqual(r['rest-seat']['free_margin_beyond_protected_corridor_cm'],38)
        self.assertEqual(c.refusal(self.s,c.rect(-103172,51250,78,27)),'pedestrian-corridor')
        self.assertEqual(c.refusal(self.s,c.rect(-102501,51700,78,27)),'roads')
        self.assertEqual(c.refusal(self.s,c.rect(-107000,49000,78,27)),'outside-frontage')
    def test_new_obstruction_cannot_create_a_prop(self):
        blocked=dict(self.s,paving=list(self.s['paving'])+[(-104999,50000,-102501,52300)])
        r=c.generate(blocked);self.assertEqual(list(objects(r)),['door-luminaire'])
        self.assertEqual(r['declined'],{'rest-seat':['paving','paving'],'margin-patch':['paving','paving']})
    def test_reuse_identity_across_care_and_ages(self):
        r=objects(c.generate(self.s));m=objects(c.generate(self.s,'maintained',0))
        self.assertEqual(m['margin-patch']['form'],'cut-grass');self.assertEqual(m['margin-patch']['height_cm'],8)
        self.assertEqual(r['margin-patch']['form'],'uncut-herb-margin');self.assertEqual(r['margin-patch']['height_cm'],65)
        self.assertEqual(r['margin-patch']['host_sky_rays_clear_of_3'],2)
        for k in r:self.assertEqual(r[k]['id'],m[k]['id'])
        self.assertLess(objects(c.generate(self.s,'abandoned',1))['margin-patch']['height_cm'],65)
        self.assertNotIn('margin-patch',objects(c.generate(self.s,'abandoned',0)))
    def test_plant_refuses_rock_aridity_deep_shade_and_flood(self):
        s=objects(c.generate(self.s))['margin-patch']['natural_sample']
        self.assertEqual(s['moisture_permille'],724);self.assertEqual(s['soil_classes'],[2,3])
        self.assertEqual(sum(r[2] for r in s['raw_triangle']),10000)
        for probe in (dict(s,soil_classes=[1]),dict(s,moisture_permille=320),dict(s,hazard=True),dict(s,flood_max=801)):
            self.assertIsNone(c.flora(probe,2,'abandoned',12))
        self.assertIsNone(c.flora(s,1,'abandoned',12))
        self.assertEqual(c.flora(dict(s,soil_classes=[3]),2,'abandoned',12),('self-seeded-shrub-patch',95))
    def test_jamb_fixing_and_power(self):
        s=self.s
        for mode,years in [('abandoned',12),('maintained',0)]:
            r=c.generate(s,mode,years);o=objects(r);lamp=o['door-luminaire'];x,y,z=lamp['xyz_cm']
            q,=[q for q in s['mount'] if c.geom(q)[1]<=z-8 and z+8<=c.geom(q)[3]]
            face=c.geom(q)[2];self.assertTrue(x-4<=face<x-3 and q['y_range_cm'][0]<y-6<y+6<q['y_range_cm'][1])
            self.assertFalse(c.hit(c.rect(x,z,4,8),s['sweep']));self.assertEqual(lamp['operation'],'off')
            self.assertIn('source-backed',r['no_wire']);self.assertNotIn('wire',o)
    def test_scenario_rejections(self):
        for mode,years,ep in [('unknown',0,2),('maintained',2,3),('abandoned',-1,2),('abandoned',1,7)]:
            with self.assertRaises(ValueError):c.generate(self.s,mode,years,ep)
if __name__=='__main__':unittest.main()
