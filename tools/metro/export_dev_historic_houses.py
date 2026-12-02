"""Functional floor stacks from exact original AGC3 shell apertures and causal housing lots."""
import argparse
import hashlib
import io
import math
import zipfile
from fractions import Fraction
from pathlib import Path

from export_dev_causal_block import open_cluster
from export_dev_exteriors import canonical, digest
from export_dev_heavy_ensemble import open_ensemble, DEN
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import Tile

SOURCE="1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17"
ASSIGN="941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
ROSTER=("08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3",
 "b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f",
 "736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641")
POLICY={
 "edition_assignment":"none; simulation phases have no authenticated civil calendar or climate zone",
 "1962":{"publication":"https://rusneb.ru/catalog/000199_000009_008316132/",
 "issuer_text":"https://meganorm.ru/Data2/1/4293800/4293800719.htm",
 "selected":{"1.21":"direct daylight to living rooms and kitchens",
 "2.9":"kitchen >=60000cm2 and width >=160cm",
 "2.14":"entry width >=120cm straight or >=130cm with turn",
 "1.35 table3":"105cm minimum common flight width for 3–5 storeys; max rise : run 1:1.75",
 "1.37":"common landing >=120cm"}},
 "1971":{"publication":"https://rusneb.ru/catalog/000199_000009_008316368/",
 "issuer_text":"https://meganorm.ru/Data2/1/4293823/4293823188.htm",
 "selected":{"3.12":"direct daylight to living rooms and kitchens",
 "3.39":"ordinary kitchen >=70000cm2; narrow exceptions not assumed",
 "3.42–3.44":"wet entry from circulation; door opening outward; avoid wet stacking over kitchens/living",
 "3.49–3.51":"clear entry >=140cm; living access >=110cm; auxiliary >=85cm",
 "5.13 table12":"105cm minimum common flight width; max rise : run 1:1.75 for three or more storeys"}},
 "not_certified":["overall dwelling area schedule","formal daylight ratio/obstruction","balconies and climate ventilation",
 "whole-building fire/egress compliance","mechanical equipment and foundation loads"],
 "height_note":"Preserved 6fed 8-storey +20.75m has no lift; flag for review under applicable II-Л.1-71* §4.16 edition, not retroactively date or replace it.",
}
BODY=29
HEAD=205

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def ov(a,b):
    return all(a[i]<b[i+3] and b[i]<a[i+3] for i in range(3))

