"""WW1: issue a survey brief from fictional town demand and natural water only."""
import argparse
from collections import Counter, defaultdict
from fractions import Fraction as Q
import hashlib
import io
import json
from pathlib import Path
import struct
import zipfile

HERE = Path(__file__).resolve().parent
DIGEST = {
    'archive': '1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17',
    'nature.bin': '8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7',
    'water.json': '08c8f8573d3cee36028b6fa09117b5237dc079fc35665c690adde27f4cd772a4',
    'metro.tsv': '5b6b970241b4eb082e6ca44c848d4464acda678a003d485c9af26d6ee8ad39f4',
    'lot-assignments.tsv': '941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63',
    'escrow': '13cc85c10e63bdcaa5dbec53da3db54ff9b7556099debbb455988e6158ccd0b6',
}
POLICY = {
    'policy': 'WW1/west1/survey-only', 'town': 1,
    'trigger': 'first period with housed population, public capacity and workshop capacity, not a waterworks work order',
    'priority': 'one residential frontage with maximal allocated housing capacity; shortest distance to a visible soil-supported pond breaks ties, then street ID',
    'district_window': 'A04 town1 in west region: A03 samples x=[20,40), z=[0,20); water outside this service study not ranked',
}
def sha(data):
    return hashlib.sha256(data).hexdigest()
def wire(y):
    return json.dumps(y,ensure_ascii=True,sort_keys=True,separators=(',',':')).encode()
def check(ok,code):
    if not ok:
        raise ValueError(code)
def read(source,assignments,water=None):
    raw=Path(source).read_bytes()
    escrow=water is not None
    check(sha(raw)==DIGEST['escrow' if escrow else 'archive'],'SOURCE_ARCHIVE')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        prefix='' if escrow else '-1_0/'
        names=z.namelist()
        check(len(names)==len(set(names)), 'DUPLICATE_MEMBER')
        blobs={k:z.read(prefix+k) for k in ('nature.bin','metro.tsv')}
        blobs['water.json']=Path(water).read_bytes() if escrow else z.read(prefix+'water.json')
        blobs['lot-assignments.tsv']=z.read('lot-assignments.tsv') if escrow else Path(assignments).read_bytes()
    check(all(sha(b)==DIGEST[k] for k,b in blobs.items()), 'MEMBER_DIGEST')
    return blobs
def cross(a,b,c):
    return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def distance2(p,tri):
    """Exact squared horizontal distance to a closed nondegenerate face, not to its vertices."""
    turns=[cross(a,b,p) for a,b in zip(tri,tri[1:]+tri[:1])]
    if min(turns)>=0 or max(turns)<=0:
        return Q(0)
    def edge(a,b):
        dx,dz=b[0]-a[0],b[1]-a[1]
        u=max(0,min(1,Q((p[0]-a[0])*dx+(p[1]-a[1])*dz,dx*dx+dz*dz)))
        return (a[0]+u*dx-p[0])**2+(a[1]+u*dz-p[1])**2
    return min(edge(a,b) for a,b in zip(tri,tri[1:]+tri[:1]))
