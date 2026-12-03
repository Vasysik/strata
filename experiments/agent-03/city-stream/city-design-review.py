#!/usr/bin/env python3
"""Read-only preflight of actual A04 chooser output and rail-terminal proposal.

No replacement A05 generator: support extents are the selected dimensions under
A05 placement convention; stepped access is a source-formula audit, not emitted
building solids. Original city/runtime remain exact inputs. The additional
A04 handoff was produced despite a strict adapter-format failure, not accepted.
"""
import csv
import importlib.util
import json
import math
import sys
import zipfile
from pathlib import Path

spec=importlib.util.spec_from_file_location("engineering",Path(__file__).with_name("city-engineering.py"))
eng=importlib.util.module_from_spec(spec)
spec.loader.exec_module(eng)

DESIGN_ZIP="1a6236ea6e66b24235c59e5d9f421465536ddce4eb99e2bf4ce47e402f5e9680"
DESIGN_SHA="d7febb6aeb0c09bdc5192dfd6ba35c753b40d75b6cfd7bdbe361c2818e037a7c"
DESIGN_SOURCE="4e6ba8f62e7b3b35c168e2a35622126c60611c05"
A05_SOURCE="cf7c8905eaa823e820ca3a3ed2eb7f818c8df1f4"


def length(a,b):
    return abs(a[0]-b[0])+abs(a[1]-b[1])


def rectangle(points):
    x,z=zip(*points)
    return [min(x),min(z),max(x),max(z)]


def path_segments(path):
    return list(zip(path,path[1:]))


def rect_gap(a,b):
    dx=max(0,a[0]-b[2],b[0]-a[2])
    dz=max(0,a[1]-b[3],b[1]-a[3])
    return math.isqrt(dx*dx+dz*dz)


def expanded(a,b,margin):
    r=eng.bounds(a,b)
    return [r[0]-margin,r[1]-margin,r[2]+margin,r[3]+margin]


