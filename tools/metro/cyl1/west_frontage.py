"""CYL1 -- source-bound model of one disused residential frontage. No runtime admission."""
import argparse, hashlib, io, json, struct, zipfile
from fractions import Fraction as Q
from pathlib import Path
from math import ceil, floor

PINS = {
 'archive':'1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17',
 'assignments':'941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63',
 'house':'6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402',
 'streets':'dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c',
 'north':'f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf'}
PARCEL='b4814ec6a268fc4a812365d40ce0fdfc4a92f125a650d7d004b14be05f27f18f'
MAX={'archive':300000,'assignments':150000,'house':290000,'streets':22000,'north':20000}
def need(ok,msg):
    if not ok: raise ValueError(msg)
def sha(b): return hashlib.sha256(b).hexdigest()
def tree(obj): return json.dumps(obj,sort_keys=True,ensure_ascii=True,separators=(',',':')).encode()
def xzs(s): return [tuple(map(int,p.split(','))) for p in s.split(';')]
def bounds(poly): return min(x for x,z in poly),min(z for x,z in poly),max(x for x,z in poly),max(z for x,z in poly)
def hit(a,b): return not(a[0]>b[2] or a[1]>b[3] or b[0]>a[2] or b[1]>a[3])
def expand(b,s): return b[0]-s,b[1]-s,b[2]+s,b[3]+s
def rect(x,z,a,b):return (x-a,z-b,x+a,z+b)
def geom(q):
    d=q['xz_denominator']; return bounds([(Q(x,d),Q(z,d)) for x,z in q['corners_xz_numerator_cm']])
def parse(bs):
    for k,d in PINS.items():
        need(k in bs and len(bs[k])<=MAX[k] and sha(bs[k])==d,'untrusted '+k)
    with zipfile.ZipFile(io.BytesIO(bs['archive'])) as f:
        t=f.read('-1_0/metro.tsv'); raw=f.read('-1_0/nature.bin')
    rows=[s.split('\t') for s in t.decode().splitlines()]
    H,=[r for r in rows if r[0]=='H']; h=json.loads(bs['house'])
    need(H[3:5]==['-1','0'] and sha(raw)==h['source_nature_sha256']==H[8] and
        raw[:8]==b'STRNATD1' and raw[8:40].hex()==H[1] and 
        struct.unpack_from('<HHqqIHH',raw,40)==(0,41,-400000,0,10000,32,0),'terrain binding')
    lots=[r for r in rows if r[0]=='L']; lot,=[r for r in lots if r[2]==PARCEL]
    streets=[r for r in rows if r[0]=='S']; street,=[r for r in streets if r[2]==lot[3]]
    assignments=[r.split('\t') for r in bs['assignments'].decode().splitlines()]
    A,=[r for r in assignments if r[0]=='A' and r[2]==PARCEL]
    need(assignments[0][1]==H[2] and lot[3]==street[2]==h['source_street_id']==A[3] and
         h['parcel_id']==PARCEL and h['assignment_id']==A[1] and
         int(A[6])==h['source_epoch']==int(lot[4]) and A[7]==lot[5]=='housing' and A[11]==lot[6] and A[15]==street[4],'history binding')
    front,=[d for d in h['doors'] if d['name']=='entry-building']
    solids=h['raw_development_collision_solids']
    mount=[q for q in solids if q['role']=='external-door-fixed-reveal']
    need(len(mount)==2,'entrance needs two fixed sides')
    # Both leaf poses AND their conservative bounding square: contains the quarter sweep.
    leaf=[geom(q) for v in front['state_payloads'].values() for q in v['raw_development_collision_solids']]
    sweep=(min(b[0] for b in leaf),min(b[1] for b in leaf),max(b[2] for b in leaf),max(b[3] for b in leaf))
    road,mouth=xzs(lot[-1]); route=h['street_route']; den=h['coordinate_denominator_xz']
    way=[((Q(x,den),Q(z,den)),y,k) for x,z,y,k in route]
    need(all(p[1]==mouth[1] for p,y,k in way) and road[1]==mouth[1] and road[0]>mouth[0] and
         max(abs(v-w) for v,w in zip(way[0][0],road))<=1 and any(k=='front-door' for p,y,k in way),'unsupported frontage orientation')
    roads=[expand(bounds(xzs(r[5])),Q(int(r[4]),2)+1) for r in streets]
    # Conservative boxes enclose even slanted footprints; false positives are safe omissions.
    parcels=[bounds(xzs(r[7])) for r in lots]
    other_paths=[expand(bounds(xzs(r[8])),161) for r in lots if r[2]!=PARCEL]
    paving=[]
    for key in ('streets','north'):
        pk=json.loads(bs[key]); v=[(Q(x),Q(z)) for x,y,z in pk['positions_xyz_rational_cm']]
        paving += [bounds([v[a],v[b],v[c]]) for a,b,c,m in pk['triangles_with_material']]
    return dict(raw=raw,roads=roads,parcels=parcels,others=other_paths,paving=paving,
       sweep=sweep,way=way,route_box=expand(bounds([p for p,_,_ in way]),ceil(Q(h['source_entry_actual_width_cm'])/2)+1),
       solids=[(geom(q),q['y_range_cm']) for q in solids],mount=mount,mouth=mouth,road=road,width=int(street[4]),
       lot_bounds=bounds(xzs(lot[7])),front=front['door_id'],event=A[1],street=street[2],
       demand=int(A[11]),born=int(A[6]),context=H[2],nature=H[8])
