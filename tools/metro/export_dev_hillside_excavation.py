"""Exact engineered podval cut over one immutable STRATA DEV C1 chunk."""
import argparse
import base64
import collections
import json
import struct
from fractions import Fraction
from pathlib import Path

from export_dev_exteriors import canonical, digest
from export_dev_hillside_podval import build as basement, sha
from verify_seam_approaches import require

SCOPE=b'STRATA/a05-hillside-excavation/v1'
AUTHORITATIVE_BASE='0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b'
SIZE=10000
STEP=1000

def area(poly):
    return sum(a[0]*b[1]-b[0]*a[1] for a,b in edges(poly))

def edges(poly):
    return zip(poly,poly[1:]+poly[:1])

def trim(poly,axis,k,sign):
    out=[]
    for a,b in edges(poly):
        u=(a[axis]-k)*sign
        v=(b[axis]-k)*sign
        if u>=0:
            out.append(a)
        if u*v<0:
            t=Fraction(u,u-v)
            out.append(tuple(x+(y-x)*t for x,y in zip(a,b)))
    return out if len(out)>=3 and area(out)>0 else []

def natural_triangles(rec):
    raw=base64.b64decode(rec['record_b64'],validate=True)
    require(len(raw)==1057 and raw[:2]==b'\1\0' and sha(raw)==rec['raw_sha256'],
            'inherited natural C1 record identity mismatch')
    cx,cz,epoch,kind,x,y,z,step,count=struct.unpack_from('<qqIBqqqII',raw,34)
    require((cx,cz)==tuple(rec['chunk']) and (epoch,kind,x,y,z,step,count)==(6,0,cx*SIZE,0,cz*SIZE,STEP,121),
            'unsupported inherited natural chunk encoding')
    h=struct.unpack_from('<121qH',raw,87)[:121]
    points=[(x+i*STEP,z+j*STEP,h[j*11+i]) for j in range(11) for i in range(11)]
    for j in range(10):
        for i in range(10):
            k=j*11+i
            a,b,c,d=(points[k+t] for t in (0,1,11,12))
            yield [a,b,c]
            yield [b,d,c]

def bounds_of(mask):
    xs,zs=zip(*mask)
    x,X,z,Z=min(xs),max(xs),min(zs),max(zs)
    require(len(mask)==4 and set(map(tuple,mask))=={(x,z),(X,z),(X,Z),(x,Z)}
            and (X-x,Z-z)==(1050,1400),'unsupported or open excavation mask')
    return x,z,X,Z

def frac(x):
    v=Fraction(x)
    return (v.numerator,v.denominator)

def encode(points,triangles):
    verts=[]
    ids={}
    def ident(p):
        key=tuple(frac(x) for x in p)
        if key not in ids:
            ids[key]=len(verts)
            verts.append(key)
        return ids[key]
    faces=[(ident(a),ident(b),ident(c),role) for a,b,c,role in triangles]
    require(len(ids)==len(points),'unused engineered vertices')
    return verts,faces

def sew_t_junctions(tris,points):
    """Split coincident edge subsegments without moving any original vertex."""
    result=[]
    extra=set()
    for a,b,c,role in tris:
        boundary=[]
        for p,q in edges([a,b,c]):
            boundary.append(p)
            dp=tuple(v-u for u,v in zip(p,q))
            axis=next(i for i,d in enumerate(dp) if d)
            mids=[]
            for r in points:
                if not min(p[axis],q[axis])<r[axis]<max(p[axis],q[axis]):
                    continue
                t=Fraction(r[axis]-p[axis],dp[axis])
                if all(r[i]==p[i]+dp[i]*t for i in range(3)):
                    mids.append((t,r))
            boundary.extend(r for _,r in sorted(mids))
        if len(boundary)==3:
            result.append((a,b,c,role))
            continue
        mid=tuple(Fraction(u+v+w,3) for u,v,w in zip(a,b,c))
        extra.add(mid)
        result.extend((p,q,mid,role) for p,q in edges(boundary))
    return result,points|extra

