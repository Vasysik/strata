"""Interior depth and window restore from exact 08da source outside prisms; no collision edit."""
import argparse
from pathlib import Path
from fractions import Fraction
from export_dev_historic_houses import build as original,open_ensemble,canonical,sha,DEN,require

PARCEL='08da54c5495f5852d091f155dcefa7540ee701d6be7b9e2893ad702fe63cd6e3'
BASE='0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb'
HOUSE='319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32'

class Mesh:
    def __init__(self):
        self.v=[]
        self.t=[]
    def quad(self,p,tag):
        require(len(set(p))==4,'collapsed facing')
        i=len(self.v)
        self.v.extend(p)
        self.t.extend(((i,i+1,i+2,tag),(i,i+2,i+3,tag)))
    def packet(self):
        return dict(vertices_xzy_mixed_cm=self.v,triangles_with_material=self.t)

def trace(mesh,origin,endpoint):
    """Two-sided segment/triangle intersection for authored geometric witnesses."""
    def minus(p,q):return tuple(a-b for a,b in zip(p,q))
    def cross(a,b):return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
    def dot(a,b):return sum(u*v for u,v in zip(a,b))
    direction=minus(endpoint,origin)
    points=[(x/DEN,z/DEN,y) for x,z,y in mesh.v]
    out=[]
    for i,j,k,tag in mesh.t:
        a,b,c=(points[z] for z in (i,j,k))
        u,v=minus(b,a),minus(c,a)
        p=cross(direction,v)
        determinant=dot(u,p)
        if abs(determinant)<1e-9: continue
        d=minus(origin,a)
        w=dot(d,p)/determinant
        if not 0<=w<=1:continue
        q=cross(d,u)
        h=dot(direction,q)/determinant
        if h<0 or w+h>1:continue
        t=dot(v,q)/determinant
        if 0<t<=1:out.append((t,tag))
    return sorted(out)