def terrain(raw,x,z):
    i,u=divmod(x+400000,10000); j,v=divmod(z,10000)
    need(0<=i<40 and 0<=j<40,'off source tile')
    vertices=([(i,j,10000-u-v),(i+1,j,u),(i,j+1,v)] if u+v<=10000 else
             [(i+1,j,10000-v),(i,j+1,10000-u),(i+1,j+1,u+v-10000)])
    cells=[(struct.unpack_from('<iiI8HbbBB',raw,68+32*(j*41+i)),w) for i,j,w in vertices if w]
    field=lambda n:sum(c[n]*w for c,w in cells)//10000
    return {'height_cm':field(0),'moisture_permille':field(4),'flood_max':max(c[5] for c,w in cells),
      'soil_classes':sorted({c[9] for c,w in cells}),'hazard':any(c[-2]!=0 or c[-1]&18 for c,w in cells),
      'raw_triangle':[[i,j,w] for i,j,w in vertices if w]}
def refusal(s,b):
    if hit(b,s['route_box']):return 'pedestrian-corridor'
    if hit(b,expand(s['sweep'],60)):return 'door-sweep'
    for k in ('roads','others','paving','parcels'):
        if any(hit(b,q) for q in s[k]):return k
    if any(hit(b,q) for q,y in s['solids']):return 'building'
    # frontage only, never enlarge parcel bounds beyond its roadward projection
    r=s['road'][0]-s['width']//2; m=s['mouth'][0]; lot=s['lot_bounds']
    if not(m<=b[0]<=b[2]<=r and lot[1]<=b[1]<=b[3]<=lot[3]):return 'outside-frontage'
    return None
def suitability(s,b):
    vals=[terrain(s['raw'],x,z) for x in (b[0],b[2]) for z in (b[1],b[3])]
    if any(v['hazard'] or v['flood_max']>=800 for v in vals):return 'surface-wet'
    if max(v['height_cm'] for v in vals)-min(v['height_cm'] for v in vals)>9:return 'uneven-support'
    return None
def exposure(s,x,z,y):
    # Three unit-rise horizontal light rays, west/overhead/east; a host-only sky proxy,
    # not weather or global irradiance. Each ray is checked against every actual host prism.
    clear=1 # the caller already requires a footprint clear of every building
    for side in (-1,1):
        shadow=False
        for (x0,z0,x1,z1),(lo,hi) in s['solids']:
            if not z0<=z<=z1:continue
            u,v=sorted(((x0-x)*side,(x1-x)*side))
            if max(u,lo-y,0)<=min(v,hi-y):shadow=True;break
        clear+=not shadow
    return clear
def flora(n,sky,mode,years):
    if n['hazard'] or n['flood_max']>=800:return None
    if min(n['soil_classes'])<2 or n['moisture_permille']<450 or sky<2:return None
    if mode=='maintained':return ('cut-grass',8)
    if mode!='abandoned' or years<1:return None
    if years>=8 and min(n['soil_classes'])==3 and n['moisture_permille']>=600 and sky>=2:
        return ('self-seeded-shrub-patch',min(105,35+5*years))
    return ('uncut-herb-margin',min(65,18+5*years))
