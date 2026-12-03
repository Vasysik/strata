"""Source alignment, swept routing, occlusion and state tests. No browser/WASM claim."""
from fractions import Fraction as F
import itertools
from pathlib import Path
import sys
import unittest

import export_dev_west_workshop as w

class WestWorkshop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw=w.inputs(sys.argv_saved)
        cls.source=w.select(*cls.raw)
        cls.native,cls.lot,cls.street,cls.tile,_=cls.source
        cls.g=w.model(*cls.source)
        cls.frame=cls.g["frame"]
        cls.x,cls.z=map(F,cls.frame["origin_xz_cm"])
        cls.y=cls.frame["finished_floor_y_cm"]
        cls.base=cls.native["raw_development_collision_solids"]+cls.g["fixed_solids"]
    def collect(self,states={}):
        return self.base+[s for k,v in self.g["doors"].items() for s in v[states.get(k,"open")]]
    def rect(self,s):
        x,z,X,Z=w.bounds(s);return (x-self.x,self.z-z,X-self.x,self.z-Z)
    def hits(self,rect,h0,h1,records):
        a,b,c,d=rect
        return [s for s in records if s["y_range_cm"][0]-self.y<h1 and s["y_range_cm"][1]-self.y>h0 and
                (lambda r:r[0]<c and a<r[2] and r[1]<d and b<r[3])(self.rect(s))]
    def test_exact_input_mutation_rejected(self):
        for i,k in ((0,"WEST_ARCHIVE"),(1,"NATIVE_ASSIGNMENTS"),(2,"wrong verified cohort source index"),(3,"WEST37_LEDGER")):
            raw=self.raw[:];raw[i]+=b" "
            with self.assertRaisesRegex(ValueError,k):w.select(*raw)
        native=dict(self.native,parcel_id="other")
        with self.assertRaisesRegex(ValueError,"SHELL_BYTES"):w.model(native,*self.source[1:])
    def test_determinism(self):
        self.assertEqual(w.canonical(w.build(*self.raw)),w.canonical(self.g))
        self.assertEqual(w.sha(w.canonical(self.native)),self.g["source_shell_sha256"])
    def test_rooms_load_paths_and_real_clearance(self):
        g=self.g;rs=g["room_bounds_local_uv_cm"]
        wall=next(s for s in g["fixed_solids"] if s["id"]=="back-room-divider")
        self.assertEqual(self.rect(wall)[3],F(str(rs["service"][3])))
        # End faces land on solid full-height piers, not glazing or an empty crack.
        for norm,idx in (((-1,0),"partition-a"),((1,0),"partition-d"),((0,1),"back-room-divider")):
            q=next(s for s in g["fixed_solids"] if s["id"]==idx)
            a,b,c,d=self.rect(q);now=norm
            probe=(a-1,b+1,a,d-1) if now==(-1,0) else (c,b+1,c+1,d-1) if now==(1,0) else (a+1,d,c-1,d+1)
            for ht in (90,170,380,480):
                self.assertEqual([s["role"] for s in self.hits(probe,ht,ht+1,self.native["raw_development_collision_solids"])],["wall"])
        self.assertEqual(len([s for s in self.base if s["role"]=="terrain-bearing-pier"]),4)
        self.assertEqual(len(g["apertures"]),9);self.assertEqual(len(g["room_bounds_local_uv_cm"]),3)
    def test_open_route_swept_clear(self):
        # A continuous 60x60x205 cm circumscribing prism per axis-aligned line segment,
        # not waypoint hits. The terrain/tread transitions are checked independently.
        p=self.g["route_centers_local_uv_cm"];static=self.collect()
        for name,path in p.items():
            for (a,b),(c,d) in zip(path,path[1:]):
                self.assertTrue(a==c or b==d)
                r=(min(a,c)-30,min(b,d)-30,max(a,c)+30,max(b,d)+30)
                if b<0:  # conservative headroom including the stepped leading foot.
                    h=max(self.tile.ground(self.x+a,self.z-b)[0]-self.y,
                          self.tile.ground(self.x+c,self.z-d)[0]-self.y,0)
                else:h=0
                self.assertEqual(self.hits(r,h,h+205,static),[],(name,r))
                if b>=90:
                    slab=next(s for s in self.base if s["role"]=="base-slab");bb=self.rect(slab)
                    self.assertTrue(bb[0]<=r[0]<r[2]<=bb[2] and bb[1]<=r[1]<r[3]<=bb[3])
    def test_real_approach_and_floor_join(self):
        g=self.g;u=int(g["route_centers_local_uv_cm"]["dock"][0][0]); start=g["route_centers_local_uv_cm"]["dock"][0][1]
        xs=(-30,0,30)
        t=[r for r in g["fixed_solids"] if r["role"]=="ground-bearing-front-tread"]
        self.assertEqual(self.rect(t[0])[3],self.rect(t[1])[1]);self.assertEqual(self.rect(t[1])[3],0)
        self.assertEqual(t[1]["y_range_cm"][1],self.y)
        for k in xs:
            prev=None
            for v in range(start,1):
                wy,wet=self.tile.ground(self.x+u+k,self.z-v);self.assertFalse(wet)
                floor=wy
                for solid in t:
                    a,b,c,d=self.rect(solid)
                    if a<=u+k<=c and b<=v<=d:
                        self.assertLessEqual(solid["y_range_cm"][0],wy)
                        floor=max(floor,solid["y_range_cm"][1])
                if prev is not None:self.assertLessEqual(abs(prev-floor),18)
                prev=floor
            self.assertEqual(prev,self.y)
    def test_closed_blocks_only_its_own_opening(self):
        doors=self.g["doors"]
        spans={"loading":(893,-35,893,85),"service":(386,570,386,688),"store":(1246,570,1246,688)}
        for vals in itertools.product(("closed","open"),repeat=3):
            state=dict(zip(doors,vals));records=self.collect(state)
            for name,(u,v,x,z) in spans.items():
                seen=self.hits((u-30,v-30,x+30,z+30),0,205,records)
                self.assertEqual(len(seen)>0,state[name]=="closed")
                self.assertTrue(all(s["id"].startswith(name+"-") for s in seen))
    def test_sightlines_in_actual_triangle_buffers(self):
        # Axis rays, intersection in the orthogonal (X,Y) or (Z,Y) plane. Skip
        # edge-grazing tests and coplanar rays; handedness/double-sided is explicit.
        g=self.g; static=g["static_mesh"]
        def ray(u,v,h,delta,along,meshes):
            axis=0 if along=="u" else 1;cross=1-axis
            origin=[float(self.x+u),float(self.z-v),self.y+h];off=delta if axis==0 else -delta
            hits=[]
            for m in meshes:
                p=m["positions_xzy_cm"]
                for i,j,k,mat in m["triangles_with_material"]:
                    tri=[p[i],p[j],p[k]];a,b,c=[(q[cross],q[2]) for q in tri];q=(origin[cross],origin[2])
                    def det(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
                    area=det(a,b,c)
                    if abs(area)<1e-8:continue
                    weights=[det(q,b,c)/area,det(a,q,c)/area,det(a,b,q)/area]
                    if min(weights)<-1e-7:continue
                    t=(sum(ww*pp[axis] for ww,pp in zip(weights,tri))-origin[axis])/off
                    if 0<t<1:hits.append((t,mat))
            return {m for _,m in hits}
        def scene(states={}):
            return [static]+[i for k,v in g["door_state_mesh"].items() for i in v[states.get(k,"open")]]
        for k,u in (("loading",890),("service",380),("store",1240)):
            v=-36 if k=="loading" else 575; delta=105
            self.assertEqual(ray(u,v,171,delta,"v",scene()),set())
            m="oxidised-loading-door" if k=="loading" else "worn-service-timber"
            self.assertEqual(ray(u,v,171,delta,"v",scene({k:"closed"})),{m})
        self.assertEqual(ray(158,220,171,-211,"u",scene()),{"dusty-glass"})
        self.assertIn("weathered-panel",ray(158,220,95,-211,"u",scene()))
        self.assertEqual(ray(560,550,171,170,"v",scene()),{"dusty-glass"})
        self.assertIn("dusty-lime-render",ray(720,550,171,170,"v",scene()))
        # Ground and soffit triangle buffer faces span the occupied rectangle.
        for mat,h in (("scoured-concrete",self.y),("soffit-concrete",self.y+520)):
            good=[q for *q,m in static["triangles_with_material"] if m==mat and
                    all(static["positions_xzy_cm"][j][2]==h for j in q)]
            self.assertTrue(any(max(static["positions_xzy_cm"][i][0] for i in q)-min(static["positions_xzy_cm"][i][0] for i in q)>1700 for q in good))
if __name__=="__main__":
    sys.argv_saved=sys.argv[1:];unittest.main(argv=[sys.argv[0]],verbosity=2)

