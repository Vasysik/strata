"""Independently measured two west interior contours; no collision or runtime edits."""
import argparse
from pathlib import Path
from fractions import Fraction
from export_dev_historic_houses import build as original,open_ensemble,canonical,sha,DEN,require

TARGET={
 'b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f':
    ('acad7fe785e0b06024b200b4c3613303267b594fc345762cf8afd6088b2b35da','6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402','west-cool-oilpaint',('kitchen','wc')),
 '736c04e29a43a9d422cb16c8b57da57d8622c946c4862d3aade24ad297d6c641':
    ('b33c86c168dd7d34921499a32d296a2436748dd00379dc435b7a4a7d9e833597','9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89','west-warm-chalkwash',('kitchen','pantry')),
}
class GeometryRejected(ValueError):
    """Reason-coded closure refusal; never guess at a source aperture."""
    def __init__(self,reason,detail):
        super().__init__(reason+': '+detail)
        self.reason=reason

def insist(ok,reason,detail):
    if not ok:raise GeometryRejected(reason,detail)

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

def pick(h,legacy):
    parcel=h['parcel_id']
    BASE,HOUSE,material,service=TARGET[parcel]
    insist(sha(canonical(h))==HOUSE and sha(canonical(legacy))==BASE,
            'FOREIGN_SOURCE_GEOMETRY','house or original facade differs from the authenticated pin')
    byrole={s['role']:s for s in legacy['raw_development_collision_solids'] if s['role'] in ('base-slab','roof-slab')}
    floor,roof=(byrole[s] for s in ('base-slab','roof-slab'))
    y=floor['y_range_cm'][1]
    T=roof['y_range_cm'][0]
    x,z=floor['corners_xz_numerator_cm'][0]
    f1,f2,f3=floor['corners_xz_numerator_cm'][1:]
    du=f1[1]-z; dv=f3[0]-x
    u,v=abs(du),abs(dv)
    us,vs=(1 if du>0 else -1),(1 if dv>0 else -1)
    insist(u>0 and v>0 and us==vs and f1[0]==x and f3[1]==z and
           f2==(x+dv,z+du) and T-y==5*280,'UNSUPPORTED_SIGNED_FRAME','expected orthogonal actual five floors')
    def pos(U,V,Y):return (x+vs*V,z+us*U,Y)
    def box(s):
        require(s['xz_denominator']==DEN,'missing original exact prism')
        U,V=zip(*[((b-z)*us,(a-x)*vs) for a,b in s['corners_xz_numerator_cm']])
        return (min(U),min(V),s['y_range_cm'][0],max(U),max(V),s['y_range_cm'][1])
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
    opaque,glass,trim=Mesh(),Mesh(),Mesh()
    mats={'floor':material+('-mottled-terrazzo' if parcel.startswith('b481') else '-brown-linoleum'),
          'soffit':material+'-ceiling-plaster','upper':material+('-pale-sage' if parcel.startswith('b481') else '-warm-chalk'),
          'lower':material+('-olive-enamel' if parcel.startswith('b481') else '-ochre-dado'),
          'high':material+'-faded-upper-band'}
    floor_face(opaque,0,0,u,v,y,mats['floor'])
    floor_face(opaque,0,0,u,v,T,mats['soffit'],False)
    extrema=[Fraction(k) for k in legacy['decision']['natural_footprint_extrema_cm']]
    require(y-max(extrema)>=9,'visual ground plate unverified above quantized native terrain')
    oldwalls=[box(s) for s in legacy['raw_development_collision_solids'] if s['role']=='wall']
    frames=[]
    panes=[]
    for n,w in enumerate(oldwalls):
        U,V,Y,W,Z,B=w
        if V==0: face,axis,lo,hi,ext,inte='front','u',U,W,V,Z
        elif Z==v: face,axis,lo,hi,ext,inte='rear','u',U,W,Z,V
        elif U==0: face,axis,lo,hi,ext,inte='left','v',V,Z,U,W
        elif W==u: face,axis,lo,hi,ext,inte='right','v',V,Z,W,U
        else: raise GeometryRejected('ORPHAN_SHELL_PRISM','solid is not a supported original exterior face')
        swap=face in ('front','right')
        floor_num=(Y-y)//280
        H=y+floor_num*280
        bands=((Y,min(B,H+120),mats['lower']),(max(Y,H+120),B,mats['high'])) if floor_num==0 else (
            (Y,B,mats['upper']),)
        for a,b,tag in bands:
            if a<b:xz_face(opaque,axis,inte,lo,hi,a,b,tag,swap)
        if (Y,B)!=(H,H+85):
            continue
        # The source low sill block pairs to exactly one head above its true bay.
        match=[r for r in oldwalls if r[:2]==w[:2] and r[3:5]==w[3:5] and r[2]==H+218 and r[5]==H+280]
        insist(len(match)==1,'AMBIGUOUS_WINDOW_APERTURE','original sill lacks one exact matching head')
        bottom,top=B,match[0][2]
        insist(top-bottom==133 and 17*DEN<=abs(ext-inte)<=20*DEN,'UNSUPPORTED_WINDOW_APERTURE','source depth/height outside profile')
        m=(ext+inte)//2
        # The inner half reveal meets any separately layered OUTSIDE frame at
        # the wall midline; nothing is emitted beyond original inner profile.
        low,high=sorted((m,inte))
        if axis=='u':
            floor_face(opaque,lo,low,hi,high,bottom,'western-stone-window-sill')
            floor_face(opaque,lo,low,hi,high,top,'western-plaster-window-head',False)
        else:
            floor_face(opaque,low,lo,high,hi,bottom,'western-stone-window-sill')
            floor_face(opaque,low,lo,high,hi,top,'western-plaster-window-head',False)
        other='v' if axis=='u' else 'u'
        xz_face(opaque,other,lo,low,high,bottom,top,'western-plaster-window-jamb',axis=='v')
        xz_face(opaque,other,hi,low,high,bottom,top,'western-plaster-window-jamb',axis=='u')

        # Interior sash is recessed after the external frame, separated from
        # the actual openings used by stairs and doors. Glass is a separate
        # optional translucent render pass, with no collision assertion.
        gap=7*DEN
        frame=m+(inte-m)//3
        require(min(m,inte)<frame<max(m,inte),'sash not genuinely recessed')
        cover='western-painted-timber-sash' if floor_num==0 else 'western-cream-chipped-window-sash'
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
                    xz_face(glass,axis,frame,l,r,a,b,'western-aged-translucent-glazing',swap)
                    if axis=='u':panes.append(pos((l+r)//2,frame,(a+b)//2))
        frames.append(dict(face=face,floor=floor_num,wall_depth_numerator_cm=abs(ext-inte),
            outer_frame_overlap=False,glass_scenario='one authored intact appearance, no collision confidence' if use_glass else 'unclassified; frame only',
            aperture_cm=[(hi-lo)//DEN,top-bottom],source_outer_plane_xz=[pos(lo,ext,bottom) if axis=='u' else pos(ext,lo,bottom),
                pos(hi,ext,top) if axis=='u' else pos(ext,hi,top)],glass_candidate_room=room if use_glass else None))
    # Stage exposed physical doorway depth only for two authored service roles
    # per site. One true original lintel plus its exact two adjacent jambs.
    reveals=[]
    trim_volumes=[]
    boxes=[(box(q),q['role']) for q in h['raw_development_collision_solids']]
    states=[box(q) for d in h['doors'] for p in d['state_payloads'].values() for q in p['raw_development_collision_solids']]
    for door in h['doors']:
        kind=door['name'].split('-',1)[-1]
        if kind not in service:
            continue
        original_leaf=box(door['state_payloads']['closed']['raw_development_collision_solids'][0])
        U,V,B,W,Z,E=original_leaf
        insist(Z-V>W-U and E-B==204,'UNSUPPORTED_SERVICE_LEAF_ORIENTATION','door plane not source-aligned')
        candidate=[q for q,role in boxes if role=='demountable-partition' and q[2]==B+212
                   and q[0]<U<W<q[3] and q[1]+3*DEN==V and q[4]-3*DEN==Z]
        insist(len(candidate)==1,'AMBIGUOUS_SERVICE_LINTEL',door['name'])
        a,b,L,c,d,_=candidate[0]
        left=[q for q,_ in boxes if q[0]==a and q[3]==c and q[4]==b and q[2]==B and q[5]>=L]
        right=[q for q,_ in boxes if q[0]==a and q[3]==c and q[1]==d and q[2]==B and q[5]>=L]
        insist(len(left)==len(right)==1,'AMBIGUOUS_SERVICE_JAMB',door['name'])
        # 2mm planted new appearance inside the known aperture without
        # coplanar faces; two tint bands only for actual WC door.
        eps=DEN//5
        shallow=(4 if kind=='pantry' else 1)*DEN
        p0,p1=a+shallow,c-shallow
        insist(p0<p1,'UNSUPPORTED_SERVICE_REVEAL_DEPTH',door['name'])
        tag=material+{'kitchen':'-painted-kitchen-return','wc':'-coded-wc-enamel','pantry':'-raw-pantry-return'}[kind]
        depth=(p1-p0)//DEN
        profile=[(B+3,L,tag)] if kind!='wc' else [(B+3,B+110,tag),(B+110,L,material+'-wc-chalk-upper')]
        for yy,YY,t in profile:
            xz_face(trim,'u',b+eps,p0,p1,yy,YY,t,True)
            xz_face(trim,'u',d-eps,p0,p1,yy,YY,t)
        # The ceiling plane may round only by 1cm, above original body head
        # and existing leaf. New wall linings do not shim the door state.
        floor_face(trim,p0,b+eps,p1,d-eps,L-1,tag,False)
        geom=[(p0,b,B+3,p1,b+eps,L),(p0,d-eps,B+3,p1,d,L),
              (p0,b+eps,L-1,p1,d-eps,L)]
        def hits(q,r):return all(max(q[i],r[i])<min(q[i+3],r[i+3]) for i in range(3))
        insist(not any(hits(q,state) for q in geom for state in states),
               'REVEAL_CLIPS_SELECTED_LEAF',door['name'])
        trim_volumes.extend(geom)
        reveals.append(dict(door_id=door['door_id'],door_name=door['name'],material=tag,
                            relative_screen_depth_cm=depth,clear_aperture_cm=[(d-b)//DEN,L-B],
                            same_standing_footprint=True))
    insist(len(reveals)==10,'MISSING_SERVICE_APERTURES','two roles over five floors required')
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
            xz_face(opaque,axis,Z0,lo,hi,B,T,'western-plaster-ceiling-join',flip)
        added_caps.append((U,V,B,W,Z,T))
    insist(sum(r['glass_candidate_room']=='01-kitchen' for r in frames)==1 and len(panes)==4,
           'AMBIGUOUS_KITCHEN_DAYLIGHT','no uniquely attributed actual upper kitchen aperture')
    insist(len(frames)==49,'UNEXPECTED_SOURCE_OPENING_COUNT','source windows and entrance cannot be substituted')
    # Every volume added above original room/stair walk surfaces lies above
    # the 205cm body envelope, only in the footprint of an existing partition.
    for path in [h['street_route'],*h['stair_paths'],*[r for f in h['apartment_routes'] for r in f.values()]]:
        for a,b in zip(path,path[1:]):
            Y=max(a[2],b[2])
            ra=[min((a[1]-z)*us,(b[1]-z)*us)-30*DEN,min((a[0]-x)*vs,(b[0]-x)*vs)-30*DEN,Y,
                max((a[1]-z)*us,(b[1]-z)*us)+30*DEN,max((a[0]-x)*vs,(b[0]-x)*vs)+30*DEN,Y+205]
            require(not any(all(max(c[i],ra[i])<min(c[i+3],ra[i+3]) for i in range(3)) for c in added_caps+trim_volumes),
                    'ceiling cap or jamb finish touches supported 60cm walking sweep')
    # Ordinary standing eye derived from the actual upper kitchen route.
    kitchen=h['apartment_routes'][1]['01-kitchen'][-1]
    K=(kitchen[0]/DEN,kitchen[1]/DEN,kitchen[2]+164)
    G=h['street_route'][-1]
    F=(G[0]/DEN,G[1]/DEN,G[2]+164)
    floor_view=(F[0],F[1],G[2]-20)
    aims=[]
    for px,pz,py in panes:
        P=(px/DEN,pz/DEN,py)
        goal=tuple(a+(b-a)*1.30 for a,b in zip(K,P))
        if not trace(opaque,K,goal) and trace(glass,K,goal):aims.append(goal)
    insist(bool(aims),'WINDOW_SIGHTLINE_BLOCKED','ordinary upper kitchen eye cannot see matched pane')
    wall_targets=[(float((x+vs*v)/DEN)+vs*20,K[1]+us*t,K[2]) for t in (0,-45,45,-90,90,-150,150,-250,250)]
    wall_hits=[w[0][1] for goal in wall_targets if (w:=trace(opaque,K,goal)) and w[0][1]==mats['upper']]
    insist(bool(wall_hits),'OPAQUE_WALL_SIGHTLINE_LOST','adjacent rear wall is not actually visible as plaster')
    contact=trace(opaque,F,floor_view)
    require(contact and contact[0][1]==mats['floor'],'ordinary vestibule standing point still sees no actual floor')
    views=dict(kitchen_eye_world_xzy_cm=K,kitchen_window_target_world_xzy_cm=aims[0],
               opaque_blockers_on_center_pane=0,glass_hit_count=len(trace(glass,K,aims[0])),
               nearby_wall_first_hit=wall_hits[0],vestibule_eye_world_xzy_cm=F,
               vestibule_downward_first_hit=contact[0][1],vestibule_floor_contact_cm=G[2])
    return dict(schema='STRATA_A05_DEV_WEST_NATIVE_CONTOUR_LOT_V1',parcel=parcel,material_family=material,base_raw_sha256=BASE,
        house_raw_sha256=HOUSE,coordinate_scope='X and Z signed numerators / 1000000 cm; Y integer cm',denominator_xz=DEN,
        route_collision_unchanged=True,raw_development_collision_solids=[],physically_admitted_glazing=False,
        raw_door_leaf_or_stair_mesh_replacement=False,opaque=opaque.packet(),translucent=glass.packet(),service_door_reveals=trim.packet(),
        measured_service_portals=reveals,
        translucency_requirement='only draw separate alpha pass with depth testing; no opaque blue plug and no physics claim',
        measured_window_spans=frames,top_partition_visual_caps=len(added_caps),standing_sightline_receipt=views,
        verified_ground_top_plane_cm=y,minimum_native_ground_clearance_cm=str(y-max(extrema)),
        source_ground_floor_exact_support_world_xzy_mixed_cm=[(*p,y) for p in floor['corners_xz_numerator_cm']],
        roof_soffit_world_y_cm=roof['y_range_cm'][0],context='comparison only; untouched HEN3/AGW2 source packet, no browser pass')
def build(raw,tsv,index):
    h=original(raw,tsv,index)
    _,_,_,load=open_ensemble(raw,tsv,index)
    selected=[pick(f,load(f['parcel_id'])[0]) for f in h['houses'] if f['parcel_id'] in TARGET]
    insist(len(selected)==2,'MISSING_NATIVE_CONTOUR_CASE','expected exactly two cases')
    return dict(schema='STRATA_A05_DEV_TWO_WEST_INTERIOR_CONTOURS_V1',houses=selected,unmodified_physics_and_paths=True,
        retains_original_hen3_08da=True,independent_of_browser_playtest=True)
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ('archive','assignments','index'):
        parser.add_argument(name,type=Path)
    a=parser.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.assignments.read_bytes(),a.index.read_bytes())).decode())