def model(site,source,tile):
    d=source["decision"]
    require(d['purpose']=='housing' and d['street_id']==site['street_id'] and d['source_nature_sha256']==tile.sha
            and d['source_epoch']==site['parcel_birth_epoch'], 'foreign source housing or era')
    base=source['raw_development_collision_solids']
    slab=next(s for s in base if s['role']=='base-slab')
    raw0,raw1,raw2,raw3=slab['corners_xz_numerator_cm']
    origin=tuple(Fraction(c,DEN) for c in raw0)
    a=[Fraction(v-u,DEN) for u,v in zip(raw0,raw1)]
    b=[Fraction(v-u,DEN) for u,v in zip(raw0,raw3)]
    axis=next(i for i,v in enumerate(a) if v)
    require(a[1-axis]==0 and b[axis]==0 and b[1-axis]!=0 and
            raw2==tuple(x+y-z for x,y,z in zip(raw1,raw3,raw0)),'unsupported angled/non-rectangular shell')
    W,D=int(abs(a[axis])),int(abs(b[1-axis]))
    U,V=(1 if a[axis]>0 else -1),(1 if b[1-axis]>0 else -1)
    H,L=d['sill_cm'],d['levels']
    require(1160<=W<=1650 and 740<=D<=1050 and 3<=L<=5,'shell incompatible with supported floor family')
    def xyz(u,v,y):
        p=list(origin)
        p[axis]+=u*U
        p[1-axis]+=v*V
        return (*p,y)
    def inverse(p):
        return ((p[axis]-origin[axis])*U,(p[1-axis]-origin[1-axis])*V)
    def encode(p):
        return [int(Fraction(p[0])*DEN),int(Fraction(p[1])*DEN),p[2]]
    def inherited_box(s):
        uv=[inverse([Fraction(c,s['xz_denominator']) for c in p]) for p in s['corners_xz_numerator_cm']]
        u,v=zip(*uv)
        y,Y=s['y_range_cm']
        return (min(u),min(v),y,max(u),max(v),Y)
    old=[inherited_box(s) for s in base if s['role']!='interior-deck-no-stairs']
    inherited_decks=[s for s in base if s['role']=='interior-deck-no-stairs']
    require(len(inherited_decks)==L-1 and all(s['y_range_cm']==[H+k*280-10,H+k*280]
            for k,s in enumerate(inherited_decks,1)), 'unsupported inherited slabs')
    wall_records=[inherited_box(s) for s in base if s['role']=='wall']
    face_front=[q for q in wall_records if q[1]==0 and q[2]==H]
    # The window sill portions occupy the other facade gaps at foot height. Locate the native door, don't recreate it.
    intervals=sorted({(q[0],q[3]) for q in face_front})
    gaps=[(a1,b0) for (_,a1),(b0,_) in zip(intervals,intervals[1:]) if b0-a1>=94]
    require(len(gaps)==1 and gaps[0][0]+90<=gaps[0][1],'native entrance ambiguity')
    entry=round(sum(gaps[0])/2)
    require(all(not ov((entry-32,-10,H,entry+32,20,H+HEAD),q) for q in wall_records),
            'native front door retains collision')
    # Dimensions decide the wet and bed program. No hand-coded floor plan per parcel.
    large=W>=1450
    deep=large and D>=900
    room_count=2
    mode='deep-two-room-with-pantry' if deep else ('broad-separated-wet-two-room' if large else 'compact-two-room')
    C=max(185,W//8)
    cl,cr=entry-C//2,entry+(C+1)//2
    hi=W-22; tail=D-22
    sx,sw,sm,se=39,151,163,275
    start,turn,end=196,452,576
    k0=735 if deep else 595
    require(k0+102<=tail and cl-10>=se+130 and hi-cr>=430 and start-72>=120,'plan/circulation too narrow')
    positions,triangles,solids,box_index=[],[],[],[]
    doors,all_routes,stairs,room_rows=[],[],[],[]
    def packet():
        return dict(positions_xzy_cm=[],triangles_with_material=[],raw_development_collision_solids=[])
    def prism(rect,y,Y,role,material,into=None):
        u,v,w,t=rect
        if not (u<w and v<t and y<Y):return
        box=(u,v,y,w,t,Y)
        pts=[xyz(i,j,0)[:2] for i,j in ((u,v),(w,v),(w,t),(u,t))]
        if into is None:
            require(not any(ov(box,q) for q in old),'new component overlaps inherited shell: '+role)
            require(not any(ov(box,q) for q,_ in box_index),'new component overlaps design: '+role)
            box_index.append((box,role))
            ps,fs,ss=positions,triangles,solids
        else:
            ps,fs,ss=(into[k] for k in ('positions_xzy_cm','triangles_with_material','raw_development_collision_solids'))
        i=len(ps)
        ps.extend([tuple([round(x),round(z),level]) for level in (y,Y) for x,z in pts])
        for a,b,c,d in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            fs.extend(((i+a,i+b,i+c,material),(i+a,i+c,i+d,material)))
        ss.append(dict(kind='extruded-quad-xzy',role=role,corners_xz_numerator_cm=[
            (int(x*DEN),int(z*DEN)) for x,z in pts],xz_denominator=DEN,y_range_cm=[y,Y]))
        return box
    def pwall(rect,y,Y,role='demountable-partition'):
        prism(rect,y,Y,role,'pale-weathered-concrete')
    def leaf(label,door_axis,fixed,lo,hi,y,inward,mat):
        width=hi-lo
        require(width>=90,'door clear opening <90cm')
        closed,opened=packet(),packet()
        def orient(a,b,c,d):
            return ((a,b,c,d) if door_axis==0 else (b,a,d,c))
        jamb=lo+3
        open_a,open_b=sorted((fixed,fixed+inward*(width-6)))
        a=prism(orient(fixed-2,jamb,fixed+2,hi-3),y,y+204,'door-leaf',mat,closed)
        b=prism(orient(open_a,lo+1,open_b,lo+5),y,y+204,'door-leaf',mat,opened)
        door_id=digest(b'STRATA/a05-historic-house-door/v1',{'source':d['decision_id'],'name':label})
        doors.append(dict(name=label,door_id=door_id,clear_opening_cm=[width,212],
                           open_direction_local=inward,default_state='open',
                           fixed_states_only=True,material=mat,state_payloads={'open':opened,'closed':closed},
                           interaction_anchor_xzy_numerator_cm=encode(xyz(*(
                               (fixed-inward*42,(lo+hi)//2) if door_axis==0 else ((lo+hi)//2,fixed-inward*42)),y)),
                           swept_box_xzy_local_cm=orient(min(open_a,fixed-2),lo-1,max(open_b,fixed+2),hi)))
        return a,b
    def partition(axis,near,far,start,stop,entries,y,top):
        def wall(a,b,z):
            r=(near,a,far,b) if axis==0 else (a,near,b,far)
            pwall(r,z,top)
        cursor=start
        for lo,hi,key,sign in entries:
            require(cursor<lo<hi<stop,'door no jamb on partition')
            wall(cursor,lo,y)
            wall(lo,hi,y+212)
            leaf(key,axis,(near+far)//2,lo,hi,y,sign,'aged-painted-timber')
            cursor=hi
        wall(cursor,stop,y)
    def apwin(room,floor,y,r,face):
        u,v,w,t=r
        along=(u,w) if face in ('front','rear') else (v,t)
        records=[]
        for q in wall_records:
            if q[2]!=y or q[5]!=y+85: continue
            if face=='front' and q[1]==0 or face=='rear' and q[4]>=D or face=='right' and q[3]>=W:
                k=0 if face in ('front','rear') else 1
                lo,hi=q[k],q[k+3]
                if along[0]+5<=lo and hi<=along[1]-5 and hi-lo>=60:
                    records.append((lo,hi))
        require(records,f'no actual facade daylight {room} floor {floor} {face}')
        return [{"face":face,"actual_sill_record_u_or_v_cm":[str(a),str(b)],"sill_y_cm":y+85} for a,b in records]
    # Use exact original deck edges. Preserve its outer contacts; delete only colliders that originally sealed the core.
    for k,s in enumerate(inherited_decks,1):
        lu,lv,lz,ru,rv,uz=inherited_box(s)
        ku,kv,KU,KV=sx,start,se,end
        require(lu<ku<KU<ru and lv<kv<KV<rv,'stack hole exceeds retained slab')
        for rect in ((lu,lv,ru,kv),(lu,KV,ru,rv),(lu,kv,ku,KV),(KU,kv,ru,KV)):
            prism(rect,lz,uz,'bearing-deck-with-framed-core','poured-concrete')
    # Independent supported twin-flight center spine; exact ground contact and all slab openings.
    prism((sw,start,sm,turn),H,H+L*280-10,'stair-core-bearing-spine','stained-concrete')
    # Extant pier loads remain unchanged; stairs are modeled bearing onto the original full ground slab.
    for k in range(L-1):
        y=H+k*280
        stair=[((sx+sw)//2,start-35,y,'stair-start')]
        for i in range(8):
            f=start+i*32
            top=y+(i+1)*280//16
            prism((sx,f,sw,f+32),max(y,top-22),top,'stair-flight-supported-tread','stained-concrete')
            stair.append(((sx+sw)//2,f+16,top,'stair-tread-a'))
        prism((sx,turn,se,end),y+118,y+140,'stair-midlanding-supported','stained-concrete')
        stair.extend([((sx+sw)//2,turn+46,y+140,'stair-midlanding'),
                      ((sm+se)//2,turn+46,y+140,'stair-midlanding')])
        for i in range(8):
            f=turn-(i+1)*32
            top=y+(i+9)*280//16
            prism((sm,f,se,f+32),max(y,top-22),top,'stair-flight-supported-tread','stained-concrete')
            stair.append(((sm+se)//2,f+16,top,'stair-tread-b'))
        stair.append(((sm+se)//2,start-35,y+280,'upper-common-landing'))
        stairs.append(stair)

    door_lo,door_hi=math.ceil(gaps[0][0])+4,math.floor(gaps[0][1])-4
    # Keep one human-scaled active timber leaf and an intentionally modeled fixed side segment.
    leaf_lo,leaf_hi=entry-54,entry+54
    require(door_lo<leaf_lo<leaf_hi<door_hi,'cannot fit actual building entrance')
    pwall((door_lo,3,leaf_lo,16),H,H+218,'external-door-fixed-reveal')
    pwall((leaf_hi,3,door_hi,16),H,H+218,'external-door-fixed-reveal')
    leaf('entry-building',1,10,leaf_lo,leaf_hi,H,-1,'weathered-entrance-timber')
    # The source road and ingress are exact authored alignment. Design a limited dry stoop,
    # leaving city up to the exact road centerline unbuilt and verifying natural samples.
    road_u,road_v=inverse(site['road_attachment_xz_cm'])
    require(abs(road_u-entry)<5 and -1500<=road_v<=-550,'unaligned road approach')
    steps=max(1,(d['access']['sill_above_entrance_cm']+15)//16)
    approach=[]
    for i in range(steps):
        v=-38*(steps-i)
        area=[xyz(u,w,0)[:2] for u,w in ((entry-48,v),(entry+48,v),(entry+48,v+38),(entry-48,v+38))]
        low,high,wet,_=support(tile,area)
        top=H-(steps-1-i)*16
        require(not wet and low<top and high<=top+1,'stoop leaves certified dry supporting grade')
        prism((entry-48,v,entry+48,v+38),math.floor(low)-4,top,'entry-bearing-stoop','poured-concrete')
        approach.append((entry,v+19,top,'stoop-tread'))
    ground=[]
    for i in range(21):
        v=round(road_v+(-38*steps-road_v)*i/20)
        X,Z,_=xyz(entry,v,0)
        h,wet=tile.ground(round(X),round(Z))
        require(not wet and (not ground or abs(ground[-1][2]-h)<=10),'wet or steep observed source approach')
        ground.append((entry,v,h,'natural-street-approach'))
    require(0<=approach[0][2]-ground[-1][2]<=19,'source approach misses first tread')

    mid=round(D*.48)
    end_rooms=[('living',22,mid,'front'),('bedroom',mid+10,tail,'rear')]
    for k in range(L):
        y=H+k*280
        ceil=y+270
        tag=f'{k:02d}-'
        # This is the common vestibule and floor landing. The same source opening
        # and component arrangement define all upper apartment entrance positions.
        room_rows.append(dict(id=tag+'vestibule',use='common-vestibule',floor=k,
                              area_cm2=(cr-25)*120,clear_depth_cm=120))
        room_rows.append(dict(id=tag+'unit-entry',use='apartment-entrance-hall',floor=k,
                              area_cm2=(cr-cl)*(tail-164),clear_width_cm=cr-cl))
        partition(1,148,158,cl,cr,[(entry-49,entry+49,tag+'unit-entry',1)],y,ceil)
        west_doors=[(276,372,tag+'wet-room',1)]
        if large:
            west_doors.append((424,516,tag+'wc',1))
        if deep:
            west_doors.append((608,704,tag+'pantry',-1))
        kdoor=(k0+tail)//2
        west_doors.append((kdoor-46,kdoor+46,tag+'kitchen',-1))
        partition(0,cl-10,cl,158,tail,west_doors,y,ceil)
        rights=[((p+q)//2-46,(p+q)//2+46,tag+key,1) for key,p,q,_ in end_rooms]
        partition(0,cr,cr+10,22,tail,rights,y,ceil)
        # Keep the common vestibule separate from the heating/utility niche;
        # no new opening or cut to any inherited facade or pier.
        pwall((275,190,285,k0),y,ceil,'demountable-core-enclosure')
        pwall((285,190,cl-10,200),y,ceil)
        pwall((285,585,cl-10,595),y,ceil)
        if deep:
            pwall((285,k0-10,cl-10,k0),y,ceil)
            room_rows.append(dict(id=tag+'pantry',use='dry-service-storage',floor=k,
                                  area_cm2=(cl-10-285)*(k0-605)))
            prism((299,606,344,704),y,y+125,'dry-service-shelving','aged-painted-timber')
        if large:
            pwall((285,395,cl-10,405),y,ceil)
        # West of the stair side remains a limited service chase, not an apartment.
        pwall((21,k0-10,275,k0),y,ceil)
        kitchen=(22,k0,cl-10,tail)
        ku,kv,kw,kt=kitchen
        require((kw-ku)*(kt-kv)>=70000 and kt-kv>=150 and kw-ku>=160,'ordinary kitchen fit failure')
        room_rows.append(dict(id=tag+'kitchen',use='kitchen',floor=k,
            area_cm2=(kw-ku)*(kt-kv),fixture='sink + worktop + modeled stove allocation',
            wet_stack='west-riser',daylight=apwin('kitchen',k,y,kitchen,'rear')))
        prism((ku+12,kv+6,ku+216,kv+58),y,y+90,'sink-worktop-and-stove-run','matte-enamel-fixture')
        wet_room=(285,200,cl-10,395 if large else 585)
        wet_names=[('wet-room',wet_room,324)]
        if large:
            wet_names.append(('wc',(285,405,cl-10,585),470))
        for rid,(u,v,w,t),_ in wet_names:
            room_rows.append(dict(id=tag+rid,use='bath-or-combined-wet-room' if rid=='wet-room' else 'separate-wc',
                                  floor=k,area_cm2=(w-u)*(t-v),wet_stack='west-riser'))
            prism((u+10,v+15,u+63,v+95),y,y+82,'bath-basin-or-wc-fixture','matte-enamel-fixture')
        for n,(rid,p,q,face) in enumerate(end_rooms):
            if n:
                pwall((cr+10,p-10,hi,p),y,ceil)
            r=(cr+10,p,hi,q)
            room_rows.append(dict(id=tag+rid,use='living' if n==0 else 'bedroom',floor=k,
                             area_cm2=(hi-cr-10)*(q-p),daylight=apwin(rid,k,y,r,face)))
            prism((hi-70,p+32,hi-12,min(p+218,q-10)),y,y+45,
                  'castoff-bench' if n==0 else 'bed-platform','aged-painted-timber')
        # End-to-end per-floor geometry route: each room has literal doorway crossings.
        lobby=(entry,76,y,'common-vestibule')
        lane=cr-35
        corridors=[(entry,194,y,'unit-hall'),(lane,194,y,'unit-hall')]
        routes={}
        for lo,hi_,name,sign in rights:
            v=(lo+hi_)//2
            routes[name]=[lobby,*corridors,(lane,v,y,'unit-hall'),(cr+76,v,y,'room-entry')]
        for v,(lo,hi_,name,sign) in zip(((324,470,656,kdoor) if deep else (324,470,kdoor)) if large else (324,kdoor),west_doors):
            routes[name]=[lobby,*corridors,(lane,v,y,'unit-hall'),(cl-75,v,y,'room-entry')]
        all_routes.append(routes)

    # Audit every proposed leaf pose against retained and new physical solids.
    # Compact loose bounds use rational source coordinates. Proof is fixed-state geometry only.
    states={}
    for door in doors:
        states[door['name']]=poses={name:inherited_box(payload['raw_development_collision_solids'][0])
                for name,payload in door['state_payloads'].items()}
        for pose in poses.values():
            require(not any(ov(pose,q) for q in old) and not any(ov(pose,q) for q,_ in box_index),
                    'door pose collides with frame or structural geometry: '+door['name'])
    static=old+[q for q,_ in box_index]
    obstacles=static+[q['open'] for q in states.values()]
    def point_has_support(u,v,y):
        return any(q[0]<=u<=q[3] and q[1]<=v<=q[4] and y==q[5] for q in static)
    def path_supported(path):
        require(all(tag=='natural-street-approach' or point_has_support(u,v,y)
                    for u,v,y,tag in path),'unsupported walking waypoint')
    ground_route=ground+approach+[(entry,32,H,'front-door'),(entry,76,H,'common-vestibule')]
    # Deterministic clearance profile. Floor and supported risers under feet are not treated as blockers.
    for path in [ground_route]+[path for routes in all_routes for path in routes.values()]:
        path_supported(path)
        for (u,v,y,tag),(a,b,e,tag2) in zip(path,path[1:]):
            Y=max(y,e)
            sweep=(min(u,a)-BODY,min(v,b)-BODY,Y,max(u,a)+BODY,max(v,b)+BODY,Y+HEAD)
            require(not any(ov(sweep,q) and not (q[5]-Y<=18 and
                    any(q==r and role=='entry-bearing-stoop' for r,role in box_index))
                    for q in obstacles),f'route blocked {tag}/{tag2} {u},{v}->{a},{b},{Y} {[q for q in obstacles if ov(sweep,q)][:5]}')
    for k,stair in enumerate(stairs):
        y=H+k*280
        common=(entry,76,y,'common-vestibule')
        next_common=(entry,76,y+280,'common-vestibule')
        path=[common,(stair[0][0],76,y,'common-landing'),*stair,
              (stair[-1][0],76,y+280,'common-landing'),next_common]
        for (u,v,y,tag),(a,b,e,tag2) in zip(path,path[1:]):
            require(abs(y-e)<=18,'stairs exceed rise gate')
            Y=max(y,e)
            sweep=(min(u,a)-BODY,min(v,b)-BODY,Y,max(u,a)+BODY,max(v,b)+BODY,Y+HEAD)
            require(not any(ov(sweep,q) and not (q[5]-Y<=18 and
                    any(q==r and role.startswith('stair-flight') for r,role in box_index))
                    for q in obstacles), f'physical stair sweep blocked {tag}/{tag2} {u},{v}->{a},{b},{Y} {[q for q in obstacles if ov(sweep,q)][:5]}')
        stairs[k]=path
    def blocked_on(path,closed):
        for (u,v,y,_),(a,b,e,_) in zip(path,path[1:]):
            Y=max(y,e)
            if ov((min(u,a)-BODY,min(v,b)-BODY,Y,max(u,a)+BODY,max(v,b)+BODY,Y+HEAD),closed):
                return True
        return False
    witnesses={}
    require(blocked_on(ground_route,states['entry-building']['closed']),'closed front entrance did not block')
    witnesses['entry-building']='street_route'
    for k,routes in enumerate(all_routes):
        unit_id=f'{k:02d}-unit-entry'
        require(all(blocked_on(path,states[unit_id]['closed']) for path in routes.values()),
                'closed apartment entry did not block')
        witnesses[unit_id]=f'floor {k} apartment entry'
        for key,path in routes.items():
            require(blocked_on(path,states[key]['closed']),'closed room door did not block')
            witnesses[key]='apartment_routes'
    require(set(witnesses)==set(states),'unexplained door leaf/glass pose')
    def coords(path):
        return [encode(xyz(u,v,y))+[label] for u,v,y,label in path]
    return dict(base_raw_sha256=sha(canonical(source)),base_decision_id=d['decision_id'],
       parcel_id=site['parcel_id'],assignment_id=d['assignment_id'],source_epoch=d['source_epoch'],
       source_nature_sha256=d['source_nature_sha256'],source_street_id=site['street_id'],
       supported_pier_scope='inherited source piers/outer shell unchanged; no basement generated or excluded by pier use alone',
       load_bearing_scope={'inherited':'outer panel/pier contacts retained; original engineering classification unspecified',
         'modeled':['detail matching original slab outer contacts','stair-core-bearing-spine','stair flights and midlanding contact'],
         'other':'room boundary walls are non-bearing partitions; no approval of real structural loads'},
       mode=mode,floors=L,source_width_depth_cm=[W,D],room_count_per_unit=room_count,
       removed_collider_record_sha256=[sha(canonical(s)) for s in inherited_decks],
       source_visual_deck_replacement='source exterior mesh had no intermediate decks; retained byte-for-byte',
       source_entry_actual_width_cm=str(gaps[0][1]-gaps[0][0]),
       stair_profile={'min_width_cm':112,'tread_cm':32,'rise_cm':[17,18],'common_landing_min_cm':120},
       coordinate_denominator_xz=DEN,room_program=room_rows,doors=doors,closed_door_geometric_witnesses=witnesses,
       positions_xzy_cm=positions,triangles_with_material=triangles,raw_development_collision_solids=solids,
       street_route=coords(ground_route),stair_paths=[coords(s) for s in stairs],
       apartment_routes=[{name:coords(value) for name,value in routes.items()} for routes in all_routes],
       proven_scope='deterministic geometry only; no runtime, date attribution, or certificate',
       vertical_wet_core='same local stack geometry on every floor; no wet over living or kitchen',
       runtime_admitted=False)

def build(raw,tsv,index):
    require(sha(raw)==SOURCE and sha(tsv)==ASSIGN,'unrecognized native housing source')
    _,_,_,loader=open_ensemble(raw,tsv,index)
    _,_,sites=open_cluster(raw,tsv)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        tile=Tile(z.read('-1_0/nature.bin'),z.read('-1_0/metro.tsv').decode().splitlines()[0].split('\t'))
    packets=[]
    for parcel in ROSTER:
        base,kind=loader(parcel)
        require(kind=='longitudinal-panel-with-open-rear','not an eligible shell')
        packets.append(model(sites[parcel],base,tile))
    out=dict(schema='STRATA_A05_DEV_HISTORIC_HOUSES_V1',source_raw_sha256=SOURCE,
         source_assignments_sha256=ASSIGN,source_cohort_index_sha256=sha(index),
         norms=POLICY,native_lots_scoped=len(ROSTER),houses=packets,
         coverage='only three eligible source shells; no wildcard runtime admission',
         preserved='AGC4 and HCL1 remain independent; no existing source packet changed')
    out['content_sha256']=digest(b'STRATA/a05-historic-houses/v1',out)
    return out

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','cohort_index'):
        parser.add_argument(name,type=Path)
    p=parser.parse_args()
    abs_data=[getattr(p,k).read_bytes() for k in ('archive','assignments','cohort_index')]
    print(canonical(build(*abs_data)).decode())