def generate(s,mode='abandoned',years=12,epoch=6):
    need(mode in ('abandoned','maintained') and type(years) is int and 0<=years<=100 and
         type(epoch) is int and 0<=epoch<=6 and (mode!='maintained' or years==0),'invalid scenario')
    meta={'schema':'STRATA_DEV_CYL1','parcel':PARCEL,'door':s['front'],'street':s['street'],'event':s['event'],
      'source_sha256':PINS.copy(),'plan_context':s['context'],'parcel_birth_epoch':s['born'],'scenario_epoch':epoch,
      'model_only':{'maintenance':mode,'years_without_care':years,'time_basis':'design scenario, not source history'},
      'status':'placement records only; not rendered / collision-admitted','objects':[],'no_wire':'two compatible source-backed building endpoints and an era-valid circuit/connection are absent'}
    if epoch<s['born'] or s['demand']<=0:meta['decision']='no-active-residential-use';return meta
    def put(kind,record):
        bid=sha(tree(['STRATA/DEV/CYL1',PARCEL,s['event'],kind]));meta['objects'].append(dict(id=bid,role=kind,**record))
    # Stable side chosen by the actual entrance: prefer its fixed side opposite the open leaf, not compass noise.
    b=s['sweep']; z=s['mouth'][1]; side=-1 if (b[3]-z)>=(z-b[1]) else 1
    edge=s['road'][0]-s['width']//2
    toe=ceil(max(q[0][0] for q in s['way'] if q[2]=='stoop-tread'))
    band=ceil(Q(abs(s['route_box'][3]-z)))
    x=(toe+edge)//2; rejected={}
    for role,half,offset in [('rest-seat',(78,27),band+65),('margin-patch',(54,54),band+192)]:
        for hand in (side,-side):
            dz=offset*hand; p=(x,z+dz); box=rect(*p,*half)
            reason=refusal(s,box) or suitability(s,box)
            if reason:rejected.setdefault(role,[]).append(reason);continue
            if any(hit(box,o['footprint_xz_cm']) for o in meta['objects'] if 'footprint_xz_cm' in o):
                rejected.setdefault(role,[]).append('another-object');continue
            n=terrain(s['raw'],*p); sky=exposure(s,*p,n['height_cm'])
            if role=='rest-seat':
                put(role,{'xz_cm':list(p),'footprint_xz_cm':list(box),'ground_y_cm':n['height_cm'],
                    'faces_xz':[0,-hand],'size_cm':[156,54,45],'condition':'weathered' if mode=='abandoned' else 'maintained',
                    'cause':f"resting beside the path from street to {s['demand']}-slot residential entrance; neither carriageway, stoop nor passage occupied",
                    'free_margin_beyond_protected_corridor_cm':abs(dz)-half[1]-band});break
            form=flora(n,sky,mode,years)
            if not form:rejected.setdefault(role,[]).append('soil-moisture-light-care');continue
            put(role,{'xz_cm':list(p),'footprint_xz_cm':list(box),'ground_y_cm':n['height_cm'],'form':form[0],
                 'height_cm':form[1],'natural_sample':n,'host_sky_rays_clear_of_3':sky,
                 'cause':'unsealed verge outside pedestrian traffic; source substrate and dampness, host shade, care history govern growth'});break
    # Fixed doorway jamb, facing road. No cap/lintel or fabricated independent post required.
    jamb=min(s['mount'],key=lambda q:side*(geom(q)[1]+geom(q)[3]))
    a=geom(jamb); lamp=[floor(a[2]+4),round((a[1]+a[3])/2),jamb['y_range_cm'][1]-15]
    support_y=jamb['y_range_cm'];need(support_y[0]+10<lamp[2]<support_y[1]-5 and not hit(rect(lamp[0],lamp[1],4,8),s['sweep']),'fixture overlaps leaf')
    put('door-luminaire',{'xyz_cm':[lamp[0],lamp[2],lamp[1]],'size_cm':[8,12,16],
        'outward_xz':[1,0],'support':'external-door-fixed-reveal','operation':'off',
        'supply':'unverified','condition':'disused' if mode=='abandoned' else 'fixture-only',
        'cause':'illuminate the actual entry threshold when served; no source circuit or supply authorizes light emission'})
    meta['declined']=rejected;return meta
def main():
    a=argparse.ArgumentParser(description=__doc__)
    for k in PINS:a.add_argument(k,type=Path)
    a.add_argument('--maintenance',choices=('abandoned','maintained'),default='abandoned')
    a.add_argument('--years',type=int,default=12);a.add_argument('--epoch',type=int,default=6)
    p=a.parse_args();print(json.dumps(generate(parse({k:getattr(p,k).read_bytes() for k in PINS}),p.maintenance,p.years,p.epoch),indent=2,sort_keys=True))
if __name__=='__main__':main()
