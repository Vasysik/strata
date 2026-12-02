"""Source-bound later 8-storey entrance and stair/lift enclosure DEV overlay."""
import argparse
import hashlib
import math
from fractions import Fraction
from pathlib import Path

from export_dev_historical_archetypes import SourceWorld
from export_dev_exteriors import canonical, digest
from export_dev_heavy_ensemble import Builder, DEN
from export_natural_support import support
from verify_seam_approaches import require
from verify_seam_profile import coords

PARCEL="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
BASE="abc534786f49a915e4dc39bb91e65aceade33d870df4373ef0aba0a12f76952c"
TEXT="https://meganorm.ru/Data2/1/4293823/4293823188.htm"
HISTORICAL_PROFILE="II-L.1-71-1978-change-1979-effective"
BODY=28
HEAD=205

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def assess_profile(edition,calendar_date,levels,top_above_approach_cm,shaft,zone=None,
                   heated=None,coldest5_c=None):
    """Only an opt-in design comparison. Dates are not simulated source epochs."""
    import datetime
    require(edition==HISTORICAL_PROFILE,'unsupported or incompatible rules edition')
    if calendar_date is not None:
        require(isinstance(calendar_date,str) and
                datetime.date(1979,1,1)<=datetime.date.fromisoformat(calendar_date)<datetime.date(1986,7,1),
                'historical date outside bounded 1979 comparison profile')
    require(zone in (None,'I','II','III','IV') and heated in (None,True,False),'unsupported climate inputs')
    lift_gate=levels>=6 and top_above_approach_cm>=1400
    require(not lift_gate or shaft,'height-qualified tower cannot pass without separate lift reserve')
    # Table 12a compares the coldest five days only under a sourced, heated I–III profile.
    vestibule='unresolved-source-climate-and-heating'
    if zone is not None and heated is not None:
        if zone in ('I','II','III') and heated:
            if coldest5_c is None:
                vestibule='single-120cm-required; double-rule-unresolved'
            else:
                require(isinstance(coldest5_c,(int,float)) and math.isfinite(coldest5_c)
                        and coldest5_c<=-20,'temperature outside exact Table 12a bands')
                threshold=16 if coldest5_c==-20 else 12 if coldest5_c>=-25 else 9 if coldest5_c>=-35 else 4 if coldest5_c>=-40 else 1
                vestibule='double-required' if levels>=threshold else 'single-120cm-required'
        else:
            vestibule='heated-I–III-rule-not-triggered; check scoped exceptions separately'
    return {'comparison_only':True,'exact_edition_profile':edition,'calendar_date':calendar_date,
        'rule_source':TEXT,'effective_date_scope':'1979-01-01 through bounded pre-1986 comparison',
        'general_lift_height_signal':lift_gate,'measured_height_proxy_cm':top_above_approach_cm,'lift_height_caveat':'proxy natural/porch, no approved engineered sidewalk datum or climate/altitude exception evidence',
        'vestibule_clause_5_25':vestibule,
        'outer_leaf_clause_5_33':'outward-geometry planned, no closer tested; climatic exception not assumed',
        'stair_clause_5_13_table12_and_5_17':{'min_flight_width_cm':105,'min_landing_cm':120,'max_rise_run':'1:1.75'},
        'lift_clause_4_19':'1.2m landing for 320kgf or 1.4m for 500kgf passenger reference; no rated installation chosen'}

def hit(a,b):
    return all(a[i]<b[i+3] and b[i]<a[i+3] for i in range(3))

def meshes(g):
    return dict(positions_xzy_cm=g.vertices,triangles_with_material=g.faces,raw_development_collision_solids=g.solids)

