"""Independent actual export accounting; never inflate unmet demand or claim a playable city."""
import json,sys,hashlib,struct
from pathlib import Path
p=Path(sys.argv[1])
rows=[s.split("\t") for s in (p/"metro.tsv").read_text().splitlines()]
header=rows[0];assert header[0]=="H" and header[6]=="SCENARIO_NOT_CANONICAL"
street={r[2]:r for r in rows if r[0]=="S"}
lots=[r for r in rows if r[0]=="L"];frames=[r for r in rows if r[0]=="F"]
districts=[r for r in rows if r[0]=="D"]
assert len({r[2] for r in lots})==len(lots) and len(street)==sum(r[0]=="S" for r in rows)
assert all(r[3] in street and street[r[3]][1]==r[1] for r in lots)
assert len(frames)==7*len(districts)
def points(s):return [tuple(map(int,x.split(","))) for x in s.split(";")]
def polygon_area(poly):return abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1])))/2
def overlap(a,b):
    # The upstream rectangles are convex. SAT rejects interior intersections.
    for poly in (a,b):
        for u,v in zip(poly,poly[1:]+poly[:1]):
            axis=(v[1]-u[1],u[0]-v[0])
            aa=[x*axis[0]+y*axis[1] for x,y in a]
            bb=[x*axis[0]+y*axis[1] for x,y in b]
            if max(aa)<=min(bb) or max(bb)<=min(aa):return False
    return True
polys=[points(r[7]) for r in lots]
assert all(len(poly)==4 and polygon_area(poly)>0 for poly in polys)
assert not any(overlap(a,b) for i,a in enumerate(polys) for b in polys[i+1:]),"lot overlap"
peak=[r for r in frames if r[2]=="5"]
housed=sum(int(r[4]) for r in peak);capacity=sum(int(r[5]) for r in peak)
assert all(int(r[4])<=min(int(r[3]),int(r[5])) for r in frames)
assert sum(int(r[3]) for r in peak)==int(header[5])
economic={(r[1],int(r[2])):r for r in rows if r[0]=="E"}
for (district,epoch),r in economic.items():
    if epoch:
        previous=economic[district,epoch-1]
        assert int(previous[8])==int(r[7])+int(r[8]),"ore balance"
        assert int(r[10])<=min(int(r[3]),int(r[9]),20000),"economic demand bound"
if header[7]=="economy":
    assert all(int(r[3])==int(economic[r[1],int(r[2])][10]) for r in frames),"economic frame mismatch"
# Verify producer economic inputs against the original native nature bytes.
source=(p/"nature.bin").read_bytes()
assert len(source)==53860 and source[:8]==b"STRNATD1"
assert source[8:40].hex()==header[1]
def cell(x,z):
    return struct.unpack_from("<iiI8HbbBB",source,68+32*(z*41+x))
def dry(c):
    return c[-2]==0 and c[-1]&2==0 and c[6]>100 and c[5]<800 and c[3]<=120
def counts(dx,dz):
    cells=[cell(x,z) for z in range(dz*20,(dz+1)*20) for x in range(dx*20,(dx+1)*20)]
    d=[c for c in cells if dry(c)]
    return [len(d),sum(c[9]==3 for c in d),sum(c[10]==2 for c in d),sum(c[10]==1 for c in d),sum(c[-2] in (2,3,4) for c in cells)]
causes={int(r[1]):list(map(int,r[2:])) for r in rows if r[0]=="C"}
for i in range(4):
    c=counts(i%2,i//2)
    viable=c[0]>=8 and c[4]>0 and sum(c[1:4])>=8
    assert (i in causes)==viable,"terrain opportunity mismatch"
    if not viable:continue
    assert c==causes[i]
    reserve=c[2]*240
    for epoch in range(1,7):
        tech=(0,1,2,3,4,5,5)[epoch]
        extraction=min(reserve,c[2]*(0,0,20,45,65,90,90)[epoch])
        reserve-=extraction
        farm=(c[1]*2+c[0]//2+min(tech,3)-1)//min(tech,3)
        extraction_jobs=extraction*2+(c[3]*8 if epoch>=2 else 0)
        service=(farm+extraction_jobs)//3
        food=(c[1]*32+c[0]*4)*tech
        raw=(farm+extraction_jobs+service)*3
        assert list(map(int,economic[str(i),epoch][3:]))==[food,farm,extraction_jobs,service,extraction,reserve,raw,min(raw,food,20000)],"source economy mismatch"
gates={int(r[1]):points(r[2])[0] for r in rows if r[0]=="G"}
ports=[r for r in rows if r[0]=="P"]
assert len({r[1] for r in ports})==len(ports)
for r in ports:
    assert int(r[1]) in gates and int(r[4])<=120
    assert points(r[5])[-1]==gates[int(r[1])]
footprint=sum(polygon_area(poly) for poly in polys)/10000
routes=[r for r in rows if r[0]=="R"]
metrics={"scope":"actual natural-terrain and organic urban planning producer, NOT geometry or playable game",
         "nature_context":header[1],"planning_context":header[2],"region":[int(header[3]),int(header[4])],
         "demand_mode":header[7],"source_tile_commitment":header[8],"scenario_peak_demand":int(header[5]),"peak_housed":housed,"unmet_peak_demand":int(header[5])-housed,
         "housing_capacity":capacity,"districts_with_sites":len(districts),"lots":len(lots),"streets":len(street),
         "lot_area_m2":footprint,"diagonal_streets":sum((lambda q:q[0][0]!=q[1][0] and q[0][1]!=q[1][1])(points(r[5])) for r in street.values()),
         "proposed_roads":sum(r[3]=="ROAD_PROPOSED" for r in routes),"checked_curved_road_bends":sum(int(r[4]) for r in routes if r[3]=="ROAD_PROPOSED"),
         "proposed_rail":sum(r[3]=="RAIL_PROPOSED" for r in routes),"parcel_overlap_count":0,"local_edge_approaches":len(ports),"edge_opportunities":len(gates),
         "physical_transport_accepted":False,"buildings_generated":0,"official_world":False}
(p/"metrics.json").write_text(json.dumps(metrics,indent=2,sort_keys=True)+"\n")
print(json.dumps(metrics,indent=2))