def remove_seam_split(faces,p):
    """Retriangulate the coplanar edge fan without the inserted seam point."""
    fan=[]
    keep=[]
    for a,b,c,role in faces:
        if p in (a,b,c):
            require(role=='natural-retained','engineered surface touching original chunk edge')
            tri=[a,b,c]
            i=tri.index(p)
            fan.append((tri[(i+1)%3],tri[(i+2)%3]))
        else:
            keep.append((a,b,c,role))
    forward=dict(fan)
    starts=set(forward)-set(forward.values())
    require(len(fan)==len(forward) and len(starts)==1,'nonmanifold original seam fan')
    node=next(iter(starts))
    poly=[node]
    while node in forward:
        node=forward.pop(node)
        poly.append(node)
    require(not forward and len(poly)>=3 and area(poly)>0,'broken original seam fan')
    # Preserve the polyline (including collinear vertices that other source triangles use).
    while len(poly)>3:
        for i,b in enumerate(poly):
            a,c=poly[i-1],poly[(i+1)%len(poly)]
            tri=[a,b,c]
            if area(tri)>0 and not any(q not in tri and
                    all(area([r,t,q])>=0 for r,t in edges(tri)) for q in poly):
                keep.append((a,b,c,'natural-retained'))
                poly.pop(i)
                break
        else:
            raise ValueError('cannot triangulate original signed seam fan')
    require(area(poly)>0,'collapsed original seam fan')
    keep.append((*poly,'natural-retained'))
    return keep

def face_edges_reverse(edges):
    return collections.Counter({(b,a):n for (a,b),n in edges.items()})

def cut_record(rec,mask,bottom):
    x,z,X,Z=bounds_of(mask)
    cx,cz=rec['chunk']
    ax,az=cx*SIZE,cz*SIZE
    require(ax<x<X<ax+SIZE and az<z<Z<az+SIZE,'cut must lie strictly inside one original chunk')
    planes=((0,x,1),(0,X,-1),(1,z,1),(1,Z,-1))
    outside_area=inside_area=0
    boundary=collections.Counter()
    outer_before=collections.Counter()
    points=set()
    faces=[]
    ymin=ymax=None
    def outer_edge(a,b):
        return (a[0]==b[0] and a[0] in (ax,ax+SIZE) or
                a[1]==b[1] and a[1] in (az,az+SIZE))
    def face(a,b,c,role):
        require(a!=b and a!=c and b!=c,'degenerate engineered face')
        points.update((a,b,c))
        faces.append((a,b,c,role))
    def planar(poly,role):
        for i in range(1,len(poly)-1):
            tri=(poly[0],poly[i],poly[i+1])
            if area(list(tri)):
                face(*tri,role)
    for triangle in natural_triangles(rec):
        outer_before.update((a,b) for a,b in edges(triangle) if outer_edge(a,b))
        inside=triangle
        for axis,k,sign in planes:
            if inside:
                inside=trim(inside,axis,k,sign)
        if not inside:
            outside_area+=area(triangle)
            planar(triangle,'natural-retained')
            continue
        inside=triangle
        for axis,k,sign in planes:
            if not inside:break
            part=trim(inside,axis,k,-sign)
            inside=trim(inside,axis,k,sign)
            if part:
                outside_area+=area(part)
                planar(part,'natural-retained')
        if not inside:continue
        inside_area+=area(inside)
        ys=[p[2] for p in inside]
        ymin=min(ys) if ymin is None else min(ymin,*ys)
        ymax=max(ys) if ymax is None else max(ymax,*ys)
        require(all(85<y-bottom<=300 for y in ys),'native cut bottom outside bearing envelope')
        planar([(a,b,bottom) for a,b,_ in inside],'engineered-bed')
        for a,b in edges(inside):
            if (a[0]==b[0] and a[0] in (x,X)) or (a[1]==b[1] and a[1] in (z,Z)):
                require(a!=b,'zero-length mask-wall interval')
                boundary[a,b]+=1
    # Signed seam identity: preserve X/Z, each elevation and the original edge direction.
    require(inside_area==2*(X-x)*(Z-z) and inside_area+outside_area==2*SIZE*SIZE,
            'source area missing or cut filled twice')
    neighbors={}
    for (a,b),count in sorted(boundary.items()):
        require(count==1 and a not in neighbors,'duplicate/open cut-wall interval')
        neighbors[a]=b
        A=(a[0],a[1],bottom)
        B=(b[0],b[1],bottom)
        face(a,B,A,'engineered-cut-wall')
        face(a,b,B,'engineered-cut-wall')
    first=min(neighbors)
    cursor=first
    cycle=[]
    for i in range(len(neighbors)):
        require(cursor in neighbors and cursor not in cycle,'disconnected cut wall')
        cycle.append(cursor)
        cursor=neighbors[cursor]
    require(cursor==first and area(cycle)==inside_area,'reversed or incomplete cut-wall loop')
    faces,points=sew_t_junctions(faces,points)
    expected_seam_points={p for edge in outer_before for p in edge}
    all_seam_points={p for p in points if p[0] in (ax,ax+SIZE) or p[1] in (az,az+SIZE)}
    for inserted in sorted(all_seam_points-expected_seam_points):
        faces=remove_seam_split(faces,inserted)
    points={p for tri in faces for p in tri[:3]}
    face_edges=collections.Counter()
    for a,b,c,_ in faces:
        face_edges.update(edges([a,b,c]))
    require(all(count==1 for count in face_edges.values()) and
            face_edges-face_edges_reverse(face_edges)==outer_before,
            'engineered replacement has unsewn or misoriented boundary')
    v,f=encode(points,faces)
    return dict(positions_xzy_rational_cm=v,triangles_with_surface=f,
                signed_original_chunk_edge_xzy=[[[frac(c) for c in p] for p in edge]
                                                for edge in sorted(outer_before)],
                signed_cut_wall_top_loop_xzy=[[frac(c) for c in p] for p in cycle],
                inherited_c1_grade_inside_mask_extrema_cm=[frac(ymin),frac(ymax)],
                twice_projected_area_retained_cm2=frac(outside_area),twice_projected_area_bed_cm2=frac(inside_area))

