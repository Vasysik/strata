"""Source-bound two additional west residential layouts; does not alter prior houses."""
import argparse
import io
import zipfile
from pathlib import Path
from export_dev_historic_houses import (
    open_ensemble,open_cluster,model,Tile,canonical,sha,DEN,require,digest,SOURCE,ASSIGN)

SCOPE='STRATA_A05_DEV_WEST_NEW_HOUSES_V1'
CITY='e7c99a4c157fa290da0cb042b42a604fe4b0e24c'
INFO={
'43bd92c48531ac02e74cfc29d8e302aa25a114a3d18a5abfdf07facebc392e62':
('ee60700d90c92e1f0c3bd0a58203da5876e454c376f160c8909c2ba84b7ba4a1','33e7740cd54941ed9df1e1ef1e01581240a24fe7e122d9ececd1b01850fe083f',
 '894b4ef3876d73e7a7f9bec68a19c649a88416e5f893c591a5220d15df95b6df',1,12,3),
'69e4affc1e3686aba5d024f680795b27bf32b9a507d3d94cc279651b42d342bf':
('2056abee0129d85087ca5ee0b110bcd67219a17a0577b0f6bacf92b4c55dc4a8','916ef2445870c06d4cfdc514ceaeba1420b245bee0cddfd0c9d354b368676f43',
 '49dd1d91cc2cbdee5e66e5908e5989e1cf5af278cc462943d770bc8a0716eeb7',2,40,5)
}

def box(s):
    x,z=zip(*s['corners_xz_numerator_cm']); a,b=s['y_range_cm']
    require(s['xz_denominator']==DEN,'west stage source not in signed frame')
    return (min(x),min(z),a,max(x),max(z),b)

def hit_rect(a,b):
    return all(max(a[i],b[i])<min(a[i+3],b[i+3]) for i in range(3))

