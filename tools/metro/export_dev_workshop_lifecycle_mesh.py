"""ELG1: materialized ED1 workshop alternatives. Explicit DEV policy; no runtime writes."""
import argparse
import io
import math
import zipfile
from fractions import Fraction
from hashlib import sha256
from pathlib import Path

from export_dev_epoch_depth import bind, produce, canonical, digest, HOST, HOUSE, PH
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import Tile

DEN = 1000000
ARCH = '1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17'
ASSIGN = '4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2'
CONTEXT = '93a79fb3fc71d693c5590dc91251e578e56de805f0d7da2f8450bf3472a3b7d0'
ED1 = '56668a859eed8619ef9340085a1cc631085cf7c9'
LEDGERS = {'continue':'a8750b745a5cd5bc46757c9189bc4d09b40d0ce3feca5fc466960f330479cf27',
           'freeze-annex':'a153e3105eb8425fcc4dc71b945dfa064d0857a3ef897ce12c8e9bb2b488f340',
           'retire':'acc25f3675822c343fc69787beaeb6dcd11da9b8ed389303053507fb49096895'}
END = {'continue':'annex-connected','freeze-annex':'annex-stopped-at-slab','retire':'site-fenced'}
HEADING = tuple(range(4))
RADIUS, HEIGHT = 30, 175  # walking box, no climbing/crouching/jumping
def load(raw, tsv):
    require(sha256(raw).hexdigest()==ARCH and sha256(tsv).hexdigest()==ASSIGN, 'not pinned east inputs')
    src=bind(raw,tsv)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        tile=Tile(z.read('0_0/nature.bin'),z.read('0_0/metro.tsv').decode().splitlines()[0].split('\t'))
    require(tile.sha==src['v']['source_tile_sha256'], 'east tile not bound')
    return src, tile

def replay(doc, policy):
    require(policy in END and doc['policy']==policy and sha256(canonical(doc)).hexdigest()==LEDGERS[policy], 'untrusted ED1 ledger')
    require(doc['context']==CONTEXT and doc['region']==[0,0] and doc['phase_design_sha256']==PH,'wrong ED1 context')
    active=set(); previous=None; trace=[]
    for ev in doc['events']:
        if ev['parcel']!=HOST: continue
        take, remove = set(ev['add']),set(ev['remove'])
        require(previous==ev['previous'] and remove<=active and not take&active,'invalid ED1 transition')
        active=(active-remove)|take
        require(digest(b'STRATA/ED1/set',sorted(active))==ev['solid_set_sha256'], 'wrong state commitment')
        previous=ev['id']; trace.append(ev)
    require(previous==doc['terminal_by_parcel'][HOST] and trace[-1]['kind']==END[policy], 'not terminal')
    return active,trace

def xybox(poly):
    xs,zs=zip(*poly); rect=min(xs),min(zs),max(xs),max(zs)
    x,z,X,Z=rect
    require(len(poly)==4 and x<X and z<Z and set(map(tuple,poly))=={(x,z),(X,z),(X,Z),(x,Z)},'not an axis-aligned east quad')
    return rect

def rectpoly(r,den=1):
    x,z,X,Z=r
    return [[a*den,b*den] for a,b in ((x,z),(X,z),(X,Z),(x,Z))]

def intersects(a,b):
    return min(a[2],b[2])>max(a[0],b[0]) and min(a[3],b[3])>max(a[1],b[1])

