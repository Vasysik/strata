"""Actual heavy-slab apartment overlay. Source geometry and existing stairs stay unchanged."""
import argparse, hashlib, io, json, zipfile
from pathlib import Path
from export_dev_causal_block import open_cluster
from export_dev_heavy_ensemble import Builder, DEN, FLOOR, framework, open_ensemble
from export_dev_exteriors import canonical, check_world_solids, digest, length, positive_overlap
from verify_seam_approaches import require
from verify_seam_profile import Tile

PARCEL="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
BASE="2c61c0e04dc7a8779a68b32972179bf6da5a7b3523c3d740d787c57dc08e7f14"
HEAD=207

def y_intersects(a,b):
    return a[0]<b[1] and b[0]<a[1]

def clear(poly,y,solids,head=HEAD):
    return all(not(y_intersects([y,y+head],s["y_range_cm"]) and positive_overlap(poly,s["corners_xz_numerator_cm"])) for s in solids)

def meshes(builder):
    return {"positions_xzy_cm":builder.vertices,"triangles_with_material":builder.faces,"raw_development_collision_solids":builder.solids}

def build(raw,assignments,index):
    _,_,_,load=open_ensemble(raw,assignments,index)
    draft,kind=load(PARCEL)
    require(kind=="late-stepped-heavy-panel-slab" and hashlib.sha256(canonical(draft)).hexdigest()==BASE,"unexpected actual heavy geometry")
    _,_,sites=open_cluster(raw,assignments)
    site=sites[PARCEL]
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        tile=Tile(z.read("-1_0/nature.bin"),z.read("-1_0/metro.tsv").decode().splitlines()[0].split("\t"))
    dec=draft["decision"]
    require(tile.sha==dec["source_nature_sha256"] and dec["purpose"]=="housing","housing/terrain attribution mismatch")
    du=length(*site["ordered_corners_xz_cm"][:2])
    dv=length(site["ordered_corners_xz_cm"][0],site["ordered_corners_xz_cm"][3])
    lo_u=lambda cm:(1000*cm+du-1)//du
    lo_v=lambda cm:(1000*cm+dv-1)//dv
    root=draft["raw_development_collision_solids"]
    sill=next(s["y_range_cm"][1] for s in root if s["role"]=="supported-slab")
    model=Builder(site,tile)
    rooms,portals,apartments,checks,fixture_notes,walk_checks=[],[],[],[],[],[]
    base_wall="pale-weathered-concrete"
    def signrect(a,v,c,d): return (min(a,c),v,max(a,c),d)
    def wall(u,v,w,t,y,role,material=base_wall):
        model.solid((u,v,w,t),y,y+FLOOR-10,role,material)
    def portal(name, from_id, to_id, wall_u0, wall_u1, v0,v1,y, inward, high_jamb=False):
        require((v1-v0)*dv>=88000,"door is narrower than 88 cm")
        clear_lo=v0+lo_v(8)
        clear_hi=v1-lo_v(4)
        require((clear_hi-clear_lo)*dv>=73000,"door leaves insufficient 73 cm player lane")
        leaf0=v0+2
        leaf1=v1-2
        length_u=(dv*(leaf1-leaf0)+du-1)//du
        hinge=wall_u0 if inward<0 else wall_u1
        far=hinge+inward*length_u
        thick_v=lo_v(3)
        pin_v=leaf1 if high_jamb else leaf0
        open_lo,open_hi=(pin_v,pin_v+thick_v) if high_jamb else (pin_v-thick_v,pin_v)
        closed=Builder(site,tile)
        opened=Builder(site,tile)
        closed.solid((hinge-1,leaf0,hinge+1,leaf1),y+2,y+202,"door-leaf","aged-painted-timber")
        # Angles are explicitly open and closed. The 1cm loose XY sweep
        # envelope is conservative; the runtime must refuse if occupied.
        opened.solid(signrect(hinge,open_lo,far,open_hi),y+2,y+202,"door-leaf","aged-painted-timber")
        sweep=signrect(hinge-inward*2,min(leaf0,open_lo)-2,far+inward*2,max(leaf1,open_hi)+2)
        door_id=digest(b"STRATA/a05-dev-door/v1",{"base":BASE,"key":name})
        portals.append({"door_id":door_id,"name":name,"from":from_id,"to":to_id,"hinge_xz_numerator_cm":framework(site,hinge,pin_v),
                        "xz_denominator":DEN,"y_range_cm":[y+2,y+202],"clear_opening_cm":[(v1-v0)*dv//1000,210],
                        "open_towards_local_u_sign":inward,"opening_angle_degrees":90,"default_state":"open","state_payloads":{"open":meshes(opened),"closed":meshes(closed)},
                        "conservative_sweep_xz_numerator_cm":model.poly(sweep),
                        "interaction_anchor_xz_numerator_cm":framework(site,hinge-inward*lo_u(35),(v0+v1)//2)})
        # Preserve step and stair proof separately. A short clearance
        # strip across the doorway witnesses its usable geometrical gap.
        checks.append((model.poly((wall_u0-lo_u(12),clear_lo,wall_u1+lo_u(12),clear_hi)),y,name))
    def wall_with_opening(u0,u1,start,end,a,b,y,role):
        require(start<a<b<end,"no room for portal jambs")
        wall(u0,start,u1,a,y,role)
        wall(u0,b,u1,end,y,role)
        model.solid((u0,a,u1,b),y+210,y+FLOOR-10,"interior-door-lintel",base_wall)
    for k,(u,v,w,t) in enumerate(dec["plates_local_coordinates"]):
        y=sill+k*FLOOR
        landing="floor-%d-common-landing"%k
        rooms.append({"room_id":landing,"floor":k,"use":"common landing"})
        for sign,outer,wall0,wall1 in [(-1,u+12,365,376),(1,w-12,634,645)]:
            inner=wall0 if sign<0 else wall1
            if abs(outer-inner)*du<305000:
                continue
            unit=f"{k:02d}{'A' if sign<0 else 'B'}"
            cor_w=lo_u(104)
            split=inner+sign*cor_w
            part0,part1=sorted((split,split+sign*9))
            room_edge=split+sign*9
            a,b=v+15,t-15
            if k%2:
                p1=b-9
                p0=p1-lo_v(96)
            else:
                p0,p1=max(a+7,120),min(198,a+112)
            p1=min(p1,p0+lo_v(96))
            wall_with_opening(wall0,wall1,a,b,p0,p1,y,"demising-and-entry-wall")
            portal(unit+"-entry",landing,unit+"-hall",wall0,wall1,p0,p1,y,sign,bool(k%2))
            rooms.append({"room_id":unit+"-hall","floor":k,"use":"unit corridor","clear_width_cm":cor_w*du//1000})
            corr_lo,corr_hi=(a+2,p1-lo_v(4)) if k%2 else (p0+lo_v(7),b-2)
            checks.append((model.poly(signrect(inner+sign*lo_u(8),corr_lo,split-sign*lo_u(8),corr_hi)),y,unit+"-hall"))
            uses=[("living",30,68000,"low-bench",49,110),("bedroom",28,65000,"bed-platform",80,190),("kitchen",22,46000,"sink-and-worktop",57,145),("washroom",20,26000,"wash-basin",48,65)]
            cuts=[a]
            for _,p,*_ in uses: cuts.append(cuts[-1]+p*(b-a)//100)
            cuts[-1]=b
            unit_rooms=[]
            corridor_center=(inner+split)//2
            entrance_v=(p0+p1)//2
            entry_points=[(500,760 if k%2 else 165),(500,entrance_v),(corridor_center,entrance_v)]
            def walk(points,label):
                for (u1,v1),(u2,v2) in zip(points,points[1:]):
                    walk_checks.append((model.poly((min(u1,u2)-lo_u(31),min(v1,v2)-lo_v(31),max(u1,u2)+lo_u(31),max(v1,v2)+lo_v(31))),y,label))
                return [[*framework(site,a0,b0),y] for a0,b0 in points]
            entry_path=walk(entry_points,unit+"-entry-route")
            room_route={}
            for j,(use,_,min_area,fixture,depth_cm,length_cm) in enumerate(uses):
                v0,v1=cuts[j],cuts[j+1]
                start=v0+(0 if j==0 else 8)
                end=v1
                if j: wall(*signrect(room_edge,v0,outer,start),y,"internal-room-partition")
                width=abs(outer-room_edge)*du//1000
                depth=(end-start)*dv//1000
                require(min(width,depth)>=143 and width*depth>=min_area,"room under minimum usable dimensions: "+use)
                room_id=unit+"-"+use
                rooms.append({"room_id":room_id,"floor":k,"use":use,"clear_width_cm":width,"clear_depth_cm":depth,"area_cm2":width*depth,
                              "utility_stack":unit[-1]+"-service-riser" if use in ("kitchen","washroom") else None})
                unit_rooms.append(room_id)
                cent=max(corr_lo+lo_v(33),min(corr_hi-lo_v(33),(start+end)//2))
                doorw=lo_v(88)+1
                e,f=cent-doorw//2,cent+(doorw+1)//2
                guard=lo_v(12)
                require(e>=start+guard and f<=end-guard,"room has no supported internal threshold")
                wall_with_opening(part0,part1,v0,v1,e,f,y,"room-frontage-partition")
                portal(room_id, unit+"-hall",room_id,part0,part1,e,f,y,sign)
                # Functional fixture along the far wall, separated from
                # both the leaves and a clear walking rectangle.
                dep=lo_u(depth_cm)
                f0=start+lo_v(10)
                f1=min(end-lo_v(10),f0+lo_v(length_cm))
                fixture_rect=signrect(outer,f0,outer-sign*dep,f1)
                require((f1-f0)*dv>=1000*length_cm,"programmed fixture does not fit")
                model.solid(fixture_rect,y,y+(45 if use in ("bedroom","living") else 82),fixture,
                            "aged-painted-timber" if use in ("bedroom","living") else "matte-enamel-fixture")
                fixture_notes.append({"room_id":room_id,"purpose":fixture,"nominal_cm":[depth_cm,length_cm],"scope":"modeled fittings; not an observed resident event"})
                if use=="living":
                    sv0,sv1=f1+lo_v(18),f1+lo_v(83)
                    require(sv1<end,"no space for domestic storage")
                    model.solid(signrect(outer,sv0,outer-sign*lo_u(42),sv1),y,y+168,"storage-cupboard","aged-painted-timber")
                    fixture_notes.append({"room_id":room_id,"purpose":"storage-cupboard","nominal_cm":[42,65],"scope":"modeled fittings; not an observed resident event"})
                mid=(e+f)//2
                points=[entry_points[-1],(corridor_center,mid),(room_edge+sign*lo_u(81),mid)]
                room_route[room_id]=walk(points,room_id+"-actual-width-approach")
                walk_lo=room_edge+sign*lo_u(20)
                walk_hi=outer-sign*(dep+lo_u(4))
                clear_rect=signrect(walk_lo,cent-lo_v(22),walk_hi,cent+lo_v(22))
                checks.append((model.poly(clear_rect),y,room_id+"-walkable-middle"))
            apartments.append({"apartment_id":unit,"floor":k,"entrance_from":landing,"rooms":unit_rooms,"entry_waypoints":entry_path,"room_waypoints":room_route})
    static=root+model.solids
    check_world_solids(static)
    opened=[s for p in portals for s in p["state_payloads"]["open"]["raw_development_collision_solids"]]
    closed=[s for p in portals for s in p["state_payloads"]["closed"]["raw_development_collision_solids"]]
    check_world_solids(static+opened)
    check_world_solids(static+closed)
    for poly,y,name in checks+walk_checks: require(clear(poly,y,static+opened),"open room route obstructed: "+name)
    by_name={p["name"]:p for p in portals}
    for poly,y,name in checks:
        if name in by_name:
            require(not clear(poly,y,by_name[name]["state_payloads"]["closed"]["raw_development_collision_solids"]),
                    "closed door does not occlude threshold: "+name)
    for i,leaf in enumerate(opened):
        for j,other in enumerate(closed):
            if i!=j:
                require(not(y_intersects(leaf["y_range_cm"],other["y_range_cm"]) and positive_overlap(
                    leaf["corners_xz_numerator_cm"],other["corners_xz_numerator_cm"])), "mixed door pose overlaps")
    require(len({p["door_id"] for p in portals})==len(portals),"non-unique door identity")
    room_ids={r["room_id"] for r in rooms}
    require(all(p["from"] in room_ids and p["to"] in room_ids for p in portals),"door missing real connected room")
    require(len({(r["floor"],r["room_id"]) for r in rooms})==len(rooms),"duplicated room")
    for p in dec["clearance_rectangles"]:
        require(clear(p["xz_numerator_cm"],p["floor_cm"],model.solids+opened,210),"old stair or landing obstruction")
    basement={"status":"blocked_existing_C1_grade_solids","reason":"Original terrain meets the footing. A continuous underground room needs authoritative excavation, walls and watertight/structural support; keep original stair-through-slab and terrain untouched."}
    body={"schema":"STRATA_A05_DEV_HEAVY_APARTMENTS_V1","parcel_id":PARCEL,"base_raw_sha256":BASE,
          "source_assignment_id":dec["assignment_id"],"source_epoch":dec["source_epoch"],"source_nature_sha256":tile.sha,
          "base_decision_id":dec["decision_id"],"entry_landing_anchor_xzy_numerator_cm": [*framework(site,500,165),sill],
          "window_surfaces":"unchanged exterior; no invented residents",
          "rooms":rooms,"apartments":apartments,"portals":portals,"basement":basement,"fixtures":fixture_notes,
          "static_overlay":meshes(model),"interaction_status":"door leaves typed only; browser transactions untested",
          "proof_scope":"exact prism overlap, room dimensions, 62 cm-wide scripted route clearance and stair/headroom checks; no physics run or building certification"}
    body["content_sha256"]=digest(b"STRATA/a05-dev-apartment-overlay/v1",body)
    return body

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","index"):p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),a.assignments.read_bytes(),a.index.read_bytes())).decode())
