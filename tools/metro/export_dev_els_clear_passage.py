"""Source-bound ELS playability successor, changing only C-unit leaf open poses and routes."""
import argparse
import hashlib
import math
from pathlib import Path
from copy import deepcopy
from export_dev_large_sectional_candidate import build as original, canonical, digest, hit
from verify_seam_approaches import require

BASE='5bf20b20727f7c1dbbd63120b43ce93633d886c5afdcd0a3d1a13d2510aff0b7'
BODY=30
HEAD=205
HALL_Z=34528

def sha(obj):
    return hashlib.sha256(canonical(obj)).hexdigest()

def aabb(s):
    require(s['xz_denominator']==1,'unexpected ELS centimeter solids encoding')
    x,z=zip(*s['corners_xz_numerator_cm'])
    y,Y=s['y_range_cm']
    return (min(x),min(z),y,max(x),max(z),Y)

def body_sweep(a,b,y=None,offset_z=0):
    h=max(a[2],b[2]) if y is None else y
    u,v,U,V=min(a[0],b[0]),min(a[1],b[1])+offset_z,max(a[0],b[0]),max(a[1],b[1])+offset_z
    return (u-BODY,v-BODY,h,U+BODY,V+BODY,h+HEAD)

def door_state(door,key):
    s=door['state_payloads'][key]['raw_development_collision_solids']
    require(len(s)==1 and s[0]['role']=='door-leaf','unexpected ELS actual hinged leaf')
    return aabb(s[0])

