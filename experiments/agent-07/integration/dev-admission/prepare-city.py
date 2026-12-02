"""Pin actual A05 geometry and original C1 tiles; derive route from producer paths."""
import ast,csv,hashlib,heapq,json,math,struct,sys
from pathlib import Path
actual,geo,out=map(Path,sys.argv[1:])
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
world='347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b'
for root,name,count in [(actual,'hashes.json',220),(geo,'SHA256SUMS.json',898)]:
 sums=json.loads((root/name).read_text());assert len(sums)==count
 assert all(sha((root/n).read_bytes())==h for n,h in sums.items())
meta=json.loads((geo/'context/development.json').read_text())
ctx=meta['context_id'];descriptor=(geo/'context/context.bin').read_bytes()
assert meta['canonical_world'] is False and meta['source_world']==world and ctx!=world
assert descriptor[8:168]==(actual/'genesis/manifest.bin').read_bytes()==(geo/'source-manifest.bin').read_bytes()
assert sha((geo/'city.json').read_bytes())==descriptor[168:200].hex()==meta['source_city_sha256']
assert sha((geo/'grammar.txt').read_bytes())==descriptor[200:232].hex()==meta['grammar_receipt_sha256']
def table(p):
 with p.open() as f:return list(csv.DictReader(f,delimiter='\t'))
