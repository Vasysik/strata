"""Exact planar SAT: forbid any positive-area overlap between interior finish and facade triangles."""
import json,sys
from fractions import Fraction as F
from collections import defaultdict
from pathlib import Path
def run(packet):
 p=json.loads(packet);i=p['interior'];f=p['facade'];faces=defaultdict(list)
 def tris(s,outer=False):
  if outer:v=[tuple(map(F,w)) for w in s['positions_xyz_rational_cm']]
  else:v=[(F(x,1000000),F(y),F(z,1000000)) for x,z,y in s['vertices_xzy_mixed_cm']]
  for a,b,c,m in s['triangles_with_material']:
   t=[v[a],v[b],v[c]];k=next((k for k in range(3) if t[0][k]==t[1][k]==t[2][k]),None)
   if k is None:
    assert outer,'source interior contour must be axis-planar';continue
   tri=[tuple(x[j] for j in range(3) if j!=k) for x in t]
   box=tuple(min(x[j] for x in tri) for j in range(2))+tuple(max(x[j] for x in tri) for j in range(2))
   yield ((k,t[0][k]),tri,box,m)
 def intersects(a,b):
  for t in (a,b):
   for j in range(3):
    (x,y),(X,Y)=t[j],t[(j+1)%3];u,v=Y-y,x-X
    s=[u*x+v*y for x,y in a];h=[u*x+v*y for x,y in b]
    if min(max(s),max(h))<=max(min(s),min(h)):return False
  return True
 for s in [i['opaque']]+([i['service_door_reveals']] if 'service_door_reveals' in i else []):
  for key,t,box,tag in tris(s):faces[key].append((t,box,tag))
 coplanar=0;candidates=0;bad=[]
 for key,t,box,tag in tris(f,True):
  for u,ub,other in faces[key]:
   coplanar+=1
   if box[0]>=ub[2] or box[2]<=ub[0] or box[1]>=ub[3] or box[3]<=ub[1]:continue
   candidates+=1
   if intersects(t,u):bad.append((str(key),other,tag))
 assert not bad,(p['parcel'],len(bad),bad[:8])
 return {'parcel':p['parcel'],'samePlanePairs':coplanar,'overlappingBoundingBoxes':candidates,'overlappingAreaPairs':0}
if __name__=='__main__':
 for n in sys.argv[1:]:print(json.dumps(run(Path(n).read_bytes())))