def model(site,tile,street,other_lots,base):
    require(sha(canonical(base))==BASE and base['archetype']=='late_sectional_recessed',
            'unrecognized later sectional source geometry')
    hand=base['interior_handoff']
    srcpart=base['prototype']
    floors=hand['floor_plates']; L=len(floors)
    require(L==8 and srcpart['levels']==8 and base['source_epoch']==3,
            'unsupported floor count or causal epoch')
    c0,c1,c2,c3=site['ordered_corners_xz_cm']
    require((c1,c2,c3)==((c0[0]+1800,c0[1]),(c0[0]+1800,c0[1]+1500),(c0[0],c0[1]+1500)),
            'unrecognized signed lot axes')
    x,z=c0
    # centimeter local coordinates, exactly decoded from source per-mille reservations
    def uv(rect):
        a,b,c,d=rect
        return (Fraction(a*18,10),Fraction(b*15,10),Fraction(c*18,10),Fraction(d*15,10))
    def xyz(a,b,y):
        return [int((x+a)*DEN),int((z+b)*DEN),y]
    def poly(a,b,c,d):
        return [tuple(xyz(u,v,0)[:2]) for u,v in ((a,b),(c,b),(c,d),(a,d))]
    def box(s):
        uv=[(Fraction(a,DEN)-x,Fraction(b,DEN)-z) for a,b in s['corners_xz_numerator_cm']]
        A,B=zip(*uv)
        y,Y=s['y_range_cm']
        return (min(A),min(B),y,max(A),max(B),Y)
    old=[box(s) for s in srcpart['raw_development_collision_solids']]
    H=floors[0]['floor_y_cm']
    require(all(p['floor_y_cm']==H+285*i and p['deck_thickness_cm']==20 for i,p in enumerate(floors)),
            'unsupported staggered floor datum')
    stair,lift=floors[1]['stair_core_and_lift_opening_local']
    require(lift==hand['lift']['local_lot_uv_per_mille'] and all(f['stair_core_and_lift_opening_local']==[stair,lift]
             for f in floors[1:]),'missing vertically continuous stair/lift reserve')
    a,b,c,d=uv(stair)
    l,m,r,t=uv(lift)
    require((a,b,c,d)==(729,168,1071,585) and (l,m,r,t)==(Fraction(5517,5),180,Fraction(6417,5),396),
            'core not supported by this rectangular stair grammar')
    native_g=tile.ground(*site['road_attachment_xz_cm'])[0]
    profile=assess_profile(HISTORICAL_PROFILE,None,L,floors[-1]['floor_y_cm']-native_g,lift)
    pos=Builder(site,tile)
    added=[]
    doors=[]
    locked=[]
    def prism(rect,y,Y,role,material='late-rough-stair-concrete',state=None):
        require(rect[0]<rect[2] and rect[1]<rect[3] and y<Y,'invalid sectional prism')
        pp=poly(*rect)
        candidate=(rect[0],rect[1],y,rect[2],rect[3],Y)
        if state is None:
            require(not any(hit(candidate,q) for q in old) and not any(hit(candidate,q) for q,_ in added),
                    'sectional structure intersects source: '+role)
            added.append((candidate,role))
            pos.absolute(pp,y,Y,role,material)
        else:
            state.absolute(pp,y,Y,role,material)
        return candidate
    def hinged(name,A,C,B,y,sign,material):
        a,b=sorted((B,B+sign*(C-A-10)))
        closed,opened=Builder(site,tile),Builder(site,tile)
        out=prism((A+5,B-2,C-5,B+2),y,y+206,'door-leaf',material,closed)
        op=prism((A+5,a,A+9,b),y,y+206,'door-leaf',material,opened)
        doors.append(dict(name=name,door_id=digest(b'STRATA/a05-late-sectional-door/v1',{'base':BASE,'door':name}),
             closed_only=False,default='open',open_towards_local_v_sign=sign,
             interaction_anchor=xyz((A+C)/2,B-sign*44,y),fixed_states={'closed':meshes(closed),'open':meshes(opened)}))
        return out,op

    outer=hand['actual_entry'][0]
    a0,b0,a1,b1=uv(outer['local_rect'])
    require(b0==150 and b1==168 and a0<844<956<a1 and outer['y_cm']==[H,H+218],
            'source façade entrance does not authorize leaf')
    # Outer source panel/lintel remain completely untouched. Fixed reveals narrow
    # an already existing source aperture; no bearing hole is cut.
    prism((a0,151,844,167),H,H+218,'external-door-fixed-reveal','late-weathered-painted-steel')
    prism((956,151,a1,167),H,H+218,'external-door-fixed-reveal','late-weathered-painted-steel')
    outer_closed,outer_open=hinged('outer-entry',844,956,159,H,-1,'late-weathered-painted-steel')

    core_start,turn=232,462
    left,right,spine,edge=839,851,961,973
    for i,f in enumerate(floors[1:],1):
        y=f['floor_y_cm']
        for rect,role in (((a,b,c,core_start),'sectional-forelanding-infill'),
                          ((spine,core_start,c,d),'sectional-side-landing-infill')):
            prism(rect,y-20,y,role)
    top=floors[-1]['floor_y_cm']+265
    prism((left,core_start,right,turn),H,top,'stair-supported-central-spine')
    for f in floors:
        y=f['floor_y_cm']
        prism((711,core_start,a,d),y,y+265,'stair-modeled-end-bearing-wall')
        prism((a,d,spine,d+12),y,y+108,'stair-open-edge-guard')
    routes=[]
    for i,f in enumerate(floors[:-1]):
        y=f['floor_y_cm']
        a_mid=(a+left)//2
        b_mid=(right+spine)//2
        path=[(900,200,y,'front-landing'),(a_mid,200,y,'front-landing'),
              (a_mid,228,y,'front-landing')]
        for j in range(7):
            v=core_start+(turn-core_start)*j//7
            V=core_start+(turn-core_start)*(j+1)//7
            Y=y+285*(j+1)//16
            prism((a,v,left,V),max(y,Y-22),Y,'load-modeled-stair-tread')
            path.append((a_mid,(v+V)//2,Y,'stair-up-a'))
        prism((a,turn,spine,d),y+142-22,y+142,'load-modeled-intermediate-landing')
        path.extend([(a_mid,507,y+142,'same-intermediate-landing'),(b_mid,507,y+142,'same-intermediate-landing')])
        for j in range(7):
            V=turn-(turn-core_start)*j//7
            v=turn-(turn-core_start)*(j+1)//7
            Y=y+285*(j+9)//16
            prism((right,v,spine,V),max(y,Y-22),Y,'load-modeled-stair-tread')
            path.append((b_mid,(v+V)//2,Y,'stair-up-b'))
        path.extend([(b_mid,219,y+285,'upper-front-landing'),(b_mid,200,y+285,'upper-front-landing'),
                     (900,200,y+285,'upper-front-landing')])
        routes.append(path)
    # Continuous non-bearing septum protects the side passage from the open flights.
    # An intentional through aperture in an interior partition is separate from the exterior leaf.
    for i,f in enumerate(floors):
        y=f['floor_y_cm']
        prism((spine,core_start,edge,d),y,y+265,'nonbearing-stair-side-septum','late-console-enamel')
    inner_u,inner_U=986,1084
    prism((edge,247,inner_u,257),H,H+265,'interior-lobby-jamb','late-console-enamel')
    prism((inner_U,247,1094,257),H,H+265,'interior-lobby-jamb','late-console-enamel')
    prism((1094,168,l,396),H,H+265,'interior-lobby-enclosing-return','late-console-enamel')
    prism((inner_u,247,inner_U,257),H+213,H+265,'interior-lobby-lintel-nonbearing','late-console-enamel')
    inner_closed,inner_open=hinged('interior-lobby-door',inner_u,inner_U,252,H,1,'late-console-enamel')

    # Shaft threshold at the rear face of the signed reserve. The landing plate
    # rear of it is retained source geometry. No opening into an unprotected shaft.
    for i,f in enumerate(floors):
        y=f['floor_y_cm']; Y=y+265
        wall=16
        sidewalls=((l,m,l+wall,t),(r-wall,m,r,t),(l+wall,m,r-wall,m+wall))
        for rect in sidewalls:
            prism(rect,y if i==0 else y-20,Y,'lift-shaft-bearing-enclosure','late-rough-stair-concrete')
        if i:
            prism((l+wall,t-wall,r-wall,t),y-20,y,'lift-shaft-floor-collar')
        A,C=l+36,r-36
        prism((l+wall,t-wall,A,t),y,Y,'lift-threshold-bearing-jamb')
        prism((C,t-wall,r-wall,t),y,Y,'lift-threshold-bearing-jamb')
        prism((A,t-wall,C,t),y+211,Y,'lift-shaft-bearing-lintel')
        # Separate closed collision leaf; no synthesized usable alternative.
        panel=Builder(site,tile)
        q=prism((A,t-9,C,t-5),y,y+211,'locked-lift-landing-panel','late-faded-lift-enamel',panel)
        require(not any(hit(q,p) for p in old) and not any(hit(q,p) for p,_ in added),
                'closed shaft panel intersects frame')
        added.append((q,'locked-lift-landing-panel'))
        locked.append(q)
        doors.append(dict(name=f'{i:02d}-lift-landing-door',
             door_id=digest(b'STRATA/a05-late-sectional-door/v1',{'base':BASE,'lift_floor':i}),
             closed_only=True,default='closed-unavailable',fixed_states={'closed':meshes(panel)}))
    require(t+140<d+50,'landing apron not inside connected intended depth')
    apron=(l,t,r,t+140)
    for i,f in enumerate(floors):
        y=f['floor_y_cm']
        require(sum(max(0,min(apron[2],q[3])-max(apron[0],q[0]))*
                    max(0,min(apron[3],q[4])-max(apron[1],q[1])) for q in old if q[5]==y)
                ==(r-l)*140,
                'lift standing apron is not continuously backed by source deck')
        require(hit((1193-BODY,t-52,y,1193+BODY,t+32,y+HEAD),locked[i]),
                'lift door cannot seal its actual shaft threshold')
    lift_routes=[]
    for i,f in enumerate(floors):
        y=f['floor_y_cm']
        lift_routes.append([(900,200,y,'front-landing'),(1035,200,y,'elbow-foyer'),
             (1035,627,y,'shared-rear-landing'),(1193,627,y,'lift-approach'),
             (1193,455,y,'stand-before-locked-lift')])

    # Exact street verge orientation. Keep outside the authored carriageway,
    # use existing native approach (no terrain cut) and exclude other parcels.
    u0,v0=site['road_attachment_xz_cm'][0]-x,site['road_attachment_xz_cm'][1]-z
    require(u0==900 and v0<0,'source approach not aligned')
    sa,sb=map(coords,street[5].split(';'))
    require(sa[1]==sb[1]==z+v0,'source street not perpendicular to building approach')
    toe=v0+int(street[4])//2+6
    toe_y,wet=tile.ground(x+900,z+toe)
    count=(H-toe_y+14)//15
    require(not wet and 4<=count<=10 and (150-toe)//count>=29,
            'insufficient supported signed frontage approach')
    road_path=[(900,toe,toe_y,'native-road-edge')]
    for i in range(count):
        vv=toe+(150-toe)*i//count
        VV=toe+(150-toe)*(i+1)//count
        Y=toe_y+(H-toe_y)*(i+1)//count
        p=poly(850,vv,950,VV)
        from export_dev_exteriors import positive_overlap
        low,high,wet,area=support(tile,[(Fraction(K,DEN),Fraction(P,DEN)) for K,P in p])
        require(not wet and area>0 and high<=Y+1 and not any(positive_overlap(p,k) for k in other_lots),
                'unsupported frontage step or neighboring parcel contact')
        prism((850,vv,950,VV),math.floor(low)-4,Y,'source-verge-stoop-tread')
        road_path.append((900,(vv+VV)//2,Y,'source-verge-stoop-tread'))
    road_path.extend([(900,180,H,'outer-threshold'),(900,200,H,'elbow-foyer')])

    model_walls=old+[q for q,_ in added]
    for q in (outer_closed,outer_open,inner_closed,inner_open):
        require(not any(hit(q,p) for p in model_walls),'hinged leaf hits source or partition')
    solids=model_walls+[outer_open,inner_open]
    traversable_tops={q for q,tag in added if tag in
        ('load-modeled-stair-tread','source-verge-stoop-tread','load-modeled-intermediate-landing','sectional-forelanding-infill')}
    def proof(path):
        for u,v,y,tag in path:
            require(tag=='native-road-edge' or any(a<=u<=U and b<=v<=V and Y==y for a,b,_,U,V,Y in model_walls),
                    f'unsupported route waypoint {tag} {u},{v},{y}')
        for (u,v,y,k),(U,V,Y,K) in zip(path,path[1:]):
            Y0=max(Y,y)
            p=(min(u,U)-BODY,min(v,V)-BODY,Y0,max(u,U)+BODY,max(v,V)+BODY,Y0+HEAD)
            require(abs(Y-y)<=18 and not any(hit(p,q) and not (q in traversable_tops and q[5]-Y0<=18) for q in solids),
                 f'sectional swept route blocked: {k} {u},{v} {K} {U},{V} {y},{Y} {[q for q in solids if hit(p,q)][:5]}')
    for p in [road_path,*routes,*lift_routes]:
        proof(p)
    require(hit((872,125,H,928,190,H+HEAD),outer_closed) and hit((1007,222,H,1063,285,H+HEAD),inner_closed),
            'distinct closed entrance boundaries do not block expected routes')

    def wires(p):return [xyz(a,b,y)+[label] for a,b,y,label in p]
    out=dict(schema='STRATA_A05_DEV_LATE_SECTIONAL_CORE_V1',source_raw_sha256=BASE,parcel_id=PARCEL,
        source_epoch=base['source_epoch'],source_assignment_id=base['assignment_id'],
        source_terrain_sha256=tile.sha,original_shell_retained=True,
        continuing_vertical_connections=len(routes),stairs={'flights_per_level':2,'width_cm':110,
                 'whole_intermediate_landing_depth_cm':int(d-turn),'step_heights_cm':[17,18],
                 'modeled_continuous_spine_ground_contact':True},
        rooms_scope='common entrance and vertical circulation only; no apartment dates/room program assigned',
        classification={'retained_original':'serial facade panels, lintels, original base and roof and cut upper plates',
                        'load_modeled':'internal central spine, paired treads and landing, shaft enclosure and lintels',
                        'nonbearing':'inner lobby door reveal, stair side septa'},
        doors=doors,geometry=meshes(pos),road_and_forecourt=wires(road_path),
        stair_routes=[wires(p) for p in routes],locked_lift_landing_routes=[wires(p) for p in lift_routes],
        climate_lobby={'built_boundaries':['outer-entry','interior-lobby-door'],'shape':'elbow foyer plus separated side access to lift lobby; stairs branch from foyer',
           'not_climate_vestibule':True,'straight_head_depth_before_stairs_cm':core_start-168,
           'blocker':'AUTHENTIC_CLIMATE_HEATING_SCOPE_AND_120CM_STRAIGHT_VESTIBULE_UNPROVEN'},
        lift={'measured_clear_shaft_cm':[int(r-l-32),int(t-m-32)],'landing_depth_geometry_cm':140,
              'bottom_slab_roof_intact':True,'landing_panel_count':8,'live':False,
              'close_contract':'select exactly one mesh/solid from each fixed door record; no static duplicate panel',
              'pit':{'status':'BLOCKED_UNPROVEN_GROUND_CUT_AND_SUBSURFACE_WATER'},
              'overhead':{'measured_floor_to_roof_soffit_cm':265,
                'status':'BLOCKED_NO_EQUIPMENT_ENVELOPE_OR_AUTHORIZED_ROOF_MODIFICATION'}},
        historical_profile=profile,numerator_denominator_xz=DEN,
        approach_first_step_scope='source-aligned dry verge, not altered public carriageway',
        gameplay_admitted=False)
    out['content_sha256']=digest(b'STRATA/a05-late-sectional-core/v1',out)
    return out

def build(raw,tsv):
    source=SourceWorld(raw,{(-1,0):tsv})
    base=source.load(-1,0,PARCEL)
    tile,_,_,street,events,home=source.source(-1,0)
    site=next(r for r in source.world.sites(*home[PARCEL])['sites'] if r['parcel_id']==PARCEL)
    _,_,_,_,buckets,_,_=source.world.region(-1,0)
    other=[[(x*DEN,z*DEN) for x,z in map(coords,r[7].split(';'))]
           for batch in buckets.values() for r in batch if r[2]!=PARCEL]
    return model(site,tile,street[events[PARCEL][3]],other,base)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive',type=Path)
    p.add_argument('assignments',type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.assignments.read_bytes())).decode())
