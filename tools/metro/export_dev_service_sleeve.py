"""Source-bound sealed service sleeve for a modeled West neighborhood survey.

Development design geometry only. Existing terrain remains solid and both
ends stay capped; nothing connects to buildings or supplies heat.
"""
import argparse
from fractions import Fraction as F
import io
import json
from pathlib import Path
import zipfile

from export_dev_water_layer import ARCHIVE_SHA256, canonical, check, sha
from export_dev_exteriors import positive_overlap
from export_natural_support import support
from verify_seam_profile import Tile, coords

HISTORY="55f638ccf7a4aae86d88670fc3a8476f45799e2406d0cc81103ad84670a068e0"
ENSEMBLE="76734aac37c87b6f3a56d96c907fbb581a3850a9e26055889c32750d5e2638c6"
HOME="6fed7568d29540731f18abeae745874b7033cbc63dde179d406d9d17f5b4b65f"
WORK="71ab8c04e5db478272283b82559afe6ff28ab5486a442e08a3287897d3e4e045"
EVENT="cc460b8f9e168d3e7c4ab0d635d484b6a14aa25bdc962b0ef6a5880129adcdf9"
OUTER_WIDTH_CM=180
CLEAR_HEIGHT_CM=210
LINING_CM=20
COVER_CM=135
ROAD_EDGE_SETBACK_CM=25


def verify_commitment(obj,domain,expected):
    body=dict(obj)
    check(body.pop("content_sha256",None)==expected and sha(domain+canonical(body))==expected,
          "source artifact commitment mismatch")


def rect(x0,x1,z0,z1):
    return [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]


def box(role,x0,x1,y0,y1,z0,z1):
    check(x0<x1 and y0<y1 and z0<z1, "degenerate service solid")
    return {"role":role,"min_xyz_cm":[x0,y0,z0],"max_xyz_cm":[x1,y1,z1]}


def skin(solids):
    """Emit only exposed cell faces, never duplicate wall/cap contact faces."""
    axes=[sorted({b[k][i] for b in solids for k in ("min_xyz_cm","max_xyz_cm")}) for i in range(3)]
    cubes={}
    for i,(a,b) in enumerate(zip(axes[0],axes[0][1:])):
        for j,(c,d) in enumerate(zip(axes[1],axes[1][1:])):
            for k,(e,f) in enumerate(zip(axes[2],axes[2][1:])):
                point=(F(a+b,2),F(c+d,2),F(e+f,2))
                roles=[s["role"] for s in solids if all(s["min_xyz_cm"][n]<point[n]<s["max_xyz_cm"][n]
                                                         for n in range(3))]
                check(len(roles)<=1,"overlap within service shell")
                if roles:
                    cubes[i,j,k]=roles[0]
    lookup={}
    verts=[]
    tris=[]
    for p,role in sorted(cubes.items()):
        for axis in (0,1,2):
            u,v=(axis+1)%3,(axis+2)%3
            for sign in (-1,1):
                neighbor=tuple(x+sign*(i==axis) for i,x in enumerate(p))
                if neighbor in cubes:
                    continue
                q=[]
                for a,b in ((0,0),(1,0),(1,1),(0,1)):
                    ii=list(p)
                    ii[axis]+=sign>0
                    ii[u]+=a
                    ii[v]+=b
                    position=tuple(axes[n][ii[n]] for n in range(3))
                    if position not in lookup:
                        lookup[position]=len(verts)
                        verts.append(position)
                    q.append(lookup[position])
                if sign<0:
                    q.reverse()
                tris.extend([q[:3]+[role],[q[0],q[2],q[3],role]])
    return verts,tris


def check_clearance(footprint,bottom,top,forms):
    tested=0
    for p,form in forms.items():
        for solid in form["draft"]["raw_development_collision_solids"]:
            d=solid["xz_denominator"]
            ring=[(F(x,d),F(z,d)) for x,z in solid["corners_xz_numerator_cm"]]
            ymin,ymax=solid["y_range_cm"]
            tested+=1
            if ymin<top and ymax>bottom:
                check(not positive_overlap(footprint,ring),"sleeve collides with real source solid: "+p)
    return tested


