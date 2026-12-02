"""Source-bound fictional heat-role and protected corridor audit. No infrastructure build."""
import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

from audit_lot_assignments import verify
from export_dev_adjacent_source import World
from export_dev_exteriors import BytesTable,canonical,digest
from export_dev_local_alignment import positive
from export_natural_support import support
from verify_seam_approaches import parse,require
from verify_seam_profile import coords

ASSIGN="941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63"
ROSTER="188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3"
OLD_NEG="c6ccc77482d5ef5cf3e61def466d161a6d2293aef5dfa14cc50e05c2a2f59cd6"
OLD_SOURCE="1708086dff7b12dac2742b403140db79e84f4211"
STOCK_ROLES={"housing","workshop","public"}
KNOWN={"home":"6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f",
       "shop":"71ab8c04e5db478272283b82559afe6ff28ab5486a442e08a3287897d3e4e045"}


def sha(b):return hashlib.sha256(b).hexdigest()


def rect(a,b,c,d):
    return [(a,b),(c,b),(c,d),(a,d)]


def squared(a,b):return sum((x-y)**2 for x,y in zip(a,b))


def frontage(row):return list(map(coords,row[8].split(";")))


def pair(atoms,assign,eligible):
    found=[]
    ws=[r for r in atoms if r[5]=="workshop" and r[2] in eligible]
    hs=[r for r in atoms if r[5]=="housing" and r[2] in eligible]
    for home in hs:
        h=assign[home[2]]
        # Later strong residential demand selects surveys only; capacity
        # units are neither actual residents nor simulated heat load.
        if int(h[6])<3 or int(h[11])<100 or int(h[9])-int(h[10])<int(h[11]):continue
        for shop in ws:
            e=assign[shop[2]]
            if home[3]!=shop[3] or int(e[6])>int(h[6]):continue
            r,p=frontage(home);s,q=frontage(shop)
            if r!=s or any(x+y!=2*z for x,y,z in zip(p,q,r)):continue
            if (p[0]==q[0])==(p[1]==q[1]):continue
            found.append((squared(p,q),home[2],shop[2],home,shop))
    require(found,"no actual opposed native street lead")
    return min(found,key=lambda r:r[:3])[3:]


def water_hits(water,poly):
    # Exact published standing-water triangles plus conservative exclusion
    # for any contained channel AABB. This does not model groundwater.
    vs=[(Fraction(int(a),int(d)),Fraction(int(b),int(d))) for a,b,d,_ in water["vertices_rational_cm"]]
    return (any(positive(poly,[vs[i],vs[j],vs[k]]) for i,j,k,*_ in water["triangles"]) or
            any(positive(poly,rect(min(x,X)-1,min(z,Z)-1,max(x,X)+1,max(z,Z)+1))
                for x,_,z,X,__,Z,*_ in water["channel_edges"]))


