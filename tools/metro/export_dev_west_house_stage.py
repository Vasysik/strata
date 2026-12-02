"""Independent west gameplay stage evidence for two additional actual house interiors."""
import argparse
import base64
import io
import json
import struct
import zipfile
from pathlib import Path
from fractions import Fraction
from export_dev_historic_houses import (
    build as historic, canonical, open_ensemble, sha, SOURCE, DEN, require)

MANIFEST='4e7ced8ea86b4adee658207819c8711cfcb6081602ab1eb224870ebf7bad2f79'
CARRIER='67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c'
TARGET={
 'b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f':
    ('6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402',
     ('01-kitchen','01-wc')),
 '736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641':
    ('9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89',
     ('01-pantry','01-kitchen')),
}
BODY=30
HEAD=205
SIDES=10000

def bounds(s):
    require(s['xz_denominator']==DEN,'historical source solid denominator changed')
    x,z=zip(*s['corners_xz_numerator_cm'])
    y,Y=s['y_range_cm']
    return (Fraction(min(x),DEN),Fraction(min(z),DEN),y,
            Fraction(max(x),DEN),Fraction(max(z),DEN),Y)

def at(p):
    return [Fraction(p[0],DEN),Fraction(p[1],DEN),p[2]]

def volume(p,q):
    p,q=at(p),at(q)
    y=max(p[2],q[2])
    return (min(p[0],q[0])-BODY,min(p[1],q[1])-BODY,y,
            max(p[0],q[0])+BODY,max(p[1],q[1])+BODY,y+HEAD)

def overlaps(a,b):
    return all(max(a[i],b[i])<min(a[i+3],b[i+3]) for i in range(3))

def ensure_chain(parts):
    result=[]
    for path in parts:
        require(not result or result[-1][:3]==path[0][:3],'independent route seam does not meet')
        result.extend(path[1:] if result else path)
    return result

def grade(tile,x,z):
    x,z=x%SIDES,z%SIDES
    I,J=x//1000,z//1000
    u,v=x%1000,z%1000
    k=J*11+I
    a,b,c,d=(tile[k+t] for t in (0,1,11,12))
    if u+v<=1000:
        return (a*(1000-u-v)+b*u+c*v)/1000
    return (b*(1000-v)+c*(1000-u)+d*(u+v-1000))/1000

