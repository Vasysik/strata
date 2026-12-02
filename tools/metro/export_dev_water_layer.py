"""Source-bound standing-water and channel queries for STRATA development.

Standing-water surfaces are real A03 clipped faces. Channel poly-lines are
hydrology inputs, not water surfaces, new excavations, or physics admission.
"""
import argparse
from fractions import Fraction as F
from functools import lru_cache
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

ARCHIVE_SHA256 = "1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
CHUNK_CM = 10000
REGION_CHUNKS = 40
SCHEMA = "STRATA_A03_STANDING_WATER_LAYER_DEV1"


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(body):
    return hashlib.sha256(body).hexdigest()


def canonical(body):
    return json.dumps(body, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def area2(poly):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))


def clip_axis(poly, axis, cutoff, sign):
    out=[]
    for a,b in zip(poly,poly[1:]+poly[:1]):
        d,e=(a[axis]-cutoff)*sign,(b[axis]-cutoff)*sign
        if d>=0:
            out.append(a)
        if d*e<0:
            t=F(d,d-e)
            out.append(tuple(a[i]+t*(b[i]-a[i]) for i in range(2)))
    return out


def packed(x,z,y):
    d=math.lcm(x.denominator,z.denominator)
    return [str(int(x*d)),str(int(z*d)),d,y]


def region_water(raw, rx, rz):
    check(sha(raw)==ARCHIVE_SHA256,"unexpected A03/A04 source archive")
    prefix=f"{rx}_{rz}/"
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names=z.namelist()
        check(len(names)==len(set(names)),"duplicate source member")
        check(prefix+"water.json" in names,"signed source region unavailable")
        sums=dict(line.split()[::-1] for line in z.read(prefix+"SHA256SUMS").decode().splitlines())
        bodies={k:z.read(prefix+k) for k in ("metro.tsv","nature.bin","water.json")}
        check(all(sha(v)==sums.get(k) for k,v in bodies.items()),"source member hash mismatch")
    h=bodies["metro.tsv"].decode().splitlines()[0].split("\t")
    ox,oz=rx*REGION_CHUNKS*CHUNK_CM,rz*REGION_CHUNKS*CHUNK_CM
    check(h[0]=="H" and h[3:5]==[str(rx),str(rz)] and h[8]==sums["nature.bin"],
          "source coordinate or nature lineage mismatch")
    document=json.loads(bodies["water.json"])
    check(set(document)=={"vertices_rational_cm","triangles","channel_edges"},"unexpected water schema")
    vertices=[]
    for x,z,d,y in document["vertices_rational_cm"]:
        check(type(d) is int and 0<d<=2_000_000 and type(y) is int and abs(y)<=1_000_000,
              "invalid water position")
        a,b=F(int(x),d),F(int(z),d)
        check(ox<=a<=ox+REGION_CHUNKS*CHUNK_CM and oz<=b<=oz+REGION_CHUNKS*CHUNK_CM,
              "standing-water vertex outside source region")
        vertices.append((a,b,y))
    triangles=[]
    seen=set()
    for a,b,c,k in document["triangles"]:
        check(all(type(i) is int and 0<=i<len(vertices) for i in (a,b,c)) and k in (1,4),
              "invalid water face or standing-water kind")
        key=tuple(sorted((a,b,c)))
        check(key not in seen and len(set(key))==3,"duplicate or degenerate standing-water face")
        seen.add(key)
        q=[vertices[i] for i in (a,b,c)]
        check(len({p[2] for p in q})==1 and area2([p[:2] for p in q]),
              "nonhorizontal or degenerate natural face")
        triangles.append((tuple(p[:2] for p in q),q[0][2],k))
    channels=[]
    seen=set()
    for e in document["channel_edges"]:
        check(len(e)==10 and all(type(v) is int for v in e),"invalid channel record")
        x,y,z,x1,y1,z1,w,flow,kind,flags=e
        check(all(v%CHUNK_CM==0 for v in (x,z,x1,z1)) and y>y1 and w>0 and flow>0
              and kind in (2,3) and max(abs(x1-x),abs(z1-z))==CHUNK_CM
              and ox<=x<ox+REGION_CHUNKS*CHUNK_CM and oz<=z<oz+REGION_CHUNKS*CHUNK_CM,
              "channel must be downhill and owned at original source start")
        check((x,z) not in seen,"duplicate channel owner")
        seen.add((x,z))
        channels.append(e)
    return triangles,channels,{"source_water_sha256":sums["water.json"],"source_nature_sha256":h[8],
                              "planning_context_sha256":h[2]}


