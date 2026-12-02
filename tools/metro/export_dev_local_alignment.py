"""Produce a continuous dry development connector from actual #47 source.

One local connector or bounded source seam probe, no C1/A07 admission.
Preserves authored street and lot IDs, attachment road points and seam gate. Terrain is never flattened. Width envelope is a
conservative square Minkowski sum, checked against exact triangles.
"""
import argparse
import hashlib
import heapq
import io
import itertools
import json
import math
import zipfile
from collections import defaultdict
from functools import lru_cache
from fractions import Fraction
from pathlib import Path

from export_natural_support import clip, area2
from verify_seam_approaches import audit, require
from verify_seam_profile import Tile, coords, WET_LIMIT

CELL = 10000
REGION_CM = 400000
HALF_WIDTH = 250
SLOPE = 120
CROSS_SLOPE = 250
PAD = 50000
MARGIN = 50
DIRECTIONS = sorted((x,z)
                    for x in range(-5,6) for z in range(-5,6)
                    if 0<abs(x)+abs(z)<=6 and math.gcd(abs(x),abs(z))==1)


def dist(a,b):
    return math.isqrt(sum((x-y)**2 for x,y in zip(a,b)))


def hull(points):
    def slope(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    seq=sorted(set(points))
    lo,hi=[],[]
    for x in seq:
        while len(lo)>1 and slope(*lo[-2:],x)<=0:lo.pop()
        lo.append(x)
    for x in reversed(seq):
        while len(hi)>1 and slope(*hi[-2:],x)<=0:hi.pop()
        hi.append(x)
    return lo[:-1]+hi[:-1]


def swept(a,b,width=HALF_WIDTH+MARGIN):
    return hull([(p[0]+x,p[1]+z) for p in (a,b) for x in (-width,width) for z in (-width,width)])


def cells(poly):
    xs,zs=zip(*poly)
    return itertools.product(range(min(xs)//CELL,max(xs)//CELL+1),
                             range(min(zs)//CELL,max(zs)//CELL+1))


def positive(a,b):
    for p in (a,b):
        for u,v in zip(p,p[1:]+p[:1]):
            dx,dz=v[0]-u[0],v[1]-u[1]
            x,y=([dx*w[1]-dz*w[0] for w in q] for q in (a,b))
            if max(x)<=min(y) or max(y)<=min(x):return False
    return True


class Source:
    def __init__(self, raw, left, right):
        self.receipt=audit(raw)
        self.seam=next((x for x in self.receipt["seams"] if x["regions"]==[left,right]),None)
        require(self.seam and self.seam["status"]=="paired_proposals_only","source has no paired proposal")
        self.tiles={}
        self.lots=defaultdict(list)
        self.endpoints=[]
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for region,end in zip((left,right),self.seam["ends"]):
                pr=f"{region[0]}_{region[1]}/"
                rows=[l.split("\t") for l in z.read(pr+"metro.tsv").decode().splitlines()]
                self.tiles[region]=Tile(z.read(pr+"nature.bin"),rows[0])
                anchor=coords(end["anchor_cm"])
                streets=[]
                for l in rows[1:]:
                    if l[0]=="L":
                        poly=tuple(map(coords,l[7].split(";")))
                        for key in cells(poly):self.lots[key].append((l[2],poly))
                    elif l[0]=="S" and anchor in map(coords,l[5].split(";")):
                        streets.append(l[2])
                require(streets and set(streets)==set(end["streets"]),"attachment street changed")
                self.endpoints.append({"anchor_xz_cm":anchor,"street_ids":sorted(streets)})
        axis=0 if left[0]!=right[0] else 1
        for i in range(41):
            a=(40,i) if axis==0 else (i,40)
            b=(0,i) if axis==0 else (i,0)
            require(self.tiles[left].cell(*a)==self.tiles[right].cell(*b),"missing source seam")
        self.first=left
        self.last=right

    @lru_cache(maxsize=16384)
    def height(self,p):
        x,z=p
        return self.tiles[(x//REGION_CM,z//REGION_CM)].ground(x,z)[0]

    @lru_cache(maxsize=16384)
    def triangles(self,key):
        x,z=key
        tile=self.tiles.get((x//40,z//40))
        if tile is None:return None
        a,b,c,d=[tile.cell(xx,zz) for xx,zz in ((x%40,z%40),(x%40+1,z%40),(x%40,z%40+1),(x%40+1,z%40+1))]
        ax,az=x*CELL,z*CELL
        p,q,r,s=(ax,az),(ax+CELL,az),(ax,az+CELL),(ax+CELL,az+CELL)
        result=[]
        for points,values,gx,gz in (
            ((p,q,r),(a,b,c),b[0]-a[0],c[0]-a[0]),
            ((q,s,r),(b,d,c),d[0]-c[0],d[0]-b[0]),
        ):
            wet=any(kind!=0 or flags&2 or flood>=WET_LIMIT for _,_,flood,kind,flags in values)
            result.append((points,values[0][0],gx,gz,wet))
        return result

    @lru_cache(maxsize=240000)
    def deny(self,a,b):
        poly=swept(a,b)
        dx,dz=b[0]-a[0],b[1]-a[1]
        l2=dx*dx+dz*dz
        if l2==0:return "zero length"
        checked_lots=set()
        remains=False
        for key in cells(poly):
            ti=self.triangles(key)
            if ti is None:return "absent terrain"
            for name,lot in self.lots.get(key,()):
                if name not in checked_lots and positive(poly,lot):
                    return "existing lot footprint"
                checked_lots.add(name)
            for points,_,gx,gz,wet in ti:
                if not positive(poly,points):continue
                remains=True
                if wet:return "wet/high-risk source triangle"
                if (gx*dx+gz*dz)**2*1000**2 > (SLOPE*CELL)**2*l2:
                    return "longitudinal grade"
                if (gx*dz-gz*dx)**2*1000**2 > (CROSS_SLOPE*CELL)**2*l2:
                    return "cross slope"
        return None if remains else "no terrain support"

    def segment(self,a,b):
        require(not self.deny(a,b),f"unverified corridor segment: {self.deny(a,b)}")
        poly=swept(a,b)
        solid=[]
        covered=0
        grade_max=0
        for key in cells(poly):
            for source,anchor_y,gx,gz,_ in self.triangles(key):
                p=poly
                for c,d in zip(source,source[1:]+source[:1]):
                    p=clip(p,c,d)
                if len(p)<3 or not area2(p):continue
                covered+=area2(p)
                dx,dz=b[0]-a[0],b[1]-a[1]
                grade_max=max(grade_max,Fraction(abs(gx*dx+gz*dz)*1000,CELL*dist(a,b)))
                refx,refz=source[0]
                solid.append([[str(x),str(anchor_y+Fraction(gx*(x-refx)+gz*(z-refz),CELL)),str(z)] for x,z in p])
        require(covered==area2(poly),"incomplete exact source strip coverage")
        return {"endpoints_xz_cm":[a,b],"verified_clearance_envelope_xz_cm":poly,
                "source_surface_patches_xyz_cm":solid, "conservative_directed_grade_permille":str(grade_max)}


def route(source,start,target,west,zlim,xlim,step,limit):
    def legal(p):
        return zlim[0]<=p[1]<=zlim[1] and xlim[0]<=p[0]<=xlim[1] and (p[0]<=0 if west else p[0]>=0)
    require(legal(start) and legal(target),"authored anchor outside search")
    edges={start:(0,None)}
    q=[(dist(start,target),0,start)]
    count=0
    while q:
        _,cost,a=heapq.heappop(q)
        if a==target:
            points=[]
            while a is not None:
                points.append(a);a=edges[a][1]
            return list(reversed(points)),count
        if edges[a][0]!=cost:continue
        count+=1
        if count>limit:break
        moves=[(a[0]+dx*step,a[1]+dz*step) for dx,dz in DIRECTIONS]
        if dist(a,target)<=5*step:moves.append(target)
        ya=source.height(a)
        for b in moves:
            if not legal(b) or b==a:continue
            l=dist(a,b)
            if (b in edges and edges[b][0]<=cost+l+40) or source.deny(min(a,b),max(a,b)):continue
            c=cost+l+40+4*abs(source.height(b)-ya)
            if b in edges and edges[b][0]<=c:continue
            edges[b]=(c,a)
            heapq.heappush(q,(c+dist(b,target),c,b))
    return [],count


def smooth(s,points):
    out=[points[0]]
    i=0
    while i<len(points)-1:
        j=len(points)-1
        while j>i+1 and s.deny(points[i],points[j]):j-=1
        out.append(points[j]);i=j
    return out


def build_seam(raw):
    s=Source(raw,(-1,0),(0,0))
    original=list(map(coords,s.seam["path_cm"]))
    gate=coords(s.seam["gate_cm"])
    require(gate==(0,80000),"changed exact paired-source seam")
    accept=[]
    expanded=[]
    rejected_original={}
    for a,b in zip(original,original[1:]):
        if why:=s.deny(a,b): rejected_original[why]=rejected_original.get(why,0)+1
    for west,a,b in ((True,original[0],gate),(False,gate,original[-1])):
        xlim=(min(a[0],b[0])-PAD,max(a[0],b[0])+PAD)
        zlim=(min(p[1] for p in original)-PAD,max(p[1] for p in original)+PAD)
        got,n=route(s,a,b,west,zlim,xlim,1000,48000)
        expanded.append(n)
        if not got:
            return {"schema":"STRATA_A00_DEV_SEAM_PROBE_V1","status":"blocked_no_proven_route","blocked_side":"west" if west else "east",
                    "expanded":expanded,"anchors":s.endpoints,"gate_xz_cm":gate,
                    "original_rejections":rejected_original,"window_xz":[xlim,zlim],
                    "physical_transport_accepted":False}
        accept.append(smooth(s,got))
    result=accept[0]+accept[1][1:]
    require(result.count(gate)==1,"duplicated gate in joined route")
    patches=[s.segment(a,b) for a,b in zip(result,result[1:])]
    # All heights in the patch segments are exact rational centimeters.
    return {"schema":"STRATA_A00_DEV_SEAM_PROBE_V1","status":"source_verified_alignment_not_runtime_admitted",
            "source_ZIP_sha256":s.receipt["archive_sha256"],
            "planning_context_id":s.receipt["planning_context"],
            "terrain_tile_sha256":{str(k):v.sha for k,v in sorted(s.tiles.items())},
            "source_lot_IDs_modified":False,"anchors":s.endpoints,"gate_xz_cm":gate,
            "original_rejections":rejected_original,"expanded":expanded,
            "coordinates":"signed centimeters, exact fractional strings for surface patches",
            "max_long_grade_permille":SLOPE,"max_cross_slope_permille":CROSS_SLOPE,
            "half_width_cm":HALF_WIDTH,"added_clearance_margin_cm":MARGIN,
            "non_axis_non_45_degree_segments":sum(a[0]!=b[0] and a[1]!=b[1] and abs(a[0]-b[0])!=abs(a[1]-b[1]) for a,b in zip(result,result[1:])),
            "centerline_xz_cm":result,"segments":patches,
            "physical_transport_accepted":False,
            "limitations":"proven envelope and natural surface; no road engineering, junction geometry, semantic transport activation, or A07 gameplay"}


def build_local(raw):
    s=Source(raw,(-1,0),(0,0))
    wanted=(
        "c57a67343e19b48691399ac880452445a75d65dbdeea74c2c8bf25cda2175dd9",
        "2fdde0a8776593968085d820b3793c52865dcb6dc427e6bb33a60322e6870acb",
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        rows=[l.split("\t") for l in z.read("-1_0/metro.tsv").decode().splitlines()]
    lots={r[2]:r for r in rows if r[0]=="L" and r[1]=="1"}
    streets={r[2]:r for r in rows if r[0]=="S" and r[1]=="1"}
    ends=[]
    for p in wanted:
        require(p in lots,"missing source attachment lot")
        r=lots[p]
        attachment,entrance=map(coords,r[8].split(";"))
        _,_,_,_,width,segment=streets[r[3]]
        a,b=map(coords,segment.split(";"))
        px,pz=attachment[0]-a[0],attachment[1]-a[1]
        dx,dz=b[0]-a[0],b[1]-a[1]
        require(dx*pz==dz*px and 0<=dx*px+dz*pz<=dx*dx+dz*dz and int(width)>=HALF_WIDTH*2,
                "pilot attachment is not on existing compatible street")
        ends.append({"lot_id":p,"street_id":r[3],"purpose":r[5],"attachment_xz_cm":attachment,
                     "entrance_xz_cm":entrance})
    start,target=(d["attachment_xz_cm"] for d in ends)
    path,count=route(s,start,target,True,(35000,60000),(-110000,-80000),500,4000)
    require(path,"no local route proven for exact pilot attachments")
    selected=smooth(s,path)
    require(selected[0]==start and selected[-1]==target,"authored endpoints changed")
    patches=[s.segment(a,b) for a,b in zip(selected,selected[1:])]
    return {"schema":"STRATA_A00_DEV_LOCAL_ALIGNMENT_V1","status":"source_verified_local_alignment_not_runtime_admitted",
            "source_ZIP_sha256":s.receipt["archive_sha256"],
            "planning_context_id":s.receipt["planning_context"],
            "local_region":[-1,0],"district":1,"half_width_cm":HALF_WIDTH,
            "clearance_margin_cm":MARGIN,"no_fill_cut":True,"endpoints":ends,
            "source_tile_sha256":s.tiles[(-1,0)].sha,
            "straight_chord_blocker":s.deny(start,target),"searched_nodes":count,
            "constraints":"exact triangle support, dry entire swept 5 m width plus margin, directional grade 120‰, cross slope 250‰, zero positive overlap with existing lots",
            "non_axis_non_45_degree_segments":sum(a[0]!=b[0] and a[1]!=b[1] and abs(a[0]-b[0])!=abs(a[1]-b[1]) for a,b in zip(selected,selected[1:])),
            "centerline_xz_cm":selected,"segments":patches,
            "physical_transport_accepted":False,
            "limitations":"source rational patch envelopes, not unioned junction mesh; historical activation, pedestrian admission and A07 runtime are separate"}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    p.add_argument("--check-seam",action="store_true")
    args=p.parse_args()
    f=build_seam if args.check_seam else build_local
    print(json.dumps(f(args.archive.read_bytes()),sort_keys=True,separators=(",",":")))