def components(w,raw):
    """In-window facets of edge-adjacent kind-4 wet surface, anchored to positive submerged A03 corner(s)."""
    check(len(raw)==53860 and raw[:8]==b'STRNATD1' and
          struct.unpack_from('<HHqqIHH',raw,40)==(0,41,-400000,0,10000,32,0),'NATURE_CONTEXT')
    verts=[(Q(int(x),d),Q(int(z),d),y) for x,z,d,y in w['vertices_rational_cm']]
    faces={}; edge_faces=defaultdict(list)
    for n,(a,b,c,k) in enumerate(w['triangles']):
        if k!=4:continue
        vs=tuple(verts[i] for i in (a,b,c))
        if not all(-200000<=x<=0 and 0<=z<=200000 for x,z,_ in vs):continue
        check(len(set(p[2] for p in vs))==1 and cross(*vs)!=0,'WATER_FACET')
        faces[n]=vs
        for p,q in zip(vs,vs[1:]+vs[:1]):
            edge_faces[tuple(sorted((p,q)))].append(n)
    adj=defaultdict(set)
    for neighbors in edge_faces.values():
        for n in neighbors:adj[n].update(neighbors)
    remaining=set(faces); out=[]
    while remaining:
        todo=[min(remaining)]; group=set()
        while todo:
            i=todo.pop()
            if i in group:continue
            group.add(i);todo.extend(adj[i]-group)
        remaining-=group
        ids=sorted(group)
        points=set(p for i in ids for p in faces[i]); y=faces[ids[0]][0][2]
        witnesses=[]
        for x,z,_ in sorted(points):
            if x%10000 or z%10000:continue
            gx=int(x//10000)+40;gz=int(z//10000)
            off=68+32*(41*gz+gx)
            ground,water=struct.unpack_from('<ii',raw,off)
            kind=raw[off+30]
            if kind==4 and water==y and ground<water:
                witnesses.append({'grid':[gx,gz],'ground_y_cm':ground,'water_y_cm':water})
        if not witnesses:continue
        bounds=[a for cond,a in ((any(x==-200000 for x,z,h in points),'town-west'),(any(x==0 for x,z,h in points),'region-east'),(any(z==0 for x,z,h in points),'region-south'),(any(z==200000 for x,z,h in points),'town-north')) if cond]
        out.append({'ids':ids,'level':y,'wet':witnesses,'touches':bounds,'triangles':[faces[i] for i in ids]})
    return out
def xy(v):
    return tuple(tuple(map(int,p.split(','))) for p in v.split(';'))
def decode(blobs):
    metro=[s.split('\t') for s in blobs['metro.tsv'].decode().splitlines()]
    ar=[s.split('\t') for s in blobs['lot-assignments.tsv'].decode().splitlines()]
    h,=[r for r in metro if r[0]=='H']
    check(h[3:5]==['-1','0'] and h[6:]==['SCENARIO_NOT_CANONICAL','economy',DIGEST['nature.bin']] and
          blobs['nature.bin'][8:40].hex()==h[1] and ar[0]==['H',h[2],'LOT_ASSIGNMENT_DEV1'],'REGION_CONTEXT')
    ar=ar[1:]; by={a[2]:a for a in ar}; ids={a[1] for a in ar}
    lots=[r for r in metro if r[0]=='L'];check(len(by)==len(ar)==len(ids)==len(lots) and set(by)=={r[2] for r in lots},'LOT_COUNT')
    roads={r[2]:r for r in metro if r[0]=='S'}
    for l in lots:
        a=by[l[2]];s=roads[l[3]]
        check(a[0]=='A' and a[2:4]==l[2:4] and a[5:8]==[l[1],l[4],l[5]] and a[11]==l[6] and
              s[1]==l[1] and s[4]==a[15] and int(s[3])<=int(l[4]) and int(a[13])<=int(a[14]),'LOT_BINDING')
    frames={int(r[2]):list(map(int,r[3:])) for r in metro if r[:2]==['F','1']}
    check(sorted(frames)==list(range(7)),'ERA_SCOPE')
    tl=[l for l in lots if l[1]=='1']
    for ep,(target,housed,home,jobs,public,streets,count) in frames.items():
        live=[l for l in tl if int(l[4])<=ep]
        check(all(sum(int(l[6]) for l in live if l[5]==role)==n for role,n in [('housing',home),('workshop',jobs),('public',public)]) and
              len(live)==count and 0<=housed<=min(home,target),'FRAME_CAPACITY')
    w=json.loads(blobs['water.json'])
    return {'context':h[2],'frames':frames,'lots':tl,'roads':roads,'assign':by,'roles':dict(Counter(l[5] for l in lots)),
            'ponds':components(w,blobs['nature.bin']),'separate_channel_edges':len(w['channel_edges'])}
def brief(d):
    # All demand and water are immutable before adding the optional survey intent.
    available=[e for e,(target,housed,home,jobs,public,streets,count) in d['frames'].items() if housed and jobs and public]
    base={'schema':'STRATA_DEV_WW1','scope':'one modeled municipal survey, no physical works or supply',
          'region':[-1,0],'context':d['context'],'policy':POLICY,'pins':DIGEST,
          'waterworks_relation':None,'credited_service':None,'commissioned':False,'admitted_to_game':False,
          'natural_channel_edges_not_supply':d['separate_channel_edges'],'original_west_lot_assignments_by_purpose':d['roles']}
    if not available:return {**base,'status':'NO_MUNICIPAL_SURVEY_TRIGGER'}
    ep=min(available); groups=defaultdict(list)
    for l in d['lots']:
        if l[5]=='housing' and int(l[4])<=ep:groups[l[3]].append(l)
    if not groups or not d['ponds']:return {**base,'status':'NO_HOUSING_OR_WITNESSED_STANDING_WATER','epoch':ep}
    capacity={k:sum(int(l[6]) for l in ls) for k,ls in groups.items()}
    ranked=[]
    for sid,ls in sorted(groups.items()):
        if capacity[sid]!=max(capacity.values()):continue
        a,b=xy(d['roads'][sid][5]);point=tuple(Q(i+j,2) for i,j in zip(a,b))
        check(all(xy(l[8])[0]==point for l in ls),'HOUSING_FRONTAGE')
        for s in d['ponds']:
            dist,face=min((distance2(point,t),i) for t,i in zip(s['triangles'],s['ids']))
            ranked.append((dist,sid,face,s['ids'][0],s))
    dist,sid,face,i,s=min(ranked,key=lambda r:r[:4])
    ls=sorted(groups[sid],key=lambda l:l[2])
    zone=[{'lot':l[2],'historical_assignment':d['assign'][l[2]][1],'era':int(l[4]),'capacity':int(l[6]),
           'source_site_grade_range_y_cm':list(map(int,d['assign'][l[2]][13:15]))} for l in ls]
    study={'epoch':ep,'town':1,'frontage':sid,'housing_capacity_not_metered_demand':capacity[sid],
           'lots':zone,'district_frame_housed':d['frames'][ep][1],
           'natural_wet_surface':{'kind':4,'surface_y_cm':s['level'],'original_face_ids':s['ids'],
              'nearest_face_id':face,'touches_window_edges':s['touches'],'coarse_wet_witnesses':s['wet'],
              'horizontal_frontage_distance_squared_cm':str(dist)},
           'site_minus_water_extremes_cm':[min(l['source_site_grade_range_y_cm'][0] for l in zone)-s['level'],
                                         max(l['source_site_grade_range_y_cm'][1] for l in zone)-s['level']]}
    return {**base,'status':'SURVEY_BRIEF_ONLY','new_scenario_intent':'evaluate municipal supply for this historical housing frontage',
            'study_key':sha(wire([d['context'],POLICY,study])),'study':study,
            'missing_before_planned_relation':['SOURCE_USE_AND_BASIN_YIELD_NOT_RECORDED','NO_AUTHORED_INTAKE_OR_PUMP_TREATMENT_WORKS_EVENT',
                'NO_MATCHED_ABSTRACT_SERVICE_ZONE_OR_PROJECT_GRADE','NO_PLANNED_CAPACITY_ALLOCATION'],
            'not_interchangeable':['visible wet surface','downhill channel','storm or waste drainage','heat main','navigation or sluice','municipal supply']}
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--enable-ww1',required=True,action='store_true')
    p.add_argument('--source47',type=Path);p.add_argument('--assignments',type=Path)
    p.add_argument('--escrow',type=Path,default=HERE.parent/'industrial_lg1/west-lg1-members.zip')
    p.add_argument('--water',type=Path,default=HERE/'west-water.json')
    a=p.parse_args()
    if bool(a.source47)!=bool(a.assignments):p.error('supply the original archive and assignments together')
    b=read(a.source47,a.assignments) if a.source47 else read(a.escrow,None,a.water)
    print(wire(brief(decode(b))).decode())
if __name__=='__main__':main()
