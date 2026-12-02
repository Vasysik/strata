"""Aperture-bound facade relief for HEN3 08da; no gameplay or source edits."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from export_dev_exteriors import canonical, digest
from verify_seam_approaches import require

BASE="0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb"
HOUSE="319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32"
SCHEMA="STRATA_A00_DEV_FACADE_RELIEF_V1"


def sha(p):
    return hashlib.sha256(canonical(p)).hexdigest()


def overlap(a,b):
    return all(a[i]<b[i+3] and b[i]<a[i+3] for i in range(3))


def covers(r,parts):
    u,y,U,Y=r
    us=sorted({u,U,*[v for a,b,c,d in parts for v in (a,c) if u<v<U]})
    ys=sorted({y,Y,*[v for a,b,c,d in parts for v in (b,d) if y<v<Y]})
    return all(any(a<=s<t<=c and b<=v<w<=d for a,b,c,d in parts)
               for s,t in zip(us,us[1:]) for v,w in zip(ys,ys[1:]))


class Frame:
    def __init__(self,base,house):
        require(base["parcel_id"]==house["parcel_id"] and
                house["base_raw_sha256"]==sha(base) and
                house["base_decision_id"]==base["decision"]["decision_id"],"foreign source shell")
        d=base["decision"]
        require(d["purpose"]=="housing" and d["grammar"]=="concrete-panel-walkup" and
                3<=d["levels"]<=5,"only source panel walkups")
        self.H,self.levels=d["sill_cm"],d["levels"]
        slab=next(s for s in base["raw_development_collision_solids"] if s["role"]=="base-slab")
        p,q,r,s=slab["corners_xz_numerator_cm"]
        den=slab["xz_denominator"]
        self.o=tuple(Fraction(v,den) for v in p)
        a,b=[tuple(Fraction(x-y,den) for x,y in zip(k,p)) for k in (q,s)]
        self.axis=next(i for i,v in enumerate(a) if v)
        i=self.axis
        require(not a[1-i] and not b[i] and b[1-i] and
                list(r)==[x+y-z for x,y,z in zip(q,s,p)],"unsupported exact shell alignment")
        self.W,self.D=abs(a[i]),abs(b[1-i])
        self.U,self.V=(1 if a[i]>0 else -1),(1 if b[1-i]>0 else -1)
        self.walls=[self.local_box(s) for s in base["raw_development_collision_solids"] if s["role"]=="wall"]
        self.faces={
            "primary":(self.W,0,1,-1),"rear":(self.W,self.D,1,1),
            "side0":(self.D,0,0,-1),"side1":(self.D,self.W,0,1),
        }

    def inverse(self,p):
        i=self.axis
        return (p[i]-self.o[i])*self.U,(p[1-i]-self.o[1-i])*self.V

    def position(self,u,v,y):
        p=list(self.o)
        i=self.axis
        p[i]+=u*self.U
        p[1-i]+=v*self.V
        return [str(p[0]),str(y),str(p[1])]

    def local_box(self,s):
        uv=[self.inverse([Fraction(c,s["xz_denominator"]) for c in p]) for p in s["corners_xz_numerator_cm"]]
        u,v=zip(*uv)
        y,Y=s["y_range_cm"]
        return min(u),min(v),y,max(u),max(v),Y

    def wall(self,facade):
        _,surface,axis,direction=self.faces[facade]
        result=[]
        for r in self.walls:
            if r[axis+3 if direction>0 else axis]!=surface:continue
            u0,u1=r[1-axis],r[4-axis]
            result.append((u0,r[2],u1,r[5],r[axis+3]-r[axis]))
        return result

    def world_box(self,facade,u,y,U,Y,z,Z):
        _,surface,axis,direction=self.faces[facade]
        end=sorted((surface+direction*z,surface+direction*Z))
        return (u,end[0],y,U,end[1],Y) if axis else (end[0],u,y,end[1],U,Y)


def openings(frame,facade,rows):
    """Derive voids of opaque wall support strips, no per-parcel aperture coordinates."""
    H=frame.H
    opaque=[r[:4] for r in rows]
    W=frame.faces[facade][0]
    us=sorted({x for a,b,c,d,_ in rows for x in (a,c)})
    result=[]
    for f in range(frame.levels):
        floor=H+280*f
        ys=sorted({floor,floor+280,*[x for a,b,c,d,_ in rows for x in (b,d) if floor<x<floor+280]})
        for y,Y in zip(ys,ys[1:]):
            if not (85<=Y-y<=220 and floor+280>Y>y>floor):
                continue  # entrance void is never classified as a window
            holes=[]
            for u,U in zip(us,us[1:]):
                if any(a<=u<U<=c and b<=y<Y<=d for a,b,c,d in opaque):
                    continue
                if not covers((u,y-1,U,y),opaque) or not covers((u,Y,U,Y+1),opaque):
                    continue
                if holes and holes[-1][1]==u:
                    holes[-1]=(holes[-1][0],U)
                else:
                    holes.append((u,U))
            for u,U in holes:
                if not (50<=U-u<=410 and 12<u<U<W-12):
                    continue
                if covers((u-1,y,u,Y),opaque) and covers((U,y,U+1,Y),opaque):
                    result.append((f,u,y,U,Y))
    return result


def entries(frame):
    opaque=[r[:4] for r in frame.wall("primary")]
    H=frame.H
    us=sorted({x for a,b,c,d in opaque for x in (a,c)})
    out=[]
    for u,U in zip(us,us[1:]):
        if 90<=U-u<=350 and not covers((u,H,U,H+211),opaque) and not any(
                a<U and u<c and b<H+211 and H<d for a,b,c,d in opaque):
            out.append((u,U))
    require(len(out)==1,"no single exterior threshold for canopy")
    return out[0]


def body_envelopes(frame,house):
    outside=house["doors"][0]
    require(outside["name"]=="entry-building","unknown entrance door")
    u,v,U,V=outside["swept_box_xzy_local_cm"]
    body=[(u,v,frame.H,U,V,frame.H+outside["clear_opening_cm"][1])]
    den=house["coordinate_denominator_xz"]
    vertices=[(*frame.inverse((Fraction(x,den),Fraction(z,den))),y) for x,z,y,*_ in house["street_route"]]
    for (u,v,y),(U,V,Y) in zip(vertices,vertices[1:]):
        body.append((min(u,U)-32,min(v,V)-32,min(y,Y),max(u,U)+32,max(v,V)+32,max(y,Y)+211))
    return body


def model(base,house):
    frame=Frame(base,house)
    body=body_envelopes(frame,house)
    vertices=[]
    tri=[]
    windows=[]
    pieces=[]
    material=Counter()

    def patch(f,u,y,U,Y,z,Z,tag,fall=0):
        r=frame.world_box(f,u,y,U,Y,z,Z)
        require(not any(overlap(r,b) for b in body),"facade addition intrudes into entrance/route")
        require(not any(overlap(r,b) for _,b in pieces),"facade detail intersects an earlier detail")
        pieces.append((tag,r))
        a,b,c,A,B,C=r
        offset=len(vertices)
        _,surface,axis,direction=frame.faces[f]
        vertices.extend(frame.position(x,d,h-(fall if h==C and
                         (x,d)[axis]==surface+direction*Z else 0))
                        for h in (c,C) for x,d in ((a,b),(A,b),(A,B),(a,B)))
        for i,j,k,m in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            tri.extend(((offset+i,offset+j,offset+k,tag),(offset+i,offset+k,offset+m,tag)))
        material[tag]+=1

    for facade in frame.faces:
        rows=frame.wall(facade)
        opaque=[r[:4] for r in rows]
        for floor,u,y,U,Y in openings(frame,facade,rows):
            # Tapered-looking two-plane detail. All bars lie strictly outside
            # the clear aperture; backing/reveal ends before proven wall depth.
            n=len(pieces)
            for x,X in ((u-5,u),(U,U+5)):
                require(covers((x,y,X,Y),opaque),"frame lacks continuous wall support")
                patch(facade,x,y,X,Y,-9,4,"painted-timber-jamb")
            require(covers((u,Y,U,Y+6),opaque) and covers((u,y-6,U,y),opaque),
                    "window lintel or sill lacks original solid support")
            patch(facade,u-5,Y,U+5,Y+6,-9,4,"painted-timber-lintel")
            patch(facade,u-5,y-6,U+5,y,-9,12,"sloped-sill-metal-front",fall=4)
            windows.append({"face":facade,"floor":floor,"clear_unchanged_u_y_cm":[str(v) for v in (u,y,U,Y)],
                            "original_clear_size_cm":[str(U-u),str(Y-y)],"first_mesh_atom":n,
                            "frame_recess_into_source_wall_cm":9,"max_sill_projection_cm":12})
    require(windows,"no intact source windows suitable for relief")
    H=frame.H
    u,U=entries(frame)
    front=[r[:4] for r in frame.wall("primary")]
    require(covers((u-9,H+242,U+9,H+255),front),"porch has no original header bearing")
    patch("primary",u-9,H+242,U+9,H+255,-2,62,"precast-concrete-entry-canopy",fall=3)
    for x,X in ((u-9,u+2),(U-2,U+9)):
        require(covers((x,H+227,X,H+242),front),"porch bracket has no native wall face")
        patch("primary",x,H+227,X,H+242,-2,21,"short-canopy-bracket")
    out={"schema":SCHEMA,"parcel_id":base["parcel_id"],"source_epoch":base["decision"]["source_epoch"],
         "base_raw_sha256":sha(base),"interior_raw_sha256":sha(house),"render_only":True,
         "collision_records_added":0,"source_openings_modified":False,"source_placement_modified":False,
         "before":"coplanar original exterior panel quads at all window voids; no protruding window sill or entry canopy",
         "frame_profile_scope":"period-inspired timber casing with visible wall reveal and sill; no infill, mullion or glazing is added inside any original opening",
         "panel_joints_scope":"material seam candidate at actual floor datums; not extra collision boxes",
         "story_joint_y_cm":[H+280*k for k in range(1,frame.levels)],
         "door_and_body_envelopes_checked":len(body),"window_openings":windows,
         "supported_canopy":{"depth_from_original_face_cm":62,"underside_above_threshold_cm":242,
                            "lower_brackets_above_threshold_cm":227,
                            "evidence":"face contact with original above-door shell lintel and two wall-supported brackets; no structural strength claim"},
         "materials":dict(material),"positions_xyz_rational_cm":vertices,"triangles_with_material":tri,
         "references":{
            "1-464A working multilayer panel drawing, 1967, sheet 04":"https://meganorm.ru/Data2/1/4293778/4293778383.pdf#page=5",
            "1.136-3 timber double-window section, 1971, sheet 43":"https://gostrf.com/normadata/1/4293795/4293795423.pdf#page=43"},
         "scope":"original era design study, not copied series dimensions, period dates, collision proof or in-game GPU evidence"}
    out["content_sha256"]=digest(b"STRATA/a00-facade-relief/dev1",out)
    return out


def build(base,house):
    require([sha(v) for v in (base,house)]==[BASE,HOUSE],"wrong exact HEN3 source")
    return model(base,house)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("base",type=Path)
    p.add_argument("house",type=Path)
    a=p.parse_args()
    print(canonical(build(json.loads(a.base.read_bytes()),json.loads(a.house.read_bytes()))).decode())