def alter(h,b,s):
    old=h['raw_development_collision_solids']
    ox,oq,_,oz=next(
        q for q in b['raw_development_collision_solids'] if q['role']=='base-slab')['corners_xz_numerator_cm']
    dx=(oq[0]-ox[0],oq[1]-ox[1]); dz=(oz[0]-ox[0],oz[1]-ox[1])
    ai=next(i for i,k in enumerate(dx) if k)
    bi=1-ai
    require(not dx[bi] and not dz[ai] and dx[ai] and dz[bi],'unrecognized signed core frame')
    sign=(1 if dx[ai]>0 else -1,1 if dz[bi]>0 else -1)
    def world(u,v,y):
        a=list(ox)
        a[ai]+=u*sign[0]; a[bi]+=v*sign[1]
        return [a[0],a[1],y]
    def local(p):return ((p[ai]-ox[ai])*sign[0],(p[bi]-ox[bi])*sign[1],p[2])
    def lb(s):
        a,b=zip(*[(local([*m,0]))[:2] for m in s['corners_xz_numerator_cm']])
        y,Y=s['y_range_cm']
        return (min(a),min(b),y,max(a),max(b),Y)
    parts=[]; remove=set(); changes=[]; choices=[]
    if s=='compact':
        for k,f in enumerate(h['apartment_routes']):
            label=f'{k:02d}-'
            door=next(d for d in h['doors'] if d['name']==label+'bedroom')
            u,v,y,U,V,Y=lb(door['state_payloads']['closed']['raw_development_collision_solids'][0])
            # Locate the original *authored non-bearing* lintel and internal
            # room separator. Neither exists in the immutable outside structure.
            jamb=[(i,q) for i,p in enumerate(old) if p['role']=='demountable-partition' and
                  (q:=lb(p))[2]==y+212 and q[0]<u<U<q[3] and q[1]+3*DEN==v and q[4]-3*DEN==V]
            wall=[(i,q) for i,p in enumerate(old) if p['role']=='demountable-partition' and
                  (q:=lb(p))[2]==y and q[0]>=U and q[5]==y+270 and q[4]-q[1]==10*DEN and
                   q[3]-q[0]>400*DEN]
            require(len(jamb)==len(wall)==1,'COMPACT_DECLINED: no unique original nonbearing room separation')
            j,P=jamb[0]; i,Q=wall[0]
            bed=[(n,q) for n,p in enumerate(old) if p['role']=='bed-platform' and
                  (q:=lb(p))[2]==y and q[1]>Q[4]]
            require(len(bed)==1,'COMPACT_DECLINED: real sleep fixture missing')
            ib,bq=bed[0]
            remove|={j,i,ib}
            parts.append(((bq[0],bq[1]+65*DEN,bq[2],bq[3],bq[4]+65*DEN,bq[5]),
                          'alcove-bed-platform','aged-painted-timber'))
            # Close the original hall-to-bedroom aperture with the same wall
            # profile. The former bedroom is still accessible through a wide
            # internal alcove opening, not through a missing false door.
            parts.append(((P[0],P[1],y,P[3],P[4],P[5]),'sealed-former-secondary-opening','pale-weathered-concrete'))
            parts.append(((Q[0],Q[1],y,Q[3]-140*DEN,Q[4],y+145),'sleep-privacy-screen','pale-weathered-concrete'))
            hall=f[label+'living']
            p=local(hall[-1])
            cross=[world(p[0],Q[1]-52*DEN,y)+['living'],world(Q[3]-75*DEN,Q[1]-52*DEN,y)+['alcove-approach'],
                   world(Q[3]-75*DEN,Q[4]+52*DEN,y)+['sleeping-alcove']]
            f[label+'alcove']=hall+cross
            f.pop(label+'bedroom')
            h['doors'].remove(door)
            h['closed_door_geometric_witnesses'].pop(label+'bedroom')
            for r in h['room_program']:
                if r['id']==label+'bedroom':
                    require(bool(r['daylight']),'COMPACT_DECLINED: missing alcove daylight')
                    r['id']=label+'alcove';r['use']='sleeping-alcove'
                if r['id']==label+'living':
                    r['use']='common-living-with-open-sleeping-alcove'
            changes.append(dict(floor=k,former_hall_door_name=label+'bedroom',
                opening_removed=True,original_nonbearing_wall_replaced=True,
                new_internal_unobstructed_aperture_cm=140,new_privacy_screen_height_cm=145,
                transverse_body_steering_margin_cm=20,bed_platform_setback_changed_cm=65))
        h['room_count_per_unit']=1
        h['mode']='early-compact-light-through-alcove'
        choices=['01-alcove','01-kitchen']
    else:
        require(h['floors']==5,'FAMILY_DECLINED: needs actual five-floor wet stack')
        for k in range(h['floors']):
            f=h['apartment_routes'][k]
            nm=f'{k:02d}-wet-room'
            y=f[nm][-1][2]
            bathroom=[(i,q) for i,p in enumerate(old) if p['role']=='bath-basin-or-wc-fixture' and
                      (q:=lb(p))[2]==y and 200*DEN<=q[1]<=250*DEN and q[4]<380*DEN]
            wc=[(i,q) for i,p in enumerate(old) if p['role']=='bath-basin-or-wc-fixture' and
                (q:=lb(p))[2]==y and 415*DEN<=q[1]<=445*DEN]
            require(len(bathroom)==len(wc)==1,'FAMILY_DECLINED: missing separate source wet floor rooms')
            i,q=bathroom[0]
            remove.add(i)
            # Cast bath and separate laundry sink occupy only existing wet
            # room; the WC keeps its own geometry and service access.
            a,v,_,_,_,_=q
            def enamel_basin(a,v,w,d,base,top,wall,role):
                A,B=a+w*DEN,v+d*DEN
                c=wall*DEN
                parts.append(((a,v,y,A,B,y+base),role+'-base','matte-enamel-fixture'))
                for U,V,W,Z in ((a,v,A,v+c),(a,B-c,A,B),(a,v+c,a+c,B-c),(A-c,v+c,A,B-c)):
                    parts.append(((U,V,y+base,W,Z,y+top),role+'-lip','matte-enamel-fixture'))
            enamel_basin(a,v,73,145,18,59,4,'deep-enamel-bath')
            enamel_basin(a+87*DEN,v+8*DEN,56,61,70,88,3,'separate-laundry-basin')
            for r in h['room_program']:
                if r['id']==nm:
                    r['use']='family-bath-with-laundry'
                    r['fixture_trace']='recess bath and separate wash basin, no live plumbing proved'
            changes.append(dict(floor=k,fixtures=['145cm bath','56cm laundry basin','separate original WC'],
                                supported_same_wet_stack=True))
        h['mode']='family-laundry-with-separate-wc'
        choices=['01-wet-room','01-kitchen']
    pos,tri,sol=[],[],[]
    for i,p in enumerate(old):
        if i in remove:continue
        n=len(pos)
        pos.extend(h['positions_xzy_cm'][8*i:8*i+8])
        tri.extend((a+n-8*i,b+n-8*i,c+n-8*i,t) for a,b,c,t in h['triangles_with_material'][12*i:12*i+12])
        sol.append(p)
    params=[(lb(p),p['role']) for p in sol]
    for q,role,mat in parts:
        require(not any(hit_rect(q,r) for r,_ in params),'NEW_COMPONENT_INTERSECTS_SOURCE')
        params.append((q,role))
        a,front,y,A,back,Y=q
        V=[world(t,u,0)[:2] for t,u in ((a,front),(A,front),(A,back),(a,back))]
        base=len(pos)
        pos.extend([(round(x/DEN),round(z/DEN),H) for H in (y,Y) for x,z in V])
        for i,j,k,l in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
            tri.extend(((base+i,base+j,base+k,mat),(base+i,base+k,base+l,mat)))
        sol.append(dict(kind='extruded-quad-xzy',role=role,corners_xz_numerator_cm=V,
                        xz_denominator=DEN,y_range_cm=[y,Y]))
    h.update(positions_xzy_cm=pos,triangles_with_material=tri,raw_development_collision_solids=sol)
    # Prove every preserved or new route against the whole actual geometry,
    # preserving source roof, piers, and only the exact original deck removals.
    removed=set(h['removed_collider_record_sha256'])
    inherited=[p for p in b['raw_development_collision_solids'] if sha(canonical(p)) not in removed]
    static=[(box(p),p['role']) for p in [*inherited,*sol]]
    doors={d['name']:d for d in h['doors']}
    opened=[]
    for d in doors.values():
        for state in d['state_payloads'].values():
            require(not any(hit_rect(box(p),q) for p in state['raw_development_collision_solids'] for q,_ in static),
                    'NEW_DESIGN_CLIPS_LEAF')
        opened.extend((box(p),'door-leaf') for p in d['state_payloads']['open']['raw_development_collision_solids'])
    def sweep(p,q):
        y=max(p[2],q[2])
        return (min(p[0],q[0])-30*DEN,min(p[1],q[1])-30*DEN,y,
                max(p[0],q[0])+30*DEN,max(p[1],q[1])+30*DEN,y+205)
    safe={'entry-bearing-stoop','bearing-deck-with-framed-core','stair-flight-supported-tread','stair-midlanding-supported'}
    for f in [h['street_route'],*h['stair_paths'],*[p for f in h['apartment_routes'] for p in f.values()]]:
        for x,z,y,t in f:
            if t!='natural-street-approach':
                require(any(r[0]<=x<=r[3] and r[1]<=z<=r[4] and r[5]==y for r,_ in static),'NEW_PATH_WAYPOINT_UNSUPPORTED')
        for p,q in zip(f,f[1:]):
            a=sweep(p,q)
            bad=[(r,t) for r,t in static+opened if hit_rect(a,r) and not (t in safe and r[5]-a[2]<=18)]
            require(not bad,f'NEW_PATH_CLEARANCE_{s}: {p}->{q}: {bad[:2]}')
    if s=='compact':
        for f in h['apartment_routes']:
            a,b=next(p for p in f.items() if p[0].endswith('-alcove'))[1][-2:]
            for jitter in (-20,20):
                def shifted(p):
                    r=list(p); r[ai]+=sign[0]*jitter*DEN; return r
                span=sweep(shifted(a),shifted(b))
                require(not any(hit_rect(span,r) for r,_ in static+opened),
                        'COMPACT_PASSAGE_NOT_USABLE_AT_20CM_MARGIN')
    def join(*parts):
        out=[]
        for f in parts:
            require(not out or out[-1][:3]==f[0][:3],'NEW_PATH_SEAM_NOT_JOINED')
            out.extend(f[1:] if out else f)
        return out
    positives=[]
    for name in choices:
        p=join(h['street_route'],h['stair_paths'][0],h['apartment_routes'][1][name])
        closed=box(doors['entry-building']['state_payloads']['closed']['raw_development_collision_solids'][0])
        require(any(hit_rect(sweep(a,b),closed) for a,b in zip(p,p[1:])),
                'NEW_PATH_CLOSED_FRONT_NO_EFFECT')
        inner='01-living' if name=='01-alcove' else name
        c=box(doors[inner]['state_payloads']['closed']['raw_development_collision_solids'][0])
        require(any(hit_rect(sweep(a,b),c) for a,b in zip(p,p[1:])),
                'NEW_PATH_CLOSED_INNER_NO_EFFECT')
        positives.append(dict(target=name,path=p,front_closed_has_blocking_effect=True,
                              interior_closed_name=inner,interior_closed_has_blocking_effect=True))
    h['source_program_revision']=dict(change=changes,unchanged_street_and_outer_leaves=True,
        untouched_baseline_structure=True,qa_paths=positives,
        known_draw_layer_status='new geometry source stage only; no window glazing, runtime or historical occupancy claim')
    return h

