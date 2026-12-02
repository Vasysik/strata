"""Use actual source road centerlines and exact road-union heights.
The route is only QA/navigation metadata, never a controller pose setter.
"""
import collections,heapq,json,math
from fractions import Fraction as F
def load(p):return json.loads(p.read_bytes())
def xy(p):return (p[0],p[-1])
def sub(a,b):return (a[0]-b[0],a[1]-b[1])
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def on(p,a,b):
    return cross(sub(p,a),sub(b,a))==0 and all(min(x,y)<=v<=max(x,y) for v,x,y in zip(p,a,b))
def intersection(a,b,c,d):
    u,v=sub(b,a),sub(d,c);den=cross(u,v)
    if not den:return None
    t=F(cross(sub(c,a),v),den);s=F(cross(sub(c,a),u),den)
    if 0<=t<=1 and 0<=s<=1:
        p=(a[0]+t*u[0],a[1]+t*u[1]);assert all(x.denominator==1 for x in p),"noninteger street intersection requires reviewed route"
        return tuple(map(int,p))
def make_tour(site,src):
    cat=load(site/"city-catalog.json");city=load(src/"city.json");eng=load(src/"engineering.json")
    road=load(src/"road-union.json");transport=load(src/"transport.json")
    v=road["vertices_x_y1000_z_cm"];faces=collections.defaultdict(list)
    for f in road["faces"]:faces[tuple(f["cell_cm"])].append([v[i] for i in f["v"]])
    def height(p):
        x,z=p;cx=x//1000*1000;cz=z//1000*1000;found=set()
        for a,b,c in [t for dx in (0,-1000) for dz in (0,-1000) for t in faces.get((cx+dx,cz+dz),[])]:
            u=(b[0]-a[0],b[2]-a[2]);w=(c[0]-a[0],c[2]-a[2]);q=(x-a[0],z-a[2]);den=cross(u,w)
            s=F(cross(q,w),den);t=F(cross(u,q),den)
            if s>=0 and t>=0 and s+t<=1:found.add(F(a[1])+s*(b[1]-a[1])+t*(c[1]-a[1]))
        assert len(found)==1,("centerline outside exact road union or discontinuity",p,found)
        return round(found.pop()/1000)
    segments=[]
    for pts in [city["trunk_cm"]]+[r["points_cm"] for r in eng["roads"]]:
        segments.extend((xy(a),xy(b)) for a,b in zip(pts,pts[1:]) if xy(a)!=xy(b))
    lots=[l for t in city["frames"][-1]["towns"] for l in t["lots"]]
    spawn=xy(cat["spawn"]);targets={xy(l["road_attachment_cm"]) for l in lots};targets.add(spawn)
    targets.update(xy(t["trunk_attachment_cm"]) for t in transport["terminals"])
    nodes={p for seg in segments for p in seg}|targets
    for i,(a,b) in enumerate(segments):
        for c,d in segments[:i]:
            p=intersection(a,b,c,d)
            if p is not None:nodes.add(p)
    graph=collections.defaultdict(dict)
    for a,b in segments:
        pts=sorted((p for p in nodes if on(p,a,b)),key=lambda p:math.dist(a,p))
        for x,y in zip(pts,pts[1:]):
            w=math.dist(x,y);graph[x][y]=w;graph[y][x]=w
    assert targets<=graph.keys(),("actual attachment missing",targets-graph.keys())
    def search(start):
        dist={start:0};parent={};q=[(0,start)]
        while q:
            d,x=heapq.heappop(q)
            if d!=dist[x]:continue
            for y,w in graph[x].items():
                n=d+w
                if n<dist.get(y,float("inf")):dist[y]=n;parent[y]=x;heapq.heappush(q,(n,y))
        return dist,parent
    def path(start,end,parent):
        q=[end]
        while q[-1]!=start:q.append(parent[q[-1]])
        return q[::-1]
    # Visit every real attachment, then both terminals, return to actual spawn.
    remaining=set(targets)-{spawn};route=[spawn];length=0
    while remaining:
        dist,parent=search(route[-1]);assert remaining<=dist.keys(),"Disconnected historical street network"
        end=min(remaining,key=lambda p:(dist[p],p));length+=dist[end];route+=path(route[-1],end,parent)[1:];remaining.remove(end)
    dist,parent=search(route[-1]);length+=dist[spawn];route+=path(route[-1],spawn,parent)[1:]
    checkpoints=[]
    for a,b in zip(route,route[1:]):
        n=max(1,math.ceil(math.dist(a,b)/180))
        for i in range(n):
            p=tuple(round(F(x*(n-i)+y*i,n)) for x,y in zip(a,b))
            if checkpoints and xy(checkpoints[-1]["feet"])==p:continue
            checkpoints.append({"phase":"city-tour","feet":[p[0],height(p),p[1]],"strict":False})
    checkpoints.append({"phase":"city-tour","feet":cat["spawn"],"strict":True})
    covered={f"{q['feet'][0]//10000},{q['feet'][2]//10000}" for q in checkpoints}
    occupied=set(cat["chunkIndex"]);attachment_chunks={f"{x//10000},{z//10000}" for x,z in targets}
    assert attachment_chunks<=covered and len(targets)>=40 and len(checkpoints)>100
    d={"schema":"strata-a10-city-tour-v1","canonicalWorld":False,"contextId":cat["contextId"],"sourceCitySha256":cat["citySha256"],"plannedLengthCm":round(length),"attachmentCount":len(targets),"attachmentChunks":sorted(attachment_chunks),"occupiedChunks":sorted(occupied),"plannedOccupiedChunks":sorted(occupied&covered),"checkpoints":checkpoints}
    (site/"city-tour.json").write_text(json.dumps(d,sort_keys=True,separators=(",",":"))+"\n")
    print("Actual road tour",d["plannedLengthCm"],"cm",len(checkpoints),"checkpoints",len(occupied&covered),"/",len(occupied),"occupied chunks")