def build(raw,tsv,index):
    h=original(raw,tsv,index)['houses'][0]
    _,_,_,load=open_ensemble(raw,tsv,index)
    legacy,_=load(PARCEL)
    require(h['parcel_id']==PARCEL and sha(canonical(h))==HOUSE and sha(canonical(legacy))==BASE,
            'mismatched exact AGW1 house or exterior')
    byrole={s['role']:s for s in legacy['raw_development_collision_solids'] if s['role'] in ('base-slab','roof-slab')}
    floor,roof=(byrole[s] for s in ('base-slab','roof-slab'))
    y=floor['y_range_cm'][1]
    T=roof['y_range_cm'][0]
    x,z=floor['corners_xz_numerator_cm'][0]
    u=floor['corners_xz_numerator_cm'][1][1]-z
    v=floor['corners_xz_numerator_cm'][3][0]-x
    require(u>0 and v>0 and T-y==3*280,'not the signed source geometry frame')
    def pos(U,V,Y):return (x+V,z+U,Y)
    def box(s):
        require(s['xz_denominator']==DEN,'missing original exact prism')
        a,b=zip(*s['corners_xz_numerator_cm'])
        return (min(b)-z,min(a)-x,s['y_range_cm'][0],
                max(b)-z,max(a)-x,s['y_range_cm'][1])
    def floor_face(m,U,V,W,Z,Y,tag,inward=True):
        a,b,c,d=(pos(a,b,Y) for a,b in ((U,V),(W,V),(W,Z),(U,Z)))
        m.quad((a,b,c,d) if inward else (a,d,c,b),tag)
    def xz_face(m,axis,val,l,r,a,b,tag,swap=False):
        uv=lambda k,y:pos(k,val,y) if axis=='u' else pos(val,k,y)
        p=(uv(l,a),uv(r,a),uv(r,b),uv(l,b))
        m.quad(tuple(reversed(p)) if swap else p,tag)

    old_top=lambda b,key,H:sum(all(b['positions_xzy_cm'][i][2]==H for i in t[:3])
                                  for t in b['triangles_with_material'] if t[-1]==key)
    require(not old_top(legacy,'concrete-plinth',y) and
            not any(all(legacy['positions_xzy_cm'][i][2]==y for i in t[:3])
                    for t in legacy['triangles_with_material']),
            'there is already a rendered source ground floor')
    require(not any(all(legacy['positions_xzy_cm'][i][2]==T for i in t[:3])
                    for t in legacy['triangles_with_material']),
            'there is already a rendered source roof underside')
    opaque,glass=Mesh(),Mesh()
    floor_face(opaque,0,0,u,v,y,'08da-worn-terrazzo-ground-surface')
    floor_face(opaque,0,0,u,v,T,'08da-plaster-ceiling-soffit',False)
    extrema=[Fraction(k) for k in legacy['decision']['natural_footprint_extrema_cm']]
    require(y-max(extrema)>=9,'visual ground plate unverified above quantized native terrain')
    oldwalls=[box(s) for s in legacy['raw_development_collision_solids'] if s['role']=='wall']
    frames=[]
    for n,w in enumerate(oldwalls):
        U,V,Y,W,Z,B=w
        if V==0: face,axis,lo,hi,ext,inte='front','u',U,W,V,Z
        elif Z==v: face,axis,lo,hi,ext,inte='rear','u',U,W,Z,V
        elif U==0: face,axis,lo,hi,ext,inte='left','v',V,Z,U,W
        elif W==u: face,axis,lo,hi,ext,inte='right','v',V,Z,W,U
        else: raise ValueError('unmatched original shell prism')
        swap=face in ('front','right')
        floor_num=(Y-y)//280
        H=y+floor_num*280
        bands=((Y,min(B,H+120),'08da-low-band-ochre-oilwash'),(max(Y,H+120),B,'08da-offwhite-limewash')) if floor_num==0 else (
            (Y,B,'08da-pale-worn-plaster'),)
        for a,b,tag in bands:
            if a<b:xz_face(opaque,axis,inte,lo,hi,a,b,tag,swap)
        if (Y,B)!=(H,H+85):
            continue
        # The source low sill block pairs to exactly one head above its true bay.
        match=[r for r in oldwalls if r[:2]==w[:2] and r[3:5]==w[3:5] and r[2]==H+218 and r[5]==H+280]
        require(len(match)==1,'unsupported old facade aperture or door misclassified')
        bottom,top=B,match[0][2]
        require(top-bottom==133 and 17*DEN<=abs(ext-inte)<=20*DEN,'wrong original window/reveal dimensions')
        m=(ext+inte)//2
        # The inner half reveal meets any separately layered OUTSIDE frame at
        # the wall midline; nothing is emitted beyond original inner profile.
        low,high=sorted((m,inte))
        if axis=='u':
            floor_face(opaque,lo,low,hi,high,bottom,'08da-stone-window-sill')
            floor_face(opaque,lo,low,hi,high,top,'08da-plaster-window-head',False)
        else:
            floor_face(opaque,low,lo,high,hi,bottom,'08da-stone-window-sill')
            floor_face(opaque,low,lo,high,hi,top,'08da-plaster-window-head',False)
        other='v' if axis=='u' else 'u'
        xz_face(opaque,other,lo,low,high,bottom,top,'08da-plaster-window-jamb',axis=='v')
        xz_face(opaque,other,hi,low,high,bottom,top,'08da-plaster-window-jamb',axis=='u')

        # Interior sash is recessed after the external frame, separated from
        # the actual openings used by stairs and doors. Glass is a separate
        # optional translucent render pass, with no collision assertion.
        gap=7*DEN
        frame=m+(inte-m)//3
        require(min(m,inte)<frame<max(m,inte),'sash not genuinely recessed')
        cover='08da-painted-timber-sash' if floor_num==0 else '08da-cream-chipped-window-sash'
        bars=((lo,lo+gap,bottom,top),(hi-gap,hi,bottom,top),
              (lo+gap,hi-gap,bottom,bottom+5),(lo+gap,hi-gap,top-6,top))
        mid=(lo+hi)//2
        bars+=((mid-2*DEN,mid+2*DEN,bottom+5,top-6),)
        if floor_num==1 and face=='rear':
            bars+=((lo+gap,mid-2*DEN,top-37,top-34),(mid+2*DEN,hi-gap,top-37,top-34))
        f0,f1=frame-DEN,frame+DEN
        require(min(m,inte)<f0<f1<max(m,inte),'sash spills beyond owned inner reveal')
        for l,r,a,b in bars:
            xz_face(opaque,axis,f0,l,r,a,b,cover,not swap)
            xz_face(opaque,axis,f1,l,r,a,b,cover,swap)
            xz_face(opaque,other,l,f0,f1,a,b,cover)
            xz_face(opaque,other,r,f0,f1,a,b,cover,True)
            if axis=='u':
                floor_face(opaque,l,f0,r,f1,a,cover,False)
                floor_face(opaque,l,f0,r,f1,b,cover)
            else:
                floor_face(opaque,f0,l,f1,r,a,cover,False)
                floor_face(opaque,f0,l,f1,r,b,cover)
        room=next((r['id'] for r in h['room_program'] if r['floor']==floor_num and r['use']=='kitchen'
                   and any(d['face']==face and d['sill_y_cm']==bottom and
                           tuple(int(Fraction(t)*DEN) for t in d['actual_sill_record_u_or_v_cm'])==(lo,hi)
                           for d in r['daylight'])),'not-resolved')
        # Only one specifically evidenced/located first upper kitchen opening
        # receives an explicit undecayed glass material scenario. No window
        # is labeled historically broken or a legal emergency exit.
        use_glass=(room=='01-kitchen' and face=='rear')
        if use_glass:
            for l,r in ((lo+gap,mid-2*DEN),(mid+2*DEN,hi-gap)):
                for a,b in ((bottom+5,top-37),(top-34,top-6)):
                    xz_face(glass,axis,frame,l,r,a,b,'08da-aged-translucent-glazing',swap)
        frames.append(dict(face=face,floor=floor_num,wall_depth_numerator_cm=abs(ext-inte),
            outer_frame_overlap=False,glass_scenario='one authored intact appearance, no collision confidence' if use_glass else 'unclassified; frame only',
            aperture_cm=[(hi-lo)//DEN,top-bottom],source_outer_plane_xz=[pos(lo,ext,bottom) if axis=='u' else pos(ext,lo,bottom),
                pos(hi,ext,top) if axis=='u' else pos(ext,hi,top)],glass_candidate_room=room if use_glass else None))
    # Existing top internal nonbearing partitions stop 10cm below the actual
    # roof soffit. Cap only the projected solids with the original tags.
    added_caps=[]
    for s in h['raw_development_collision_solids']:
        if s['role'] not in ('demountable-partition','demountable-core-enclosure'):
            continue
        U,V,Y,W,Z,B=box(s)
        if B!=T-10:
            continue
        for axis,Z0,lo,hi,flip in (('u',V,U,W,False),('u',Z,U,W,True),('v',U,V,Z,True),('v',W,V,Z,False)):
            xz_face(opaque,axis,Z0,lo,hi,B,T,'08da-plaster-ceiling-join',flip)
        added_caps.append((U,V,B,W,Z,T))
    require(sum(r['glass_candidate_room']=='01-kitchen' for r in frames)==1,'ambiguous kitchen glass')
    require(len(frames)==29,'source aperture count changed')
    # Every volume added above original room/stair walk surfaces lies above
    # the 205cm body envelope, only in the footprint of an existing partition.
    for path in [h['street_route'],*h['stair_paths'],*[r for f in h['apartment_routes'] for r in f.values()]]:
        for a,b in zip(path,path[1:]):
            Y=max(a[2],b[2])
            ra=[min(a[1],b[1])-z-30*DEN,min(a[0],b[0])-x-30*DEN,Y,
                max(a[1],b[1])-z+30*DEN,max(a[0],b[0])-x+30*DEN,Y+205]
            require(not any(all(max(c[i],ra[i])<min(c[i+3],ra[i+3]) for i in range(3)) for c in added_caps),
                    'ceiling visual cap touches supported 60cm walking sweep')
    # Ordinary standing eye derived from the actual upper kitchen route.
    kitchen=h['apartment_routes'][1]['01-kitchen'][-1]
    K=(kitchen[0]/DEN,kitchen[1]/DEN,kitchen[2]+164)
    G=h['street_route'][-1]
    F=(G[0]/DEN,G[1]/DEN,G[2]+164)
    window_view=(float((x+v)/DEN)+20,50808,K[2])
    wall_view=(float((x+v)/DEN)+20,K[1],K[2])
    floor_view=(F[0],F[1],G[2]-20)
    require(not trace(opaque,K,window_view) and trace(glass,K,window_view),
            'actual old kitchen aperture sightline was plugged by solid art')
    hits=trace(opaque,K,wall_view)
    require(hits and hits[0][1]=='08da-pale-worn-plaster','ordinary rear-wall direction not protected by inside wall facing')
    contact=trace(opaque,F,floor_view)
    require(contact and contact[0][1]=='08da-worn-terrazzo-ground-surface',
            'ordinary vestibule standing point still sees no actual floor')
    views=dict(kitchen_eye_world_xzy_cm=K,kitchen_window_target_world_xzy_cm=window_view,
               opaque_blockers_on_center_pane=0,glass_hit_count=len(trace(glass,K,window_view)),
               nearby_wall_first_hit=hits[0][1],vestibule_eye_world_xzy_cm=F,
               vestibule_downward_first_hit=contact[0][1],vestibule_floor_contact_cm=G[2])
    return dict(schema='STRATA_A05_DEV_08DA_INTERIOR_CONTOURS_V1',parcel=PARCEL,base_raw_sha256=BASE,
        house_raw_sha256=HOUSE,coordinate_scope='X and Z signed numerators / 1000000 cm; Y integer cm',denominator_xz=DEN,
        route_collision_unchanged=True,raw_development_collision_solids=[],physically_admitted_glazing=False,
        raw_door_leaf_or_stair_mesh_replacement=False,opaque=opaque.packet(),translucent=glass.packet(),
        translucency_requirement='only draw separate alpha pass with depth testing; no opaque blue plug and no physics claim',
        measured_window_spans=frames,top_partition_visual_caps=len(added_caps),standing_sightline_receipt=views,
        verified_ground_top_plane_cm=y,minimum_native_ground_clearance_cm=str(y-max(extrema)),
        source_ground_floor_exact_support_world_xzy_mixed_cm=[(*p,y) for p in floor['corners_xz_numerator_cm']],
        roof_soffit_world_y_cm=roof['y_range_cm'][0],context='comparison only; untouched HEN3/AGW2 source packet, no browser pass')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','index'):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.assignments.read_bytes(),a.index.read_bytes())).decode())