def build(raw,tsv,index):
    require(sha(raw)==SOURCE and sha(tsv)==ASSIGN and
            sha(index)=='954d2031edcb4b38227626eec90b88a67a54b39185eef68eb6c2babfa76ff7da',
            'UNRECOGNIZED_NATIVE_WEST_STAGE_INPUT')
    _,_,_,load=open_ensemble(raw,tsv,index)
    _,_,sites=open_cluster(raw,tsv)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        tile=Tile(z.read('-1_0/nature.bin'),z.read('-1_0/metro.tsv').decode().splitlines()[0].split('\t'))
    out=[]
    for parcel,(base_pin,draft_pin,assignment,epoch,cap,floors) in INFO.items():
        base,kind=load(parcel)
        require(kind=='longitudinal-panel-with-open-rear' and sha(canonical(base))==base_pin,
                'ORIGINAL_CITY_SHELL_MISMATCH')
        require(sites[parcel]['organic_capacity_raw']==cap and sites[parcel]['parcel_birth_epoch']==epoch,
                'ORIGINAL_NATIVE_HOUSING_PROGRAM_MISMATCH')
        h=model(sites[parcel],base,tile)
        require(sha(canonical(h))==draft_pin and h['assignment_id']==assignment and h['floors']==floors,
                'ORIGINAL_HOUSE_CORE_MISMATCH')
        out.append(alter(h,base,'compact' if floors==3 else 'family'))
    result=dict(schema=SCOPE,city_scope_ledger_commit=CITY,houses=out,
        scope='independent source-bound housing geometries, not A07/browser coverage, no source mutation')
    result['content_sha256']=digest(b'STRATA/a05-west-new-houses/v1',result)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('archive','assignment','index'):p.add_argument(k,type=Path)
    a=p.parse_args()
    print(canonical(build(*[getattr(a,k).read_bytes() for k in ('archive','assignment','index')])).decode())