def build(raw,assignments,carrier_bytes):
    # Rebuild the exact original housing decision/provenance, foundation and wet flags.
    parent=basement(raw,assignments,carrier_bytes)
    require(sha(canonical(parent))==AUTHORITATIVE_BASE,'unsupported basement variant')
    receipt=parent['terrain_cut_requirement']
    carrier=json.loads(carrier_bytes)
    recs=carrier['chunks']
    matching=[r for r in recs if tuple(r['chunk'])==tuple(receipt['chunk'])]
    require(len(matching)==1,'missing or duplicate natural source chunk')
    rec=matching[0]
    require(rec['raw_sha256']==receipt['natural_record_sha256'] and
            rec['c1_record_hash']==receipt['natural_record_c1_hash'],'foreign cut source binding')
    mesh=cut_record(rec,receipt['cut_mask_xz_cm'],receipt['cut_target_bottom_y_cm'])
    out=dict(schema='STRATA_A05_DEV_HILLSIDE_EXCAVATION_V1',parcel_id=parent['parcel_id'],
             basement_raw_sha256=AUTHORITATIVE_BASE,source_water_sha256=parent['source_water_sha256'],
             natural_carrier_sha256=sha(carrier_bytes),target_chunk=rec['chunk'],
             immutable_target_natural_record_sha256=rec['raw_sha256'],
             immutable_adjacent_record_refs=[{k:r[k] for k in ('chunk','raw_sha256','c1_record_hash')}
                  for r in recs if tuple(r['chunk'])!=tuple(rec['chunk'])],
             cut_bounds_xz_cm=bounds_of(receipt['cut_mask_xz_cm']),
             cut_bottom_cm=receipt['cut_target_bottom_y_cm'],
             surface_roles={'natural-retained':'original material 1 source top, clipped exactly',
                 'engineered-bed':'separate material; back face beneath foundation raft',
                 'engineered-cut-wall':'separate material; cave boundary abuts perimeter solids'},
             water_evidence={'surface_clear_buffer_cm':receipt['standing_water_clearance_cm'],
                 'modeled_groundwater':False},
             wire_contract='single exact shared mesh for future render/collision replacement; never render and collide with original target top as well',
             runtime_admitted=False,geometry=mesh)
    out['content_sha256']=digest(SCOPE,out)
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','natural_carrier'):
        parser.add_argument(name,type=Path)
    p=parser.parse_args()
    print(canonical(build(p.archive.read_bytes(),p.assignments.read_bytes(),
                          p.natural_carrier.read_bytes())).decode())