def build(raw,assignments,ensemble):
    require(sha(assignments)==ASSIGN and sha(ensemble)==ROSTER,"wrong native utility input")
    world=World(raw)
    tile,context,plan,streets,_,_,_=world.region(-1,0)
    table=world.archive.read("-1_0/metro.tsv")
    verify(BytesTable(table),BytesTable(assignments))
    rows=parse(table)[4]
    kind_counts=Counter(k for s in table.decode().splitlines() if (k:=s.split("\t")[0]))
    roles=Counter(r[5] for r in rows["L"])
    require(set(roles)==STOCK_ROLES and set(kind_counts)==set("H G C E D F S L X P Q M".split()),
            "new native supply/role data requires explicit reviewed schema")
    ev={r[2]:r for line in assignments.decode().splitlines()[1:] if (r:=line.split("\t"))}
    roster={r["parcel_id"]:r for r in json.loads(ensemble)["parcels"]}
    home,shop=pair(rows["L"],ev,roster)
    require([home[2],shop[2]]==[KNOWN["home"],KNOWN["shop"]],
            "known negative survey lead changed; do not silently reuse corridor")
    r,p=frontage(home);s,q=frontage(shop)
    w=streets[home[3]]
    require(w[2]==shop[3] and int(w[4])==800 and p[0]==q[0]==r[0] and p[1]>r[1]>q[1],
            "not exact original sealed-sleeve geometry")
    x,z=r
    half=90
    z0,z1=z-375,z+375
    # The geometrical 7.5m protected envelope is existing negative evidence
    # from 1708086…, not permission to uncork it or zero-grade a continuation.
    central=rect(x-half,z0,x+half,z1)
    lo,hi,wet,area=support(tile,central)
    water=json.loads(world.archive.read("-1_0/water.json"))
    require(not wet and area==2*180*750 and not water_hits(water,central),"existing reserved sleeve source changed")
    old_floor=math.floor(lo)-135-210-20
    caps=[]
    for mouth,cap,parcel in ((p,z1,home),(q,z0,shop)):
        y,wet=tile.ground(*mouth)
        n=math.ceil(Fraction(y-old_floor,17))
        failure=max(0,(n-1)*29+180-abs(mouth[1]-cap))
        caps.append({"native_lot_frontage_xz_cm":mouth,"parcel_id":parcel[2],
                    "native_ground_cm":y,"surface_wet_flag":wet,"existing_sealed_cap_z_cm":cap,
                    "drop_to_old_sleeve_floor_cm":y-old_floor,"old_people_stair_run_deficit_cm":failure,
                    "equipment_port_height_cm":None,"port_defined":False})
    require([a["old_people_stair_run_deficit_cm"] for a in caps]==[280,106],
            "old negative elevation result changed")
    # At-grade comparison is only a dry planning envelope, *not* usable as
    # a floor-laid street connection. No flyover or frontage expansion is
    # inferred from a dry surface.
    surface=rect(x-60,q[1],x+60,p[1])
    sur_lo,sur_hi,sur_wet,_=support(tile,surface)
    surface_wet=sur_wet or water_hits(water,surface)
    def endpoint(row,role):
        e=ev[row[2]]
        return {"source_id":row[2],"assignment_id":e[1],"epoch":int(e[6]),"native_role":e[7],
                "source_raw_capacity":int(e[11]),"source_raw_unmet_before":int(e[9])-int(e[10]),
                "existing_source_shell_sha256":roster[row[2]]["raw_sha256"],
                "thermal_endpoint_state":role}
    out={"schema":"STRATA_A00_DEV_HEAT_SOURCE_GATE_V1","source_context":context,
         "source_nature_sha256":tile.sha,"source_metro_sha256":plan,"archive_sha256":sha(raw),
         "source_assignment_sha256":ASSIGN,"native_row_counts":dict(kind_counts),"native_purpose_counts":dict(roles),
         "prior_utility_survey_commit":OLD_SOURCE,"prior_negative_receipt_content_sha256":OLD_NEG,
         "opposed_source_lead":[endpoint(home,"housing_no_typed_heat_demand"),endpoint(shop,"workshop_not_a_boiler")],
         "original_street_id":home[3],"unchanged_road_width_cm":800,
         "branches":{
             "buried":{"status":"blocked_sealed_no_supply_or_signed_ports_and_subsurface_inputs",
                       "original_reserved_street_envelope_xz_cm":central,"existing_reserved_length_cm":750,
                       "pledged_cover_cm":str(lo-(old_floor+230)),"floor_y_cm":old_floor,
                       "elevation_and_port_screen":caps,"groundwater_verified":False},
             "above_grade":{"status":"blocked_no_port_height_or_supported_right_of_way",
                            "source_at_grade_surface_range_cm":[str(sur_lo),str(sur_hi)],
                            "native_dry_comparison_only":not surface_wet,
                            "carriageway_would_be_crossed":True,
                            "ground_pipe_or_pedestrian_passage_generated":False}},
         "branch_choice":"none_admitted; preserve both old blockers and at-grade original terrain",
         "missing_native_thermal_inputs":["authored functioning boiler and commissioned epoch with available raw simulated supply",
                         "authenticated residence load/balance and operation overlap with supply",
                         "approved source and receiver equipment sockets and elevation records",
                         "utility owner/clearance and dry subsurface support for buried branch",
                         "independently authorized above-grade street clearance, support and occupied path if that branch used"],
         "connected_heating_links":0,"new_geometry_or_excavation":False,
         "scope":"original fictional planning rows contain no thermal authority; no real infrastructure map, district heating assertion, steam/flow or occupied passage"}
    out["content_sha256"]=digest(b"STRATA/a00-fictional-heat-source-gate/v1",out)
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","assignments","ensemble"):p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(*(getattr(a,n).read_bytes() for n in ("archive","assignments","ensemble")))).decode())