def adjust(original_plan):
    require(sha(original_plan)==BASE,'unrecognized original ELS source geometry')
    out=deepcopy(original_plan)
    results=[]
    for i,sec in enumerate(out['sections']):
        fixed=[aabb(s) for s in sec['raw_development_collision_solids']]
        blocked=[(d['name'],door_state(d,'open')) for d in sec['doors']]
        all_closed=[(d['name'],door_state(d,'closed')) for d in sec['doors']]
        changed=0
        for door in sec['doors']:
            name=door['name']
            if not name.endswith('/C/unit-door'):
                continue
            floor=int(name[:2])
            old=door_state(door,'open')
            closed=door_state(door,'closed')
            x,z,y,X,Z,Y=closed
            anchor_x=x
            # Offset pivot is on the interior reveal. The same original closed
            # body and its material, size, render winding and identity rotate
            # together by pi radians. No wall, hinge-side aperture or stair moves.
            anchor_z=Z+7
            require((z,Z,X-x,Y-y)==(34433,34437,104,205),'C threshold has drifted')
            radius_sq=(X-x)**2+(anchor_z-z)**2
            R=math.isqrt(radius_sq)+1
            keep=door['state_payloads']['closed']
            state=deepcopy(keep)
            state['positions_xzy_cm']=[(2*anchor_x-u,2*anchor_z-v,w) for u,v,w in keep['positions_xzy_cm']]
            s=state['raw_development_collision_solids'][0]
            s['corners_xz_numerator_cm']=[(2*anchor_x-u,2*anchor_z-v) for u,v in s['corners_xz_numerator_cm']]
            q=aabb(s)
            require(q==(x-104,34451,y,x,34455,Y),'full-open geometry is not the measured hinge-fold')
            # Analytic continuous swing: for theta in [0,pi/2], local dx>=0,
            # since the closed leaf lies in quadrant IV around the offset axis.
            # For theta in [pi/2,pi], crossing left of the hinge occurs at
            # dz>=0, beyond the +4cm inner jamb clearance. Max right reach
            # is radius; left jamb cannot be hit and right-mate jamb clears.
            # Check every other solid in a conservative radius bound.
            fence=(anchor_x-R,anchor_z-11,y,anchor_x+R,anchor_z+R,Y)
            frame=[s for s in fixed if s[1]>=34430 and s[4]<=34440 and s[2]<=y<s[5] and hit(s,fence)]
            require(frame and all(w[3]<=x-4 or w[0]>=x+108 or w[2]>=Y for w in frame),
                    'source jamb no longer contains proved hinge arc')
            require(not any(hit(q,p) for p in fixed) and
                    not any(hit(fence,p) for p in fixed if p not in frame),
                    'candidate swing meets a non-jamb obstruction')
            require(not any(hit(fence,p) for k,p in blocked+all_closed if k!=name),
                    'candidate swing meets another selected-open leaf')
            door['state_payloads']['open']=state
            door['held_open_angle_deg']=180
            door['pivot_xzy_cm']=[anchor_x,anchor_z,y]
            door['hinge_offset_from_closed_far_face_cm']=7
            door['conservative_rotation_sweep_bounds_xzy_cm']=fence
            door['runtime_operation']='fixed poses only; future dynamic admission must exclude players from actual rotation sweep'
            blocked=[(k,q if k==name else v) for k,v in blocked]
            # Verify actual non-bearing wall opposite the leaf-facing corridor.
            back=34600
            require(any(w[1]==back and w[0]<=x-35 and w[3]>=x+35 and w[2]==y for w in fixed),
                    'back of crossing corridor has changed')
            require(old[4]==34537 and back-old[4]==63 and back-q[4]==145,
                    'signed old/new clear cross-section differs')
            for room,path in sec['apartment_routes'][floor].items():
                if not room.startswith('C/'):
                    continue
                for point in path:
                    if point[1]==34568 and point[3]=='unit-hall':
                        point[1]=HALL_Z
            results.append(dict(section=i,floor=floor,door_id=door['door_id'],
                original_open_body_max_world_z_cm=old[4],successor_open_body_max_world_z_cm=q[4],
                opposite_partition_world_z_cm=back,old_clear_cm=63,new_clear_cm=145,
                body_reference_width_cm=60,
                legal_body_center_interval_world_z_cm=[q[4]+BODY,back-BODY],
                centerline_world_z_cm=HALL_Z,aperture_unchanged=True,closed_pose_unchanged=True))
            changed+=1
        require(changed==5,'did not revise all five C thresholds')
        solid_open=fixed+[q for _,q in blocked]
        for k,routes in enumerate(sec['apartment_routes']):
            c_closed=door_state(next(d for d in sec['doors'] if d['name']==f'{k:02d}/C/unit-door'),'closed')
            verified=0
            for name,path in routes.items():
                if not name.startswith('C/'):
                    continue
                require(any(hit(body_sweep(a,b),c_closed) for a,b in zip(path,path[1:])),
                        'C dwelling cannot be secured in unchanged closed pose')
                for a,b in zip(path,path[1:]):
                    vec=body_sweep(a,b)
                    require(not any(hit(vec,r) for r in solid_open),
                            f'60cm body path blocked {i} {k} {name} {a} -> {b}')
                    if a[1]==b[1]==HALL_Z and a[3]==b[3]=='unit-hall':
                        for margin in (-25,25):
                            vec=body_sweep(a,b,offset_z=margin)
                            require(not any(hit(vec,r) for r in solid_open),'did not obtain 25cm path steering tolerance')
                        verified+=1
            require(verified>=3,'no verified wide C room branch')
    out.pop('content_sha256')
    out['playability_revision']=dict(parent_raw_sha256=BASE,shifted_route_bank='C unit halls only',
        held_open_pose_change_count=len(results),unmodified_base_geometry_and_external_leaves=True,
        slab_or_structure_mutation=False,collision_witnesses=results,minimum_geometric_side_margin_cm=25,
        runtime_admitted=False)
    out['content_sha256']=digest(b'STRATA/a05-two-section-parent/v1',out)
    return out

def build(raw,assignments,reserve):
    return adjust(original(raw,assignments,reserve))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','east_assignments','parent_reserve'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.east_assignments.read_bytes(),a.parent_reserve.read_bytes())).decode())
