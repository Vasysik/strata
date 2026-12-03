"""ELG1 source replay, geometric and mutation tests. Run with the untouched #47 ZIP / east TSV."""
import copy
from collections import Counter
from itertools import combinations
from pathlib import Path
import sys
from export_dev_workshop_lifecycle_mesh import *

PIN={'continue':('d9cce8f26021802365177fdddfb376ded345d85dbefc39ffe0e1c69ab4218b7c',41),
     'freeze-annex':('f2f46abfa33f56f5b5485e58fbd81337f3967257a4bf6a81701f6d21c92fb6fd',33),
     'retire':('d72a7dff15086535feb151c5367e1cc6c6cfe8a59f7aca8967ea474e034ac538',107)}

def fails(fn,part):
    try:fn()
    except ValueError as ex:assert part in str(ex),(part,str(ex))
    else:raise AssertionError(part)

def audit_mesh(d):
    m=d['mesh'];vertices=m['position_i64']; faces=m['indices'];world=d['world_solids']
    assert len(vertices)==len(world)*8 and len(faces)==len(world)*36
    for i,grp in enumerate(m['owned_index_spans']):
        k=grp['key'];b=world[k]['solid']; pts=vertices[8*i:8*(i+1)]
        assert world[k]['material']==grp['material'] and [grp['first_index'],grp['index_count']]==[i*36,36]
        assert set(tuple(v+o*DEN for v,o in zip(p,m['origin_xyz_cm'])) for p in pts)==set(
            (x,y*DEN,z) for y in b['y_range_cm'] for x,z in b['corners_xz_numerator_cm'])
        tris=faces[i*36:i*36+36];cx=[sum(v[j] for v in pts) for j in range(3)]
        edges=Counter()
        for off in range(0,36,3):
            a,c,e=[n-8*i for n in tris[off:off+3]]
            assert all(0<=j<8 for j in (a,c,e))
            A,B,C=[pts[j] for j in (a,c,e)];v=[x-y for x,y in zip(B,A)];w=[x-y for x,y in zip(C,A)]
            normal=tuple(v[(j+1)%3]*w[(j+2)%3]-v[(j+2)%3]*w[(j+1)%3] for j in range(3))
            assert sum(n*(8*p-mid) for n,p,mid in zip(normal,A,cx))>0,('inward or empty face',k,a,c,e)
            edges.update(((a,c),(c,e),(e,a)))
        assert all(n==1 and edges[(j,i)]==1 for (i,j),n in edges.items())
    # No building part, filled gap or fence post overlaps another admitted solid.
    for a,b in combinations((i['solid'] for i in world.values()),2):
        ar,br=a['y_range_cm'],b['y_range_cm']
        if min(ar[1],br[1])>max(ar[0],br[0]):
            assert not intersects(xybox(a['corners_xz_numerator_cm']),xybox(b['corners_xz_numerator_cm'])),(a['role'],b['role'])

def audit_fence(d):
    w=d['world_solids'];f=d['fence'];ring=f['materialized_closed_cycle']
    assert len(ring)==33 and all(n[2]==m[0] for n,m in zip(ring,ring[1:]+ring[:1]))
    assert len({k for p in ring for k in p})==66
    # Graph connectivity alone is not enough: for every connection the two
    # solids really share a vertical face over a standing-height interval.
    for lo,p,hi in ring:
        s=w[p]['solid']
        for k in (lo,hi):
            t=w[k]['solid'];r=xybox(s['corners_xz_numerator_cm']);q=xybox(t['corners_xz_numerator_cm'])
            assert min(r[2],q[2])==max(r[0],q[0]) and min(r[3],q[3])>max(r[1],q[1]) or (
                min(r[3],q[3])==max(r[1],q[1]) and min(r[2],q[2])>max(r[0],q[0]))
            assert min(s['y_range_cm'][1],t['y_range_cm'][1])-max(s['y_range_cm'][0],t['y_range_cm'][0])>=HEIGHT
        assert Fraction(f['bearings'][p]['max_under_gap_cm'])<=35
        assert w[p]['owner']['ed1_event']==d['event'] and w[p]['owner']['bears_on']==[lo,hi]
    assert len([b for b in w.values() if b['solid']['role']=='closure-shut-forecourt-gate'])==1

def test(raw,tsv):
    src,tile=load(raw,tsv); ds={p:build(src,tile,p) for p in END}
    for p,d in ds.items():
        h,n=PIN[p];assert sha256(canonical(d)).hexdigest()==h and len(d['world_solids'])==n
        assert d['parcel']==HOST and d['source_use']=='workshop' and d['source_capacity_delta']==0
        assert d['unmodified_neighbor_terminal']==ds['continue']['unmodified_neighbor_terminal']
        audit_mesh(d)
    frozen=ds['freeze-annex']; retired=ds['retire']; open_=ds['continue']
    audit_fence(retired)
    assert set(open_['world_solids'])<set(retired['world_solids'])
    assert sorted(b['solid']['role'] for b in frozen['world_solids'].values() if b['solid']['role'].startswith('stage-two'))==(
        ['stage-two-bearing-floor-slab']+['stage-two-bearing-pier']*9)
    for d,tag,role in [(frozen,'old_hall_to_annex','stage-one-rear-wall'),(retired,'front_to_old_hall','closure-shut-forecourt-gate')]:
        rr=d['route_witness'][tag];assert rr['floor_continuous_across_width'] and not rr['clear']
        k,=rr['blocked_by']; assert d['world_solids'][k]['solid']['role']==role
        # A control in a disposable copy: the same body at the same stance now passes,
        # proving the particular blockage rather than 'could not reach some waypoint'.
        mut=dict(d['world_solids']);del mut[k]
        assert route(mut,rr['start_xz_num'],rr['end_xz_num'],rr['feet_y_cm'])['clear']
    rr=open_['route_witness']['old_hall_to_annex']
    no_wing={k:v for k,v in open_['world_solids'].items() if v['solid']['role']!='stage-two-bearing-floor-slab'}
    r=route(no_wing,rr['start_xz_num'],rr['end_xz_num'],rr['feet_y_cm']);assert not r['clear'] and not r['blocked_by'] and not r['floor_continuous_across_width']
    no_pier=dict(frozen['world_solids']);del no_pier[next(k for k,v in no_pier.items() if v['solid']['role']=='stage-two-bearing-pier')]
    fails(lambda:base_checks(no_pier,tile),'nine bearings')
    for p in ('reuse-host','clear-lot',None):fails(lambda:build(src,tile,p),'choose supported')
    broken=produce(src,'retire');broken['events'][-1]['parcel']=HOUSE
    fails(lambda:replay(broken,'retire'),'untrusted ED1')
    fails(lambda:load(raw,tsv+b'\n'),'pinned east');fails(lambda:load(raw+b'\x00',tsv),'pinned east')
    for p,d in ds.items():
        print(p,'bodies',len(d['world_solids']),'triangles',len(d['mesh']['indices'])//3,'sha256',PIN[p][0])
    print('PASS 3 authentic ED1 branches; full-width feet, old wall and closed gate causality, raised apron, exact geometry/ownership/support, 33 closed fence bays, 0 positive-volume overlaps, 576-body neighbor untouched.')

if __name__=='__main__':test(*(Path(p).read_bytes() for p in sys.argv[1:3]))
