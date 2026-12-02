"""An actual east-land 5-storey three-dwelling sectional demonstrator, no parcel merger."""
import argparse
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path

from audit_lot_assignments import verify
from export_dev_exteriors import BytesTable, canonical, digest
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import Tile,coords

ARCHIVE='1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17'
EAST='4a1ef459d24114a1ae978749cd6420fe80889df8ea2c9b84ecda934f02f399a2'
PRIMARY='0621eecca3539970fa2558ff41cd2dbe83a0ce10a4da4a86444ea5148b6aadc2'
ADJACENT='5d984d6bb547e90212f9960cf91243bdb79c70ce81bd87e18ed40b592733be45'
L=5
STEP=270
SLAB=20
BODY=27
HEAD=205

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def hit(a,b):
    return all(a[i]<b[i+3] and b[i]<a[i+3] for i in range(3))

def local_site(row):
    return list(map(coords,row[7].split(';')))

def standalone_inputs(tile,row,event,neighbor,neighbor_event,street,other_street,all_lots):
    basis=local_site(row)
    x,z=basis[0]
    def p(u,v):return (x+v,z-u)
    require(basis==[p(0,0),p(1800,0),p(1800,1500),p(0,1500)],'unsupported rotated or insufficient frame')
    for r,e,s in ((row,event,street),(neighbor,neighbor_event,other_street)):
        require(r[3]==s[2]==e[3] and r[2]==e[2] and r[5]==e[7]=='housing' and
                int(r[4])==int(e[6])==3 and int(r[6])==int(e[11])==108 and int(e[10])<int(e[9]),
                'missing exact native demand through authored assignment')
        rd,entry=map(coords,r[8].split(';'))
        a,b=map(coords,s[5].split(';'))
        require(a[0]==b[0]==rd[0] and min(a[1],b[1])<=rd[1]<=max(a[1],b[1]) and
                rd[0]+1000==entry[0] and rd[1]==entry[1] and int(s[4])==800,
                'authored approach not on its own actual street')
    np=local_site(neighbor)
    require(np==[p(2500,0),p(4300,0),p(4300,1500),p(2500,1500)]
            and set(street[5].split(';'))&set(other_street[5].split(';')),
            'not an adjacent same-frontage second candidate')
    def ground(u,v,U,V):
        return support(tile,[p(u,v),p(U,v),p(U,V),p(u,V)])
    l,h,wet,_=ground(0,0,1800,1500)
    require(not wet and h-l<=60,'section lot not sufficiently dry or level')
    nl,nh,nw,_=support(tile,np)
    gl,gh,gw,_=ground(1800,0,2500,1500)
    require(not nw and not gw,'wet adjacent alternative or unallocated strip')
    # The intervening 7m strip was never allocated as a joint building site.
    gx=[p(u,v)[0] for u,v in ((1800,0),(2500,1500))]
    gz=[p(u,v)[1] for u,v in ((1800,0),(2500,1500))]
    for other in all_lots:
        P=local_site(other)
        X,Z=zip(*P)
        require(not (min(gx)<max(X) and min(X)<max(gx) and min(gz)<max(Z) and min(Z)<max(gz)),
                'unallocated strip intersects another source lot model')

    return p,dict(parcel_id=neighbor[2],assignment_id=neighbor_event[1],
        grade_min_max_cm=[str(nl),str(nh)],strip_grade_min_max_cm=[str(gl),str(gh)],
        strip_gap_cm=700,status='BLOCKED_NO_SOURCE_BOUND_PARENT_OR_JOINT_ALLOCATION',
        selected_for_construction=False)