def path_surface(natural,path,width):
    """Actual source-triangle surface along a proposed reservation width."""
    rects={str(i):eng.bounds(a,b,width//2) for i,(a,b) in enumerate(path_segments(path))}
    points=[]
    for a,b in path_segments(path):
        run=length(a,b)
        assert run>0 and run%1000==0
        dx=(b[0]-a[0])//run
        dz=(b[1]-a[1])//run
        points.extend((a[0]+s*dx,a[1]+s*dz) for s in range(0,run,1000))
    points.append(tuple(path[-1]))
    samples=[natural.point(p) for p in points]
    mesh,_=natural.mesh(rects,points)
    grade=0
    for f in mesh["faces"]:
        x,z=f["cell_cm"]
        a,b,c,d=[natural.grid[v] for v in ((x,z),(x+1000,z),(x,z+1000),(x+1000,z+1000))]
        dx,dz=(b-a,c-a) if f["half"]==0 else (d-c,d-b)
        k=dx*dx+dz*dz
        root=math.isqrt(k)
        grade=max(grade,root+(root*root!=k))
    return {"path_cm":samples,"length_cm":sum(length(a,b) for a,b in path_segments(path)),"width_assumption_cm":width,"centerline_slope_permille":natural.path(samples),"full_strip_slope_bound_permille":grade,"mesh":mesh}


def read_design(path,base):
    assert eng.sha(path.read_bytes())==DESIGN_ZIP
    with zipfile.ZipFile(path) as z:
        receipt={line.split()[1].removeprefix("./"):line.split()[0] for line in z.read("SHA256SUMS").decode().splitlines()}
        assert len(receipt)==18 and all(eng.sha(z.read(n))==h for n,h in receipt.items())
        assert z.read("source-sha.txt").decode().strip()==DESIGN_SOURCE
        assert z.read("designs.tsv")==z.read("repeat.tsv")
        assert z.read("choose-fmt.log") # Preserve the upstream strict failure.
        raw=z.read("city.json")
        assert eng.sha(raw)==DESIGN_SHA
        d=json.loads(raw)
        proposal=json.loads(z.read("rail-proposal.json"))
        summary=json.loads(z.read("handoff-summary.json"))
        assert d["rail_proposal"]==proposal and summary["chooser_status"]=={"PASS":66}
    assert d["canonical_world"] is False and d["source_city_sha256"]==eng.CITY_SHA
    assert d["rail_cm"]==base["rail_cm"] and d["trunk_cm"]==base["trunk_cm"]
    assert d["events"]==base["events"]
    return d,proposal


def main():
    cp,rp,dp,out=map(Path,sys.argv[1:5])
    natural=eng.Natural(rp)
    base=eng.read_city(cp,natural)
    d,proposal=read_design(dp,base)
    base_lots={l["id"]:l for t in base["frames"][-1]["towns"] for l in t["lots"]}
    base_roads={r["id"]:r for t in base["frames"][-1]["towns"] for r in t["streets"]}
    lots={l["id"]:l for t in d["frames"][-1]["towns"] for l in t["lots"]}
    assert len(lots)==63 and set(lots)==set(base_lots)
    supports=[]
    rows=[]
    for k,l in sorted(lots.items()):
        old=base_lots[k]
        for field in ("footprint_cm","entrance_cm","approach_cm","street","building","event","grade_delta_cm"):
            assert l[field]==old[field]
        assert l["design_status"]=="PASS" and l["grade_delta_cm"]==0
        design=l["design"]
        w=design["width_cm"]*design["sections"]
        depth=design["depth_cm"]
        assert w>0 and depth>0
        x,y,z=l["parcel_boundary_entrance_cm"]
        start=l["approach_cm"][0]
        dx=(x>start[0])-(x<start[0])
        dz=(z>start[2])-(z<start[2])
        assert abs(dx)+abs(dz)==1
        # A05 district placement uses 400cm setback and centers the width
        # on the road-facing boundary. Do not change their selected design.
        def point(s,t):
            return (x+dx*s-dz*t,z+dz*s+dx*t)
        def localrect(s0,s1,t0,t1):
            return rectangle([point(s,t) for s in (s0,s1) for t in (t0,t1)])
        half=w//2
        footprint=localrect(400,400+depth,-half,w-half)
        assert eng.contains(l["footprint_cm"],footprint[:2]) and eng.contains(l["footprint_cm"],footprint[2:])
        contact,_=natural.mesh({k:footprint})
        assert contact["area_cm2"]==w*depth
        h=[v[1] for v in contact["vertices_x_y1000_z_cm"]]
        lo,hi=min(h),max(h)
        floor=l["foundation_floor_request_cm"]
        assert floor==max(l["grade_max_cm"],y)
        # Exact current A05 foundation-bottom expression, not a local
        # replacement solid generator. Entire footprint is covered.
        bottom=min(l["grade_min_cm"],floor-60)
        assert bottom*1000<=lo<=hi<=floor*1000
        # Audit the current A05 approach_steps height formula using the
        # actual selected dimensions and its source-specific slab width.
        # Hall/utility slab is 300cm; residential slab spans width+200cm.
        slab_half=150 if design["kind"] in ("Civic","Industrial") else half+100
        slab_other=150 if design["kind"] in ("Civic","Industrial") else w-half+100
        rise=floor-y
        assert 0<=rise<=120
        count=(rise+9)//10+1
        steps=[]
        for i in range(count):
            s0=400*i//count;s1=400*(i+1)//count
            top=min(floor,y+i*10)
            rect=localrect(s0,s1,-slab_half,slab_other)
            assert eng.contains(l["footprint_cm"],rect[:2]) and eng.contains(l["footprint_cm"],rect[2:])
            mesh,_=natural.mesh({k:rect})
            hh=[v[1] for v in mesh["vertices_x_y1000_z_cm"]]
            steps.append({"bounds_cm":rect,"top_cm":top,"min_natural_y1000_cm":min(hh),"max_natural_y1000_cm":max(hh),"terrain_above_step_y1000_cm":max(0,max(hh)-top*1000),"source_tile_hashes":mesh["source_tile_hashes"]})
        max_buried=max(s["terrain_above_step_y1000_cm"] for s in steps)
        rows.append({"parcel":k,"building":l["building"],"construction":l["construction"],"kind":design["kind"],"footprint_cm":footprint,"width_cm":w,"depth_cm":depth,"floor_request_cm":floor,"foundation_bottom_formula_cm":bottom,"support_min_y1000_cm":lo,"support_max_y1000_cm":hi,"floor_clearance_y1000_cm":floor*1000-hi,"bottom_embed_y1000_cm":lo-bottom*1000,"step_count":count,"step_max_terrain_above_top_y1000_cm":max_buried,"step_partial_burial":max_buried>0,"source_tile_hashes":contact["source_tile_hashes"],"actual_solids_verified":False})
        supports.append({"parcel":k,"building":l["building"],"mesh":contact,"source_step_formula_audit":steps})
    # Rail proposal is from actual A04 output, not a local path search.
    retained=proposal["retained_rail_cm"]
    old=base["rail_cm"]
    i=old.index(retained[0]);j=old.index(retained[-1])
    assert old[i:j+1]==retained and proposal["retired_west_tail_cm"]==old[:i+1] and proposal["retired_east_tail_cm"]==old[j:]
    west=proposal["west_transfer_trunk_cm"];east=proposal["east_transfer_trunk_cm"]
    trunk=base["trunk_cm"]
    assert west==trunk[:trunk.index(retained[0])+1] and east==trunk[trunk.index(retained[-1]):]
    # Provisional 8m rail reservation, including square endcaps; exact
    # distance to the already emitted full 8m city road strips.
    rail_res=[expanded(a,b,400) for a,b in path_segments(retained)]
    road_rects={k:eng.bounds(r["a_cm"],r["b_cm"],400) for k,r in base_roads.items()}
    local_gaps={k:min(rect_gap(rect,rr) for rr in rail_res) for k,rect in road_rects.items()}
    assert min(local_gaps.values())>0
    local_conflicts=[k for k,g in local_gaps.items() if not g]
    coincidence=[]
    for i,(a,b) in enumerate(path_segments(retained)):
        for j,(c,e) in enumerate(path_segments(trunk)):
            hit=eng.intersect(a,b,c,e)
            if hit:
                kind,seg=hit
                coincidence.append({"rail_segment":i,"trunk_segment":j,"kind":kind,"xz_cm":seg,"shared_length_cm":length(*seg),"natural_y1000_cm":[natural.numerator(*p) for p in seg]})
    transfer={"west":path_surface(natural,west,800),"east":path_surface(natural,east,800)}
    rail=path_surface(natural,retained,800)
    # Transfer strips share their endpoint with rail reservation by design.
    # No terminal/station/pedestrian transition geometry was provided.
    summary={"selected_building_footprints":len(rows),"selected_footprint_area_cm2":sum(r["width_cm"]*r["depth_cm"] for r in rows),"selected_support_triangles":sum(len(r["mesh"]["faces"]) for r in supports),"floor_below_natural":sum(r["floor_clearance_y1000_cm"]<0 for r in rows),"foundation_bottom_above_natural":sum(r["bottom_embed_y1000_cm"]<0 for r in rows),"min_foundation_embed_y1000_cm":min(r["bottom_embed_y1000_cm"] for r in rows),"step_partial_burial_lots":sum(r["step_partial_burial"] for r in rows),"max_step_partial_burial_y1000_cm":max(r["step_max_terrain_above_top_y1000_cm"] for r in rows),"retained_rail_length_cm":rail["length_cm"],"rail_local_street_conflicts_at_provisional_8m_width":len(local_conflicts),"min_local_road_to_rail_reservation_gap_cm":min(local_gaps.values()),"rail_centerline_slope_permille":rail["centerline_slope_permille"],"rail_full_strip_slope_bound_permille":rail["full_strip_slope_bound_permille"],"trunk_rail_overlap_length_cm":sum(h["shared_length_cm"] for h in coincidence if h["kind"]=="overlap"),"trunk_rail_overlap_pairs":sum(h["kind"]=="overlap" for h in coincidence),"west_transfer_length_cm":transfer["west"]["length_cm"],"east_transfer_length_cm":transfer["east"]["length_cm"],"west_transfer_slope_permille":transfer["west"]["full_strip_slope_bound_permille"],"east_transfer_slope_permille":transfer["east"]["full_strip_slope_bound_permille"],"physical_foundation_solids_verified":0,"physical_rail_crossings_verified":0,"natural_grade_changes":0}
    out.mkdir(parents=True,exist_ok=False)
    context={"source_world":eng.WORLD,"canonical_world":False,"source_city_sha256":eng.CITY_SHA,"source_runtime_zip_sha256":eng.RUNTIME_ZIP,"design_zip_sha256":DESIGN_ZIP,"design_city_sha256":DESIGN_SHA,"design_source":DESIGN_SOURCE,"design_strict_status":"FAIL_FORMATTING; actual 66/66 chooser PASS and repeat bytes match","a05_source_formula":A05_SOURCE,"scope":"Selected actual A04/A05 chooser footprints and A05 source-formula preflight; no compiled A05 final solids or rail clearance acceptance."}
    eng.dump(out/"review.json",{"context":context,"lots":rows,"rail_local_clearance_cm":local_gaps,"trunk_rail_contacts":coincidence,"rail_proposal":proposal,"summary":summary})
    eng.dump(out/"selected-support.json",supports)
    eng.dump(out/"transfer-surfaces.json",transfer)
    eng.dump(out/"retained-rail-reservation.json",rail)
    eng.dump(out/"summary.json",summary)
    eng.dump(out/"SHA256SUMS.json",{p.name:eng.sha(p.read_bytes()) for p in sorted(out.iterdir())})
    print(json.dumps(summary,indent=2,sort_keys=True))


if __name__=="__main__":
    main()