def materials(variant):
    index={}
    for st in variant['stages']:
        g=st['geometry']; bodies=g['raw_development_collision_solids']
        require(len(g['positions_xzy_cm'])==8*len(bodies) and len(g['triangles_with_material'])==12*len(bodies),'not source prism topology')
        for i,b in enumerate(bodies):
            vertices=[[x//DEN,z//DEN,y] for y in b['y_range_cm'] for x,z in b['corners_xz_numerator_cm']]
            require(list(map(list,g['positions_xzy_cm'][8*i:8*i+8]))==vertices,'material does not own prism')
            f=g['triangles_with_material'][12*i:12*i+12]
            mats={r[3] for r in f}
            require(len(mats)==1 and set(k for r in f for k in r[:3])==set(range(8*i,8*i+8)), 'foreign A00 triangle ownership')
            key=digest(b'STRATA/ED1/solid',b);mat=mats.pop()
            require(index.get(key,mat)==mat,'A00 material changed on retained body')
            index[key]=mat
    return index

def terrain(tile,r):
    lo,hi,wet,projected=support(tile,rectpoly(r))
    require(not wet and projected>0,'unbuildable fence/footing')
    return lo,hi

def base_checks(bodies, tile):
    slabs={}; piers={}
    for k,item in bodies.items():
        b=item['solid']; role=b['role']
        if not role.endswith(('bearing-pier','bearing-floor-slab')): continue
        stage=role[:9]
        r=xybox(b['corners_xz_numerator_cm'])
        if role.endswith('slab'):
            require(stage not in slabs,'duplicate stage deck')
            slabs[stage]=(b,r)
        else: piers.setdefault(stage,[]).append((k,b,r))
    out={}
    for stage,(floor,fbox) in sorted(slabs.items()):
        group=piers.get(stage,[])
        require(len(group)==9,'unsupported deck: expected original nine bearings')
        for k,b,r in group:
            (lo,hi)=terrain(tile,tuple(Fraction(x,DEN) for x in r))
            require(b['y_range_cm'][0]<=lo<=hi<=b['y_range_cm'][1]==floor['y_range_cm'][0] and
                    fbox[0]<=r[0]<r[2]<=fbox[2] and fbox[1]<=r[1]<r[3]<=fbox[3],
                    'bearing detached from natural surface or deck')
        out[stage]={'deck_underside_cm':floor['y_range_cm'][0],'natural_bearing_ids':sorted(k for k,_,_ in group)}
    require(set(piers)==set(slabs),'bearings without corresponding deck')
    return out

def fence(contour,tile,host_bodies,event,origin):
    """Inward setback; soil-bearing posts, panels seated on posts, not floating over terrain."""
    x0,z0,x1,z1=xybox(contour)
    require((x1-x0,z1-z0)==(1800,1800) and origin[0]==x1 and 0<origin[2]-z0<z1-z0, 'not the pinned east frontage')
    front={(k):b['solid'] for k,b in host_bodies.items() if b['solid']['role']=='frontage-bearing-tread'}
    require(len(front)==1,'ambiguous actual forecourt')
    tread_id,tread=next(iter(front.items()))
    tb=xybox(tread['corners_xz_numerator_cm'])
    tbox=tuple(Fraction(n,DEN) for n in tb); tread_top=tread['y_range_cm'][1]
    require(tbox[0]<x1-13<tbox[2] and tbox[1]<origin[2]<tbox[3],'no tread at the authorized gate line')
    x0+=13; z0+=13; x1-=13; z1-=13
    a,b,c,d=(x1,z0),(x1,z1),(x0,z1),(x0,z0)
    # Sole opening aligns to the attached source road, never to a nearest-looking street.
    require(tbox[1].denominator==tbox[3].denominator==1 and tbox[3]-tbox[1]>=2*RADIUS, 'nonintegral or narrow gate sill')
    # The road apron is ~54 cm above the soil here. Put gateposts OUTSIDE
    # its actual cheeks and terminate the closed leaf on the higher tread, not the soil.
    ga,gb=(x1,int(tbox[1])-6),(x1,int(tbox[3])+6)
    controls=[a,ga,gb,b,c,d,a]
    def segment(p,q,is_gate=False):
        span=max(abs(v-u) for u,v in zip(p,q)); n=1 if is_gate else math.ceil(span/225)
        return [tuple(u+(v-u)*i//n for u,v in zip(p,q)) for i in range(n)]
    points=[p for i,(l,r) in enumerate(zip(controls,controls[1:])) for p in segment(l,r,i==1)]
    require(len(set(points))==len(points),'duplicate fence post')
    out={}; receipts={}; sequence=[]; pr=[]
    def add(r,y0,y1,role,material,parent_refs,receipt):
        require(x0-6<=r[0]<r[2]<=x1+6 and z0-6<=r[1]<r[3]<=z1+6 and y0<y1,'out-of-lot or degenerate barrier')
        g={'kind':'extruded-quad-xzy','role':role,'corners_xz_numerator_cm':rectpoly(r,DEN),'xz_denominator':DEN,'y_range_cm':[y0,y1]}
        k=digest(b'STRATA/ELG1/fence-member',[CONTEXT,HOST,event,g])
        require(k not in out,'duplicate fence member')
        out[k]={'solid':g,'material':material,'owner':{'source':'ELG1-explicit-retire','parcel':HOST,'ed1_event':event,'bears_on':parent_refs}}
        receipts[k]=receipt
        return k
    for px,pz in points:
        r=(px-6,pz-6,px+6,pz+6); lo,hi=terrain(tile,r)
        top=math.ceil(max(hi,tread_top) if (px,pz) in (ga,gb) else hi)+215
        require(not intersects(r,tbox),'gate post conflicts with retained frontage tread')
        pr.append((add(r,math.floor(lo)-24,top,'closure-soil-driven-post','aged-galvanized-steel',
                       [tile.sha],{'soil_range_cm':[str(lo),str(hi)],'min_embed_cm':24}),top))
    for i,(p,q) in enumerate(zip(points,points[1:]+points[:1])):
        j=(i+1)%len(points)
        if p[0]==q[0]:r=(p[0]-3,min(p[1],q[1])+6,p[0]+3,max(p[1],q[1])-6)
        else:r=(min(p[0],q[0])+6,p[1]-3,max(p[0],q[0])-6,p[1]+3)
        is_gate=p==ga and q==gb
        lo,hi=terrain(tile,r)
        require(intersects(r,tbox)==is_gate,'unresolved forecourt crossing')
        bottom=math.ceil(max(hi,tread_top) if is_gate else hi)+5
        top=min(pr[i][1],pr[j][1])-7
        walk_base=lo
        if is_gate:
            require(tbox[0]<=r[0] and tbox[2]>=r[2] and tbox[1]==r[1] and tbox[3]==r[3], 'part of shut leaf misses raised tread')
            walk_base=tread_top
        require(bottom-walk_base<=35 and top-bottom>=175,'unacceptable clearance above exposed surface')
        key=add(r,bottom,top,'closure-shut-forecourt-gate' if is_gate else 'closure-infill-panel',
                'oxidized-gate-sheet' if is_gate else 'aged-corrugated-sheet',[pr[i][0],pr[j][0]],
                {'natural_range_cm':[str(lo),str(hi)],'tread_id':tread_id if is_gate else None,'max_under_gap_cm':str(bottom-walk_base)})
        sequence.append([pr[i][0],key,pr[j][0]])
    return out,{'boundary_source':'original_lot_boundaries_xz_cm','edge_to_post_center_inset_cm':13,
                'materialized_closed_cycle':sequence,'bearings':receipts}

def surface(row):
    """One exact outward-wound indexed prism drives both draw and obstacle; no cm flooring."""
    poly=row['corners_xz_numerator_cm']; xybox(poly)
    y0,y1=row['y_range_cm']; require(y0<y1 and row['xz_denominator']==DEN,'unsupported solid')
    area=sum(x*w-X*z for (x,z),(X,w) in zip(poly,poly[1:]+poly[:1]))
    top=list(HEADING) if area<0 else list(reversed(HEADING))
    quads=[list(reversed(top)),[i+4 for i in top]]
    for i,j in zip(top,top[1:]+top[:1]): quads.append([i,j,j+4,i+4])
    v=[(x,y*DEN,z) for y in (y0,y1) for x,z in poly]
    faces=[face for a,b,c,d in quads for face in ((a,b,c),(a,c,d))]
    return v,faces

def route(world, a, b, y):
    """Continuous standing-box sweep on a straight east/west line. Strict positive-area obstruction."""
    require(a[1]==b[1] and a[0]!=b[0],'unsupported route direction')
    x0,x1=sorted((a[0],b[0])); rad=DEN*RADIUS; z=a[1]
    sweep=(x0-rad,z-rad,x1+rad,z+rad); floors=[]; blockers=[]
    for key,item in world.items():
        s=item['solid']; rect=xybox(s['corners_xz_numerator_cm']); floor,top=s['y_range_cm']
        if not intersects(sweep,rect): continue
        if floor<y+HEIGHT and y<top: blockers.append(key)
        if top==y and rect[1]<=sweep[1] and rect[3]>=sweep[3]:
            floors.append((max(sweep[0],rect[0]),min(sweep[2],rect[2])))
    end=sweep[0]
    for lo,hi in sorted(floors):
        if lo>end:break
        end=max(hi,end)
    return {'clear':not blockers and end>=sweep[2], 'floor_continuous_across_width':end>=sweep[2],
            'blocked_by':sorted(blockers),'start_xz_num':a,'end_xz_num':b,'feet_y_cm':y,
            'width_cm':2*RADIUS,'height_cm':HEIGHT}

def build(src,tile,policy):
    require(policy in LEDGERS,'choose supported explicit policy')
    doc=produce(src,policy); active,events=replay(doc,policy); last=events[-1]; v=src['v']
    mats=materials(v); world={}
    for k in active:
        s=doc['components'][k]
        require(k in mats and k==digest(b'STRATA/ED1/solid',s),'not original workshop body')
        world[k]={'solid':s,'material':mats[k],'owner':{'source':'ED1/A00','parcel':HOST,'solid_id':k}}
    before,after=v['stages']
    wp={name:([x,z],y) for x,z,y,name in after['verified_walk_witness_xz_numerator_y_cm']}
    # Source entry point is the native front boundary on axis; the farther
    # source tread midpoint is on its street side. No global fake origin.
    boundary=doc['original_lot_boundaries_xz_cm'][HOST]
    entrance=src['lots'][HOST][8].split(';')[-1].split(',')
    sill=after['source_sill_cm']; origin=[int(entrance[0]),sill,int(entrance[1])]
    bearings=base_checks(world,tile); fproof=None
    if policy=='retire':
        require(last['closed_fence_xz_cm']==boundary and last['gate_policy']=='closed-perimeter','missing original perimeter')
        additions,fproof=fence(boundary,tile,world,last['id'],origin);world.update(additions)
    # all static geometry and provenance exported; every collider owns an index span
    verts=[];indices=[];draws=[]
    for k,item in sorted(world.items()):
        vv,ff=surface(item['solid']); offset=len(verts); first=len(indices)
        verts.extend([[p[i]-origin[i]*DEN for i in range(3)] for p in vv])
        indices.extend(offset+j for tri in ff for j in tri)
        draws.append({'key':k,'material':item['material'],'first_index':first,'index_count':len(ff)*3})
    tread,old,wing=[wp[n][0] for n in ('frontage-tread','host-hall','annex-work-room')]
    stop=[origin[0]*DEN+85*DEN,origin[2]*DEN]
    routes={'public_side_approach':route(world,tread,stop,sill),'front_to_old_hall':route(world,tread,old,sill),
            'old_hall_to_annex':route(world,old,wing,sill)}
    expected={'continue':(True,True),'freeze-annex':(True,False),'retire':(False,True)}[policy]
    require(routes['public_side_approach']['clear'] and all(r['floor_continuous_across_width'] for r in routes.values()),'no continuous supported approach')
    require((routes['front_to_old_hall']['clear'],routes['old_hall_to_annex']['clear'])==expected,'wrong access for state')
    role=lambda r:[world[k]['solid']['role'] for k in routes[r]['blocked_by']]
    require(policy!='retire' or role('front_to_old_hall')==['closure-shut-forecourt-gate'],'closed gate did not own blockage')
    require(policy!='freeze-annex' or role('old_hall_to_annex')==['stage-one-rear-wall'],'old rear closure did not own blockage')
    return {'schema':'STRATA_ELG1_EXACT_EAST_WORKSHOP','region':[0,0],'context':CONTEXT,'parcel':HOST,'street':v['street_id'],
            'policy':policy,'event':last['id'],'kind':last['kind'],'clock':last['clock'],'ed1_commit':ED1,
            'ed1_sha256':LEDGERS[policy],'archive_sha256':ARCH,'assignment_sha256':ASSIGN,'tile_sha256':tile.sha,
            'source_phase_sha256':PH,'source_set_sha256':last['solid_set_sha256'],'source_rows':doc['source'][HOST],
            'source_event_trigger':last['trigger'],'source_capacity_delta':0,'unmodified_neighbor_terminal':doc['terminal_by_parcel'][HOUSE],
            'source_use':'workshop','modeled_use':last['modeled_use'],'original_boundary_xz_cm':boundary,
            'bearing_checks':bearings,'fence':fproof,'world_solids':world,'route_witness':routes,
            'mesh':{'axes':'XYZ, Y up','origin_xyz_cm':origin,'unit':'local cm numerator / 1000000','denominator':DEN,
                    'position_i64':verts,'indices':indices,'owned_index_spans':draws},
            'scope':'Explicit noncanonical alternative on a single DEV lot. Routes are continuous 60x175 cm walking-box tests including full-width foot support, not A07/GPU, traversability of the district, conservation advice, material strength, an active gate, or proof of historical closure.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=Path);p.add_argument('assignments',type=Path)
    p.add_argument('--policy',required=True,choices=END)
    a=p.parse_args();print(canonical(build(*load(a.archive.read_bytes(),a.assignments.read_bytes()),a.policy)).decode())

if __name__=='__main__':main()