class WaterWorld:
    """Lazily retain only bounded source-region spatial indexes, not meshes."""
    def __init__(self, raw):
        check(sha(raw)==ARCHIVE_SHA256,"unexpected A03/A04 source archive")
        self.raw=raw

    @lru_cache(maxsize=4)
    def region(self, rx, rz):
        faces,edges,lineage=region_water(self.raw,rx,rz)
        tiles={}
        lines={}
        for pts,y,k in faces:
            x,z=zip(*pts)
            for cz in range(min(z)//CHUNK_CM, math.ceil(max(z)/CHUNK_CM)):
                for cx in range(min(x)//CHUNK_CM, math.ceil(max(x)/CHUNK_CM)):
                    tiles.setdefault((cx,cz),[]).append((pts,y,k))
        for edge in edges:
            key=(edge[0]//CHUNK_CM,edge[2]//CHUNK_CM)
            lines.setdefault(key,[]).append(edge)
        return tiles,lines,lineage

    def chunk(self,cx,cz):
        rx,rz=cx//REGION_CHUNKS,cz//REGION_CHUNKS
        t,c,l=self.region(rx,rz)
        return project(cx,cz,rx,rz,t.get((cx,cz),()),c.get((cx,cz),()),l)


def project(cx,cz,rx,rz,triangles,channels,lineage):
    x,z=cx*CHUNK_CM,cz*CHUNK_CM
    vertices=[]
    lookup={}
    faces=[]
    clipped_area=F(0)
    for t,y,kind in triangles:
        p=list(t)
        for axis,cutoff,sign in ((0,x,1),(0,x+CHUNK_CM,-1),(1,z,1),(1,z+CHUNK_CM,-1)):
            p=clip_axis(p,axis,cutoff,sign)
        signed=area2(p)
        if not signed:
            continue
        if signed>0:
            p.reverse() # top/up in XYZ
        clipped_area+=abs(signed)
        for i in range(1,len(p)-1):
            face=(p[0],p[i],p[i+1])
            if not area2(face):
                continue
            indices=[]
            for a,b in face:
                key=(a,b,y)
                if key not in lookup:
                    lookup[key]=len(vertices)
                    vertices.append(packed(a,b,y))
                indices.append(lookup[key])
            faces.append(indices+[kind])
    check(clipped_area<=2*CHUNK_CM**2,"standing-water source exceeds nonoverlap bound")
    result={"schema":SCHEMA,"chunk_xz": [cx,cz], "region_xz":[rx,rz],
            "archive_sha256":ARCHIVE_SHA256,**lineage,
            "standing_water_vertices_rational_cm":vertices,"standing_water_triangles":faces,
            "standing_water_area_cm2":str(clipped_area/2),
            "owned_channel_centerlines_xzy_width_flow_kind_flags":list(channels),
            "collision_admitted":False,"channel_surface_generated":False}
    result["content_sha256"]=sha(b"STRATA/A03/water-layer-dev1\0"+canonical(result))
    return result


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("cx",type=int)
    p.add_argument("cz",type=int)
    a=p.parse_args()
    print(canonical(WaterWorld(a.archive.read_bytes()).chunk(a.cx,a.cz)).decode())