def build(raw,history,ensemble):
    check(sha(raw)==ARCHIVE_SHA256,"unexpected A03/A04 source archive")
    verify_commitment(history,b"STRATA/history/dev-lifecycle/v1\0parcel\0",HISTORY)
    verify_commitment(ensemble,b"STRATA/a00-dev-heavy-ensemble/v1\0",ENSEMBLE)
    check(history["parcel_id"]==HOME and history["source"]["archive_sha256"]==ARCHIVE_SHA256
          and len(ensemble["forms"])==37 and HOME in ensemble["forms"] and WORK in ensemble["forms"],
          "required built forms or lifecycle missing")
    event=next(e for e in history["events"] if e["id"]==EVENT)
    review=next(e for e in history["engineering_reviews"] if e["cause_event_id"]==EVENT)
    check(event["epoch"]==3 and event["provenance"]=="fictional_dev_simulation"
          and event["data"]["anchor_is_workshop_not_confirmed_heat_plant"]
          and review["parcel_id"]==HOME and review["related_parcel_id"]==WORK
          and review["status"]=="needs_engineering_and_clearance","modeled service survey is not an admitted supply")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        rows=[s.split("\t") for s in archive.read("-1_0/metro.tsv").decode().splitlines()]
        tile=Tile(archive.read("-1_0/nature.bin"),rows[0])
    lots={r[2]:r for r in rows if r[0]=="L"}
    home,work=lots[HOME],lots[WORK]
    check(home[5]=="housing" and work[5]=="workshop" and home[3]==work[3],"not a shared frontage")
    street=next(r for r in rows if r[0]=="S" and r[2]==home[3])
    ah,eh=map(coords,home[8].split(";"))
    aw,ew=map(coords,work[8].split(";"))
    left,right=sorted(map(coords,street[5].split(";")))
    x,z=ah
    hw=int(street[4])//2
    check(ah==aw and left[1]==right[1]==z and eh[0]==ew[0]==x and ew[1]<z-hw<z+hw<eh[1]
          and review["source_entrance_xz_cm"]==list(eh) and review["target_entrance_xz_cm"]==list(ew),
          "survey is not aligned with exact opposed parcel entrances")
    x0,x1=x-OUTER_WIDTH_CM//2,x+OUTER_WIDTH_CM//2
    z0,z1=z-hw+ROAD_EDGE_SETBACK_CM,z+hw-ROAD_EDGE_SETBACK_CM
    check(left[0]<x0<x1<right[0],"sleeve leaves authored street")
    footprint=rect(x0,x1,z0,z1)
    lo,hi,wet,area=support(tile,footprint)
    check(not wet and area==2*(x1-x0)*(z1-z0),"source support incomplete or wet")
    for p,r in lots.items():
        check(not positive_overlap(footprint,[coords(q) for q in r[7].split(";")]),
              "sleeve overlaps actual parcel: "+p)
    top=lo.numerator//lo.denominator-COVER_CM
    bottom=top-CLEAR_HEIGHT_CM-2*LINING_CM
    a,b=bottom+LINING_CM,top-LINING_CM
    tested=check_clearance(footprint,bottom,top,ensemble["forms"])
    t=LINING_CM
    solids=[
        box("base-concrete",x0,x1,bottom,a,z0,z1),box("roof-concrete",x0,x1,b,top,z0,z1),
        box("side-concrete",x0,x0+t,a,b,z0,z1),box("side-concrete",x1-t,x1,a,b,z0,z1),
        box("sealed-end-cap",x0+t,x1-t,a,b,z0,z0+t),
        box("sealed-end-cap",x0+t,x1-t,a,b,z1-t,z1),
    ]
    vertices,triangles=skin(solids)
    result={"schema":"STRATA_DEV_SEALED_SERVICE_SLEEVE_V1","history_cause_event_id":EVENT,
            "history_sha256":HISTORY,"ensemble_sha256":ENSEMBLE,"source_archive_sha256":ARCHIVE_SHA256,
            "source_nature_sha256":tile.sha,"street_id":street[2],
            "survey_only_parcels":[HOME,WORK],"survey_entrances_xz_cm":[eh,ew],
            "outer_footprint_xz_cm":footprint,"source_ground_range_cm":[str(lo),str(hi)],
            "minimum_designed_cover_cm":str(lo-top),"reserved_sleeve_length_cm":z1-z0,
            "sealed_void_clear_dimensions_xyz_cm":[x1-x0-2*t,b-a,z1-z0-2*t],
            "natural_ground_changed":False,"connected_to_premises":False,"heat_supply_confirmed":False,
            "player_access":False,"collision_admitted":False,
            "unapplied_excavation_envelope_xyz_cm":[[x0,bottom,z0],[x1,top,z1]],
            "pending":["validate utilities and ground geology","verify excavation and retaining loads",
                       "require actual compatible premise portals and supply before extending/connecting"],
            "checked_ensemble_solid_count":tested,
            "positions_xyz_cm":vertices,"triangles_with_surface":triangles,"raw_solids_xyz_cm":solids}
    return {**result,"content_sha256":sha(b"STRATA/A03/sealed-service-dev1\0"+canonical(result))}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("archive","history","ensemble"):
        p.add_argument(n,type=Path)
    a=p.parse_args()
    print(canonical(build(a.archive.read_bytes(),json.loads(a.history.read_bytes()),
                          json.loads(a.ensemble.read_bytes()))).decode())