def audit_lot(house,base,samples,chunks):
    parcel=house["parcel_id"]
    expected,rooms=TARGET[parcel]
    require(sha(canonical(house))==expected and sha(canonical(base))==house['base_raw_sha256'],'altered exterior or interior')
    exact_remove=set(house['removed_collider_record_sha256'])
    retained=[]; removed=[]
    for i,s in enumerate(base['raw_development_collision_solids']):
        p=sha(canonical(s))
        if p in exact_remove:
            require(s['role']=='interior-deck-no-stairs','noninterior part silently removed')
            removed.append(dict(index=i,raw_sha256=p))
        else:retained.append(s)
    require(len(removed)==len(exact_remove)==4,'unexpected upstairs deck transition')
    static=[(bounds(s),s['role']) for s in [*retained,*house['raw_development_collision_solids']]]
    selected=house['doors'][0]
    require(selected['name']=='entry-building','missing exact exterior leaf')
    open_solids=[]
    closed={}
    for d in house['doors']:
        ox=d['state_payloads']['open']['raw_development_collision_solids']
        cl=d['state_payloads']['closed']['raw_development_collision_solids']
        require(len(ox)==len(cl)==1,'wrong fixed leaf encoding')
        open_solids.append((bounds(ox[0]),d['name']))
        closed[d['name']]=bounds(cl[0])
    support_roles={'stair-flight-supported-tread','stair-midlanding-supported','bearing-deck-with-framed-core','entry-bearing-stoop'}
    def inspect(path):
        supported=0
        touched=set()
        error=0
        for p in path:
            x,z,y=at(p)
            chunk=(x//SIDES,z//SIDES)
            require(chunk in samples,'route beyond original C1 tested footprint')
            touched.add(chunk)
            if p[3]=='natural-street-approach':
                g=grade(samples[chunk],x,z)
                error=max(error,abs(g-y))
                require(abs(g-y)<=2,'natural approach does not agree with inherited centimeter sampler')
            else:
                require(any(q[0]<=x<=q[3] and q[1]<=z<=q[4] and y==q[5] for q,_ in static),
                        'room/porch standing point lacks real surface')
                supported+=1
        for p,q in zip(path,path[1:]):
            s=volume(p,q)
            obs=[(b,t) for b,t in static+open_solids if overlaps(s,b) and not (t in support_roles and b[5]-s[2]<=18)]
            require(not obs,f'open walking geometry obstructed: {parcel[:4]} {p[3]}->{q[3]} {obs[:3]}')
            require(abs(p[2]-q[2])<=18,'step above walking geometry limit')
        return (supported,touched,error)
    paths=[]
    prefix=ensure_chain([house['street_route'],house['stair_paths'][0]])
    for target in rooms:
        route=ensure_chain([prefix,house['apartment_routes'][1][target]])
        _,touch,error=inspect(route)
        close_at=[i for i,(a,b) in enumerate(zip(route,route[1:])) if overlaps(volume(a,b),closed['entry-building'])]
        require(close_at and close_at[0]<len(house['street_route'])-1,
                'closed leaf control did not stop source approach before lobby')
        require(any(overlaps(volume(a,b),closed[target]) for a,b in zip(route,route[1:])),
                'closed room leaf does not contact actual selected path')
        paths.append(dict(room=target,waypoints=route,matching_closed_front_crossings=close_at,
            exact_terrain_chunk_scope=[list(k) for k in sorted(touch)],native_route_grade_error_cm=str(error)))
    return dict(parcel_id=parcel,house_raw_sha256=expected,base_raw_sha256=house['base_raw_sha256'],
        static_overlay_bodies=len(house['raw_development_collision_solids']),total_door_leaves=len(house['doors']),
        unaffected_original_visuals=True,remove_exact_legacy_decks=removed,
        source_decision_id=house['base_decision_id'],source_assignment_id=house['assignment_id'],
        source_street_id=house['source_street_id'],source_floor_program=house['mode'],
        fixed_front_door_id=selected['door_id'],
        exact_front_mesh_solids_sha256={k:sha(canonical(v)) for k,v in selected['state_payloads'].items()},
        natural_records=[{k:chunks[ck][k] for k in ('chunk','raw_sha256','c1_record_hash')} 
             for ck in sorted({tuple(x) for p in paths for x in p['exact_terrain_chunk_scope']})],
        street_verge_spawn=house['street_route'][0],threshold_pose=house['street_route'][-2],
        vestibule_pose=house['street_route'][-1],upper_common_pose=prefix[-1],positive_routes=paths,
        closed_room_negative_separate=True,body_reference_width_cm=BODY*2,clearance_head_cm=HEAD,
        archived_08da_unchanged=True,browser_admitted=False,physics_admitted=False)

def build(raw,assignments,index,terrain):
    parent=historic(raw,assignments,index)
    require(sha(canonical(parent))==MANIFEST and sha(terrain)==CARRIER,'unrecognized exact HEN3 input or natural carrier')
    _,_,_,load=open_ensemble(raw,assignments,index)
    obj=json.loads(terrain)
    require(obj['source_ZIP_sha256']==SOURCE and not obj['engineered_surfaces_present'],
            'expected natural only exact carrier')
    manifest=base64.b64decode(obj['manifest_b64'],validate=True)
    require(len(manifest)==160,'invalid original C1 manifest')
    samples={}; records={}
    for r in obj['chunks']:
        key=tuple(r['chunk'])
        b=base64.b64decode(r['record_b64'],validate=True)
        require(len(b)==1057 and sha(b)==r['raw_sha256'] and struct.unpack_from('<qq',b,34)==key,
                'altered original natural C1')
        h=struct.unpack_from('<121qH',b,87)
        samples[key]=h[:121]
        records[key]=r
    out=[audit_lot(h,load(h['parcel_id'])[0],samples,records) for h in parent['houses'] if h['parcel_id'] in TARGET]
    require(len(out)==2,'only both distinct selected source shells cover the request')
    return dict(schema='STRATA_A05_DEV_WEST_HOUSE_STAGE_V1',parent_manifest_raw_sha256=MANIFEST,
        terrain_carrier_raw_sha256=CARRIER,c1_manifest_raw_sha256=sha(manifest),
        c1_experimental_world_id=obj['experimental_source_world_id'],targets=out,
        runtime_scope='independent geometry source stages only, not active playable coverage',
        supported_no_geometry_mutation=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('archive','assignments','index','terrain'):
        p.add_argument(n,type=Path)
    args=p.parse_args()
    print(canonical(build(*[getattr(args,n).read_bytes() for n in ('archive','assignments','index','terrain')])).decode())