def section_geometry(tile,p,event,all_lots,*,section_id,opposite_hinge=False,sill=None,adjacency=None):
    def ground(u,v,U,V):
        return support(tile,[p(u,v),p(U,v),p(U,V),p(u,V)])
    body=(50,100,1750,1400)
    lo,hi,wet,_=ground(*body)
    require(not wet and hi-lo<=155,'wet or oversized selected bearing pad relief')
    slab_y=math.ceil(hi)+26 if sill is None else sill
    require(slab_y-SLAB>=hi and slab_y-lo<=195,'unbacked common slab elevation or excessive pier reach')
    solids=[]; boxes=[]; faces=[]; points=[]; windows=[]; rooms=[]; routes=[]; leafs=[]
    def xyz(u,v,y):
        x,z=p(u,v)
        return [x,z,y]
    def mesh(rect,y,Y,role,material,into=None):
        u,v,w,t=rect
        if not (u<w and v<t and y<Y):return
        q=(u,v,y,w,t,Y)
        if into is None:
            require(not any(hit(q,a) for a,_ in boxes),f'overlapping section solid: {role} {q} {[k for k in boxes if hit(q,k[0])][:1]}')
            ss,pp,ff=solids,points,faces
            boxes.append((q,role))
        else:
            ss,pp,ff=(into[k] for k in ('raw_development_collision_solids','positions_xzy_cm','triangles_with_material'))
        fs=[p(i,j) for i,j in ((u,v),(w,v),(w,t),(u,t))]
        n=len(pp)
        pp.extend([(*a,k) for k in (y,Y) for a in fs])
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            ff.extend(((n+a,n+b,n+c,material),(n+a,n+c,n+d,material)))
        ss.append(dict(kind='extruded-quad-xzy',role=role,corners_xz_numerator_cm=fs,
                       xz_denominator=1,y_range_cm=[y,Y]))
        return q
    def add(rect,y,Y,role='nonbearing-partition',material='single-section-grey-concrete'):
        return mesh(rect,y,Y,role,material)
    def empty():
        return dict(raw_development_collision_solids=[],positions_xzy_cm=[],triangles_with_material=[])
    def door(axis,fixed,a,b,y,label,sign,outer=False):
        shade='section-weathered-entrance-leaf' if outer else 'section-paint-chipped-timber'
        def rect(p,q,r,t):return (p,q,r,t) if axis=='v' else (q,p,t,r)
        lo,hi=sorted((fixed,fixed+sign*(b-a-10)))
        A,B=empty(),empty()
        c=mesh(rect(a+4,fixed-2,b-4,fixed+2),y,y+205,'door-leaf',shade,A)
        hinge_span=(b-8,b-4) if outer and opposite_hinge else (a+4,a+8)
        o=mesh(rect(hinge_span[0],lo,hinge_span[1],hi),y,y+205,'door-leaf',shade,B)
        leafs.append((c,o,dict(name=label,door_id=digest(b'STRATA/a05-single-section-door/v1',{'source':event[1],'section':section_id,'name':label}),
            state_payloads={'closed':A,'open':B},default='open',fixed_only=True)))
    def cutwall(axis,j,J,start,end,y,Y,openings,role='nonbearing-partition'):
        last=start
        for a,b,lo,hi,label,sign in openings:
            require(last<=a<b<=end,'opening outside authored panel span')
            rect=lambda m,n: (m,j,n,J) if axis=='v' else (j,m,J,n)
            add(rect(last,a),y,Y,role)
            add(rect(a,b),y,lo,role)
            add(rect(a,b),hi,Y,role+'-lintel')
            if '/window/' in label:
                windows.append(dict(id=label,y_cm=[lo,hi],clear_width_cm=b-a,wall_axis=axis,
                    reveal_world_xz=list(map(list,[p(a,j),p(b,J)]))))
            else:
                door(axis,(j+J)//2,a,b,y,label,sign,label=='exterior')
            last=b
        add(((last,j,end,J) if axis=='v' else (j,last,J,end)),y,Y,role)
    def partition(axis,j,start,end,y,Y,a,b,label,sign=1):
        cutwall(axis,j,j+10,start,end,y,Y,[(a,b,y,y+212,label,sign)])

    add(body,slab_y-SLAB,slab_y,'foundation-supported-ground-slab')
    for u in (95,580,875,1160,1645):
        for v in (160,690,1300):
            r=(u,v,u+58,v+58)
            a,b,w,_=ground(*r)
            require(not w and b<=slab_y-SLAB and slab_y-SLAB-a<=185,'source foundation pier is unsupported')
            add(r,math.floor(a)-5,slab_y-SLAB,'on-lot-ground-bearing-pier')

    # The 24cm stoop toe extends only into the audited natural verge, outside the actual street width and all other parcels.
    toe_v=-24 if sill is None else 0
    toe=tile.ground(*p(900,toe_v))[0]
    n=(slab_y-toe+16)//17
    require(1<=n<=4 and (100-toe_v)//n>=31,f'source road contact needs a new external works decision {n=} {slab_y=} {toe=}')
    street_path=[]
    for i in range(21):
        v=-595+(595+toe_v)*i//20
        Y,w=tile.ground(*p(900,v))
        require(not w and (not street_path or abs(Y-street_path[-1][2])<=8),'non-dry native street approach')
        street_path.append((900,v,Y,'native-street-verge'))
    for i in range(n):
        v=toe_v+(100-toe_v)*i//n; V=toe_v+(100-toe_v)*(i+1)//n
        a,b,w,_=ground(842,v,958,V)
        Y=toe+(slab_y-toe)*(i+1)//n
        from export_dev_exteriors import positive_overlap
        candidate=[p(842,v),p(958,v),p(958,V),p(842,V)]
        require(not w and b<=Y and all(other[2]==event[2] or not positive_overlap(candidate,local_site(other)) for other in all_lots),
                'landed stoop not over native grade or beyond source verge')
        add((842,v,958,V),math.floor(a)-4,Y,'audited-verge-stoop-tread')
        street_path.append((900,(v+V)//2,Y,'audited-verge-stoop-tread'))
    street_path.extend([(900,138,slab_y,'outer-entrance'),(900,174,slab_y,'front-common-landing')])

    # The 244×370cm stair well and fixed vertically aligned apartment wet cores
    # don't intersect. Upper slabs surround rather than seal the well.
    for f in range(1,L):
        y=slab_y+f*STEP
        for r in ((50,100,1750,250),(50,620,1750,1400),(50,250,680,620),(924,250,1750,620)):
            add(r,y-SLAB,y,'floor-plate-with-stair-opening')
    add(body,slab_y+L*STEP-SLAB,slab_y+L*STEP,'bearing-roof-deck')
    add((792,250,812,490),slab_y,slab_y+L*STEP-SLAB,'supported-core-bearing-spine')
    stairs=[]
    for f in range(L-1):
        y=slab_y+f*STEP
        path=[(900,174,y,'front-common-landing'),(736,174,y,'front-common-landing'),
              (736,228,y,'flight-a-start')]
        for i in range(7):
            v=250+240*i//7; V=250+240*(i+1)//7
            t=y+STEP*(i+1)//16
            add((680,v,792,V),max(y,t-20),t,'stair-supported-tread')
            path.append((736,(v+V)//2,t,'stair-flight-a'))
        mid=y+STEP//2
        add((680,490,924,620),mid-20,mid,'stair-supported-midlanding')
        path.extend([(736,544,mid,'same-midlanding'),(868,544,mid,'same-midlanding')])
        for i in range(7):
            V=490-240*i//7; v=490-240*(i+1)//7
            t=y+STEP*(i+9)//16
            add((812,v,924,V),max(y,t-20),t,'stair-supported-tread')
            path.append((868,(v+V)//2,t,'stair-flight-b'))
        path.extend([(868,228,y+STEP,'next-common-landing'),(868,174,y+STEP,'next-common-landing'),
                    (900,174,y+STEP,'next-common-landing')])
        stairs.append(path)

    units=[('A','one-room-left'),('B','one-room-right'),('C','two-bedroom-rear')]
    for f in range(L):
        y=slab_y+f*STEP; Y=y+STEP-SLAB
        mark=f'{f:02d}/'
        fo=[(110,260,y+88,y+218,mark+'window/A-kitchen',1),
            (370,560,y+88,y+218,mark+'window/A-living',1),
            (1220,1400,y+88,y+218,mark+'window/B-living',1),
            (1540,1700,y+88,y+218,mark+'window/B-kitchen',1)]
        if f==0:
            fo.insert(2,(842,958,y,y+215,'exterior',-1))
        else:
            fo.insert(2,(720,880,y+88,y+218,mark+'window/common-landing',1))
        backs=[(114,270,y+88,y+218,mark+'window/C-kitchen',1),(388,620,y+88,y+218,mark+'window/C-living',1),
               (1060,1255,y+88,y+218,mark+'window/C-bedroom-a',1),(1434,1690,y+88,y+218,mark+'window/C-bedroom-b',1)]
        cutwall('v',100,120,50,1750,y,Y,fo,'bearing-facade-front-panel')
        cutwall('v',1380,1400,50,1750,y,Y,backs,'bearing-facade-rear-panel')
        add((50,120,70,1380),y,Y,'bearing-end-panel')
        add((1730,120,1750,1380),y,Y,'bearing-end-panel')
        add((660,120,680,790),y,Y,'modeled-left-core-bearing-wall')
        add((1120,120,1140,790),y,Y,'modeled-right-core-bearing-wall')
        add((924,250,936,620),y,Y,'stair-side-guard-and-separation')
        add((680,620,924,632),y,y+110,'stair-rear-guard')
        foyer=(900,174,y,'common-front-landing')
        corridor=[foyer,(1015,174,y,'common-front-landing'),(1015,855,y,'common-rear-corridor')]
        floor_routes={}
        def room(unit,name,R,win=None):
            A,B,C,D=R
            rooms.append(dict(floor=f,unit=unit,use=name,clear_rect_uv_cm=R,area_cm2=(C-A)*(D-B),
                              daylight_opening_key=(mark+'window/'+unit+'-'+win if win else None)))
        def front(unit, mirror):
            def q(a):return 1800-a if mirror else a
            def rr(r):
                u,v,U,V=r
                return (q(U),v,q(u),V) if mirror else (u,v,U,V)
            def ad(r,tag='nonbearing-partition',high=Y,material='single-section-grey-concrete'):
                add(rr(r),y,high,tag,material)
            def opening(axis,j,start,end,a,b,label,sign=1):
                if mirror and axis=='v':
                    start,end,a,b=q(end),q(start),q(b),q(a)
                if mirror and axis=='u':
                    j=q(j+10)
                    sign=-sign
                partition(axis,j,start,end,y,Y,a,b,mark+unit+'/'+label,sign)
            opening('v',780,70,660,390,490,'unit-door',-1)
            opening('v',610,70,296,140,234,'bath-door',1)
            opening('v',610,306,660,390,484,'living-door',-1)
            opening('u',296,120,620,274,362,'kitchen-door',-1)
            ad((70,440,296,450))
            ad((70,638,114,742),'hall-coat-cupboard',y+158,'section-paint-chipped-timber')
            ad((80,134,286,183),'planned-kitchen-worktop',y+91,'section-matte-enamel')
            ad((80,452,140,558),'planned-basin-and-wc-zone',y+96,'section-matte-enamel')
            ad((550,135,638,330),'planned-sofa-sleeping-platform',y+44,'section-paint-chipped-timber')
            room(unit,'kitchen',rr((70,120,296,440)),'kitchen')
            room(unit,'living',rr((306,120,660,610)),'living')
            room(unit,'combined-bath',rr((70,450,296,610)))
            room(unit,'entrance-hall',rr((70,620,660,780)))
            join=[*corridor,(q(440),855,y,'common-rear-corridor'),(q(440),705,y,'unit-hall')]
            floor_routes[unit+'/living']=[*join,(q(437),700,y,'unit-hall'),(q(437),544,y,'living')]
            floor_routes[unit+'/bath']=[*join,(q(440),737 if mirror else 660,y,'unit-hall'),(q(187),737 if mirror else 660,y,'unit-hall'),(q(187),557,y,'combined-bath')]
            floor_routes[unit+'/kitchen']=[*floor_routes[unit+'/living'],(q(437),318,y,'living'),(q(241),318,y,'kitchen')]
        front('A',False); front('B',True)
        partition('v',930,70,1730,y,Y,844,956,mark+'C/unit-door',1)
        add((70,940,255,950),y,Y)
        partition('u',255,950,1100,y,Y,963,1055,mark+'C/bath-door',1)
        add((86,956,142,1060),y,y+92,'planned-basin-and-wc-zone','section-matte-enamel')
        add((70,1100,255,1110),y,Y)
        adj=((70,355,'kitchen',262,351),(365,970,'living',614,706),(980,1310,'bedroom-a',1102,1198),
             (1320,1730,'bedroom-b',1465,1560))
        cjoin=[*corridor,(900,855,y,'common-rear-corridor'),(900,1068,y,'unit-hall')]
        room('C','entrance-hall',(265,940,1730,1100))
        room('C','combined-bath',(70,950,255,1100))
        floor_routes['C/bath']=[*cjoin,(359,1068,y,'unit-hall'),(359,1010,y,'unit-hall'),(215,1010,y,'combined-bath')]
        for k,(A,B,use,a,b) in enumerate(adj):
            if k:
                add((A-10,1100,A,1380),y,Y)
            if k==0:
                cutwall('v',1100,1110,255,B,y,Y,[(a,b,y,y+212,mark+'C/kitchen-door',1)])
            else:
                partition('v',1100,A,B,y,Y,a,b,mark+'C/'+use+'-door',1)
            mid=(a+b)//2
            floor_routes['C/'+use]=[*cjoin,(mid,1068,y,'unit-hall'),(mid,1197,y,use)]
            room('C',use,(A,1110,B,1380),use)
            if use=='kitchen':
                add((85,1265,300,1330),y,y+95,'planned-kitchen-worktop','section-matte-enamel')
            else:
                add((B-86,1185,B-12,1378),y,y+46,
                    'planned-sofa' if use=='living' else 'planned-bed-platform','section-paint-chipped-timber')
        routes.append(floor_routes)

    stat=[q for q,_ in boxes]
    for c,o,d in leafs:
        require(not any(hit(c,q) or hit(o,q) for q in stat),'leaf collides with supported geometry: '+d['name'])
    obstacles=stat+[o for c,o,_ in leafs]
    gentle={q for q,role in boxes if role in ('audited-verge-stoop-tread','stair-supported-tread',
                      'stair-supported-midlanding','floor-plate-with-stair-opening')}
    def proof(path):
        for u,v,y,tag in path:
            require(tag=='native-street-verge' or any(a<=u<=U and b<=v<=V and Y==y for a,b,_,U,V,Y in stat),
                    'route lacks bearing surface: '+tag)
        for (u,v,y,j),(U,V,Y,J) in zip(path,path[1:]):
            h=max(y,Y)
            vec=(min(u,U)-BODY,min(v,V)-BODY,h,max(u,U)+BODY,max(v,V)+BODY,h+HEAD)
            require(abs(Y-y)<=17 and not any(hit(vec,q) and not (q in gentle and q[5]-h<=17) for q in obstacles),
                f'section passage blocked: {j} {u},{v} {J} {U},{V} {y},{Y} {[q for q in obstacles if hit(vec,q)][:4]}')
    for path in [street_path,*stairs,*[p for f in routes for p in f.values()]]:
        proof(path)
    def blocked(path,leaf):
        for (u,v,y,_),(U,V,Y,_) in zip(path,path[1:]):
            h=max(y,Y)
            v=(min(u,U)-BODY,min(v,V)-BODY,h,max(u,U)+BODY,max(v,V)+BODY,h+HEAD)
            if hit(v,leaf):
                return True
        return False
    closures={}
    for c,_,d in leafs:
        label=d['name']
        if label=='exterior':
            path=street_path
        else:
            floor,unit,key=label.split('/')
            room_key=key[:-5] if key.endswith('-door') else key
            if room_key=='unit':
                room_key='living'
            path=routes[int(floor)][unit+'/'+room_key]
        require(blocked(path,c),'closed route does not contact physical leaf: '+label)
        closures[label]='blocked-by-exact-closed-leaf'
    wins={w['id'] for w in windows}
    require(all(r['daylight_opening_key'] in wins for r in rooms if r['use'] in ('kitchen','living','bedroom-a','bedroom-b')),
            'unlit modeled occupancy')
    def wires(path):
        return [xyz(u,v,y)+[tag] for u,v,y,tag in path]
    return dict(schema='STRATA_A05_DEV_EXACT_EAST_SECTION_V1',parcel_id=event[2],assignment_id=event[1],
      epoch=int(event[6]),historical_calendar=None,street_id=event[3],source_section_id=section_id,source_terrain_sha256=tile.sha,
      planned_occupancy_scope='15 modeled units of 3 layouts; never interpreted as native population count or proven history',
      raw_added_capacity=int(event[11]),source_floorplate_cm=[1700,1300],vertical_pitch_cm=STEP,clear_soffit_cm=STEP-SLAB,
      actual_dry_grade_min_max_cm=[str(lo),str(hi)],floor_count=L,units_per_floor=units,wet_stack_aligned=True,
      stairs={'width_cm':112,'midlanding_cm':130,'nominal_step_height_cm':[16,17],'run_cm':[34,35]},
      door_closed_witnesses=closures,second_section=adjacency,
      room_records=rooms,actual_facade_openings=windows,doors=[r for _,_,r in leafs],
      positions_xzy_cm=points,triangles_with_material=faces,raw_development_collision_solids=solids,
      street_route=wires(street_path),vertical_routes=[wires(path) for path in stairs],
      apartment_routes=[{k:wires(v) for k,v in f.items()} for f in routes],
      proposed_geometry_only=True,runtime_admitted=False,existing_geometry_replaced=False)

def source(raw,assignments):
    require(sha(raw)==ARCHIVE and sha(assignments)==EAST,'unrecognized native east inputs')
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        tb=archive.read('0_0/metro.tsv')
        rows=[l.split('\t') for l in tb.decode().splitlines()]
        tile=Tile(archive.read('0_0/nature.bin'),rows[0])
    require(verify(BytesTable(tb),BytesTable(assignments))>0,'unverified east lot decisions')
    ss={r[2]:r for r in rows if r[0]=='S'}
    rr={r[2]:r for r in rows if r[0]=='L'}
    ee={r[2]:r for line in assignments.decode().splitlines()[1:] if (r:=line.split('\t'))}
    return tile,ss,rr,ee

def build(raw,assignments,reserve_bytes=None):
    tile,ss,rr,ee=source(raw,assignments)
    if reserve_bytes is not None:
        return two_sections(tile,ss,rr,ee,reserve_bytes)
    a,b=rr[PRIMARY],rr[ADJACENT]
    p,pair=standalone_inputs(tile,a,ee[PRIMARY],b,ee[ADJACENT],ss[a[3]],ss[b[3]],rr.values())
    out=section_geometry(tile,p,ee[PRIMARY],rr.values(),section_id='independent-east-section',adjacency=pair)
    out['content_sha256']=digest(b'STRATA/a05-eastern-section/v1',out)
    return out

RESERVE='d6d6d75896fdf016ba3468e3c12428f25fe709ddfaf66b8225da13efe78f0e83'
PARENT='3cb4a0f0e1bc12f1bb1b5ace61d90ca47f79601ac62f3825d53ab7e686e52e04'

def two_sections(tile,ss,rr,ee,body):
    require(sha(body)==RESERVE,'unrecognized exact City parent reserve')
    reserve=json.loads(body)
    require(reserve['input_archive_sha256']==ARCHIVE and reserve['assignments_sha256']==EAST
          and reserve['nature_tile_sha256']==tile.sha,'native terrain or assignment drift')
    selected=reserve['selected_parent']
    host=rr[selected['host_parcel_id']]
    event=ee[host[2]]
    require(selected['parent_reserve_id']==PARENT and not selected['merge_applied']
           and selected['capacity_reallocated']==0 and selected['host_assignment_id']==event[1]
           and int(event[6])==3 and int(event[11])==108 and int(event[10])<int(event[9]),
           'City planning atom does not bind intact historical intent')
    parent=selected['parent_pending_boundary_xz_cm']
    require(parent==[[56450,33500],[59950,33500],[59950,35000],[56450,35000]],
           'unexpected V1 parent bounds')
    for other in rr.values():
        if other[2]==host[2]:
            continue
        X,Z=zip(*local_site(other))
        require(not(56450<max(X) and min(X)<59950 and 33500<max(Z) and min(Z)<35000),
                'City alternative intersects occupied native lot authority')
    plans=[]
    slabs=[]
    routes=selected['two_native_frontage_ingress_witnesses']
    bearing=selected['two_buildable_section_envelopes']
    require(len(routes)==len(bearing)==2,'corrupt two-section parent')
    for index,(plot,route) in enumerate(zip(bearing,routes)):
        assert index in (0,1)
        px=56450+1750*index
        def p(u,v,xx=px):return (xx+u-25,33500+v)
        require(plot['pending_buildable_polygon_xz_cm']==[[px,33600],[px+1750,33600],[px+1750,35000],[px,35000]],
                'changed section envelope')
        road=ss[route['road_id']]
        a,b=map(coords,road[5].split(';'))
        x,z=route['road_attachment_xz_cm']
        require(route['plot_ingress_xz_cm']==list(p(900,0))
              and (x,z)==p(900,-1000) and a[1]==b[1]==z and min(a[0],b[0])<=x<=max(a[0],b[0])
              and int(road[4])==800,'street lineage or local approach mismatch')
        # Both separate substructures bear individually, at a common datum for
        # weather closure. The independent facility does not amplify population.
        lo,hi,wet,_=support(tile,[p(*q) for q in ((50,100),(1750,100),(1750,1400),(50,1400))])
        require(not wet and hi-lo<=155,'parent patch does not have bounded current-site dry bearing')
        slabs.append(math.ceil(hi)+26)
        plans.append((p,route))
    H=max(slabs)
    rooms=[]
    for i,(p,route) in enumerate(plans):
        original=list(event)
        original[3]=route['road_id']
        sec=section_geometry(tile,p,original,rr.values(),section_id=f'{PARENT}/{i}',
                             opposite_hinge=bool(i),sill=H)
        sec['actual_route_authority']=route
        sec['source_assignment_street_instead_of_portal']=event[3]
        rooms.append(sec)
    # A thin, *nonoccupied* covered expansion joint yields attached exterior
    # volume without punching a hole in two load-bearing end walls. Each
    # section keeps independent vertical and exterior escape routes.
    V0,V1=33600,34900
    y0,y1=H,H+L*STEP
    joint=[]
    verts=[]
    tris=[]
    def cap(x,z,X,Z,y,Y,role):
        poly=[(x,z),(X,z),(X,Z),(x,Z)]
        joint.append(dict(kind='extruded-quad-xzy',role=role,corners_xz_numerator_cm=poly,xz_denominator=1,y_range_cm=[y,Y]))
        off=len(verts)
        verts.extend([(*p,h) for h in (y,Y) for p in poly])
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            tris.extend([(off+a,off+b,off+c,'section-weather-seam'),(off+a,off+c,off+d,'section-weather-seam')])
    cap(58175,V0,58225,V0+16,y0,y1-20,'front-expansion-joint-weather-closure')
    cap(58175,V1-16,58225,V1,y0,y1-20,'rear-expansion-joint-weather-closure')
    cap(58175,V0,58225,V1,y1-20,y1,'roof-expansion-joint-weather-closure')
    cap(58175,V0,58225,V1,y0-20,y0,'nonbearing-joint-under-closure')
    out=dict(schema='STRATA_A05_DEV_TWO_SECTION_PARENT_V1',parent_reserve_raw_sha256=RESERVE,
             source_raw_sha256=ARCHIVE,source_native_east_assignment_sha256=EAST,
             parent_reserve_id=PARENT,original_parcel_id=host[2],original_assignment_id=event[1],
             original_assignment_raw_capacity=int(event[11]),site_phase_source_epoch=int(event[6]),
             historical_calendar=None,capacity_reallocated=0,proposed_not_applied=True,
             nominal_massed_envelope_cm=[3450,1300],roof_y_cm=y1,shared_sill_y_cm=H,
             section_count=len(rooms),modeled_apartments=30,sections=rooms,
             external_source_ingress_count=2,inhabitable_join=False,
             joint_geometry=dict(raw_development_collision_solids=joint,positions_xzy_cm=verts,triangles_with_material=tris),
             utility_clearance='BLOCKED_UNKNOWN_SUBSURFACE; no excavation proposals or existing site replaced',
             occupancy_asserted=False,runtime_admitted=False)
    out['content_sha256']=digest(b'STRATA/a05-two-section-parent/v1',out)
    return out

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('east_assignments',type=Path)
    p.add_argument('--parent-reserve',type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.east_assignments.read_bytes(),
                          a.parent_reserve.read_bytes() if a.parent_reserve else None)).decode())