def digest(tag,b):return sha(b'STRATA/record/DEV-CITY-v1\0'+struct.pack('<H',tag)+b)
rows=table(geo/'buildings.tsv');assert len(rows)==63
eng=json.loads((geo/'engineering.json').read_text())
lots={l['parcel']:l for l in eng['lots']};roads={r['id']:r for r in eng['roads']}
assert len(lots)==63 and len(roads)==50
plans={};component_ids=set();collider_ids=set();portal_ids=set();by_chunk={};entries={};total=0
zero='0'*64
for row in rows:
 pid=row['parcel'];p=geo/'buildings'/pid;raw=(p/'plan.dev').read_bytes()
 assert digest(4,raw)==row['source_hash'] and raw[:34]==b'\x02\x00'+bytes.fromhex(ctx)
 origin=struct.unpack_from('<qqq',raw,130)
 components=table(p/'components.tsv');cols=table(p/'colliders.tsv')
 assert len(components)==len(cols)==int(row['components']);total+=len(cols)
 seen=set();offset=0;packed=(p/'colliders.pack').read_bytes();chunks=set()
 for c in cols:
  n=int(c['bytes']);b=packed[offset:offset+n];offset+=n
  assert len(b)==n and digest(7,b)==c['hash'] and b[:34]==b'\x02\x00'+bytes.fromhex(ctx)
  assert c['id'] not in collider_ids and c['component'] not in seen;collider_ids.add(c['id']);seen.add(c['component'])
 assert offset==len(packed)
 for c in components:
  assert c['id'] not in component_ids and c['id'] in seen;component_ids.add(c['id'])
  for x in range(int(c['x0'])//10000,int(c['x1'])//10000+1):
   for z in range(int(c['z0'])//10000,int(c['z1'])//10000+1):chunks.add((x,z))
 portals=table(p/'portals.tsv')
 for q in portals:
  assert q['id'] not in portal_ids;portal_ids.add(q['id'])
  for k in ['opening_min','opening_max']:
   v=ast.literal_eval(q[k]);chunks.add(((origin[0]+v[0])//10000,(origin[2]+v[2])//10000))
  q['points']=[tuple(a+b for a,b in zip(origin,v)) for v in ast.literal_eval(q['waypoints_local_cm'])]
 for c in chunks:by_chunk.setdefault(c,set()).add(pid)
 plans[pid]={'hash':row['source_hash'],'components':len(cols),'dir':str(p.relative_to(geo)),'chunks':[list(c) for c in sorted(chunks)],'use':row['use'],'buildingId':row['building_id']}
 lot=lots[pid]
 if roads[lot['street']]['rail_kind']!='none':continue
 pq={q['id']:q for q in portals};adj={}
 for q in portals:
  if q['blocked']=='true' or zero in (q['from'],q['to']):continue
  adj.setdefault(q['from'],[]).append((q['to'],q,q['points']))
  adj.setdefault(q['to'],[]).append((q['from'],q,q['points'][::-1]))
 for er in table(p/'entry-paths.tsv'):
  q=pq[er['portal']];assert q['from']==zero and q['blocked']=='false'
  ep=[tuple(v) for v in ast.literal_eval(er['global_path_cm'])];assert ep[0]==tuple(lot['road_attachment_cm'])
  assert ep[-1] in q['points'];i=q['points'].index(ep[-1]);base=ep+q['points'][i+1:]
  todo=[(q['to'],[],{q['to']})];found=[]
  while todo:
   room,path,seen_rooms=todo.pop(0)
   if len(path)>4:continue
   for dest,pq0,pts in sorted(adj.get(room,[]),key=lambda v:v[1]['id']):
    if dest in seen_rooms:continue
    new=path+[(pq0,pts)]
    if pq0['kind']=='2' and pts[-1][1]>pts[0][1]+100:
     found.append(new);continue
    todo.append((dest,new,seen_rooms|{dest}))
  stair=min(found,key=lambda v:(len(v),[q['id'] for q,_ in v])) if found else []
  indoor=[]
  if stair:
   for sq,pts in stair:indoor+=pts
  else:
   options=sorted(adj.get(q['to'],[]),key=lambda v:v[1]['id'])
   if options:indoor=options[0][2]
  entries[pid]={'base':base,'indoor':indoor,'stair':bool(stair),'entry':q['id'],'road':ep[0]}
  break
assert total==19931 and len(portal_ids)==1782
graph={}
for rid,r in roads.items():
 if r['rail_kind']!='none':continue
 pts=[tuple(v) for v in r['points_cm']]
 for a,b in zip(pts,pts[1:]):
  if a==b:continue
  w=math.dist(a,b);graph.setdefault(a,[]).append((b,w,rid));graph.setdefault(b,[]).append((a,w,rid))
options=[]
for a,entry in entries.items():
 if not entry['stair'] or entry['road'] not in graph:continue
 start=entry['road'];dist={start:0};prev={};heap=[(0,start)]
 while heap:
  d,u=heapq.heappop(heap)
  if d!=dist[u]:continue
  for v,w,rid in graph[u]:
   if d+w<dist.get(v,float('inf')):dist[v]=d+w;prev[v]=(u,rid);heapq.heappush(heap,(d+w,v))
 for b,e in entries.items():
  if a==b or plans[b]['use'] in ('panel-nine','worker-housing','cottage') or e['road'] not in dist:continue
  if dist[e['road']]<15000:continue
  path=[e['road']];rids=[]
  while path[-1]!=start:
   u,rid=prev[path[-1]];rids.append(rid);path.append(u)
  path=path[::-1];rids=rids[::-1]
  if len({(p[0]//10000,p[2]//10000) for p in path})<3:continue
  options.append((dist[e['road']],a,b,path,rids))
length,a,b,path,rids=max(options,key=lambda o:(o[0],o[1],o[2]));ea,eb=entries[a],entries[b]
points=[]
def phase(name,seq):
 for v in seq:
  if points and tuple(points[-1]['feet'])==tuple(v):continue
  points.append({'phase':name,'feet':list(v),'strict':False})
 points[-1]['strict']=True
phase('entry-a',ea['base']);phase('stairs-a',ea['indoor']);phase('return-a',ea['indoor'][::-1]+ea['base'][::-1]);phase('street',path);phase('entry-b',eb['base']);phase('interior-b',eb['indoor']);phase('return-b',eb['indoor'][::-1]+eb['base'][::-1])
tiles={}
for f in ['east-0.bin','west-0.bin']:
 raw=(actual/'terrain'/f).read_bytes();assert len(raw)==1600*1057
 for i in range(0,len(raw),1057):
  b0=raw[i:i+1057];assert b0[:34]==b'\x01\x00'+bytes.fromhex(world)
  x,z,epoch,layer=struct.unpack_from('<qqIB',b0,34);assert epoch==6 and layer==0
  tiles[x,z]=(sha(b'STRATA/record/C1\0\x0a\x00'+b0),b0)
assert len(tiles)==3200
(out/'tiles').mkdir(exist_ok=True);index={}
for (x,z),(h,data) in tiles.items():
 name=f'{x}_{z}.c1';(out/'tiles'/name).write_bytes(data);index[f'{x},{z}']={'hash':h,'file':'tiles/'+name}
(out/'context.bin').write_bytes(descriptor)
(out/'route.tsv').write_text(''.join(v['phase']+'\t'+'\t'.join(map(str,v['feet']))+'\t'+str(int(v['strict']))+'\n' for v in points))
result={'canonicalWorld':False,'contextId':ctx,'sourceWorld':world,'origin':points[0]['feet'],'spawn':points[0]['feet'],'points':points,'roads':list(dict.fromkeys(rids)),'streetDistanceM':length/100,'buildings':[a,b],'targetPortalIds':[ea['entry'],eb['entry']],'plans':plans,'chunks':{f'{x},{z}':sorted(v) for (x,z),v in by_chunk.items()},'tiles':index,'scope':'actual A05 city collision geometry + original A03 natural terrain; CPU catalog diagnostic, not live GPU audit'}
(out/'route.json').write_text(json.dumps(result,indent=2)+'\n')
print('actual route',a,plans[a]['use'],b,plans[b]['use'],length/100,len(points),'points',len(result['roads']),'roads',len(by_chunk),'occupied chunks')
