"""LG1: opt-in district mineral sorting and reference-store flow. Never issues WorldId or admissions."""
import argparse
import hashlib
import heapq
import io
import json
from collections import defaultdict
from dataclasses import dataclass
from math import isqrt
from pathlib import Path
import struct
import zipfile

ARCHIVE = '1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17'
ASSIGN = '941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63'
METRO = '5b6b970241b4eb082e6ca44c848d4464acda678a003d485c9af26d6ee8ad39f4'
NATURE = '8db13e47e553de24a244dbb3328175013f7ae5cea5c6973037c7eaac66fc12c7'
REPAIR = '4a692fce4b213225d392c67bd6546b41e800ccd79cc0907819b6056edd7b7ac8'
POLICY = {
    'scenario': 'LG1-West-01', 'region': [-1,0], 'town': 1, 'activation_epoch': 2,
    'unit': 'source ore model-unit; neither tonnes nor measured samples',
    'workshop_slots_per_feed_unit': 4, 'workshop_slots_per_store_cell': 2, 'bulk_cells_per_workshop_slot': 1,
    'feed_units_per_reference_unit': 4, 'max_leg_cm': 30000,
    'use': 'partition source ore into a retained reference portion and a bulk remainder for comparison of extraction batches',
    'material_identity': 'unspecified source ore; no grade, metallurgy or real mine inferred',
    'no_reprogram': [REPAIR],
}


def need(ok, msg):
    if not ok: raise ValueError(msg)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def wire(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()


def xz(s):
    return tuple(tuple(map(int, p.split(','))) for p in s.split(';'))


def cm(p, q):
    return (isqrt(4*sum((x-y)**2 for x,y in zip(p,q)))+1)//2


@dataclass(frozen=True)
class Shop:
    lot: str
    event: str
    road: str
    epoch: int
    prior: int
    slots: int
    attach: tuple
    mouth: tuple


def unique(items):
    items = list(items)
    result = dict(items)
    need(len(result)==len(items), 'DUPLICATE_KEY')
    return result


def read(archive, assignments):
    need(sha(archive)==ARCHIVE and sha(assignments)==ASSIGN, 'SOURCE_DIGEST')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        native=z.read('-1_0/metro.tsv'); raw=z.read('-1_0/nature.bin')
    return read_members(native, raw, assignments)


def read_members(native, raw, assignments):
    need(sha(native)==METRO and sha(raw)==NATURE and sha(assignments)==ASSIGN, 'MEMBER_DIGEST')
    return decode(native, raw, assignments)


def decode(native, raw, assignments):
    rows=[r.split('\t') for r in native.decode().splitlines()]
    a=[r.split('\t') for r in assignments.decode().splitlines()]
    h,=[r for r in rows if r[0]=='H']
    need(h[3:5]==['-1','0'] and h[6:]==['SCENARIO_NOT_CANONICAL','economy',NATURE] and
         a[0]==['H',h[2],'LOT_ASSIGNMENT_DEV1'], 'CONTEXT')
    need(len(raw)==53860 and raw[:8]==b'STRNATD1' and raw[8:40].hex()==h[1] and
         struct.unpack_from('<HHqqIHH',raw,40)==(0,41,-400000,0,10000,32,0), 'NATURE_FRAME')
    def town(k): return [r for r in rows if r[:2]==[k,'1']]
    roads=unique((r[2],(int(r[3]),int(r[4]),xz(r[5]))) for r in town('S'))
    events=unique((r[2],r) for r in a[1:] if r[5]=='1')
    shops={}
    for r in town('L'):
        key=r[2]; ev=events[key]; age=int(r[4]); rid=r[3]
        need(ev[2:4]==r[2:4] and ev[6:8]==r[4:6] and ev[11]==r[6] and
             int(ev[15])==roads[rid][1] and roads[rid][0]<=age, 'LOT_BINDING')
        if r[5]!='workshop': continue
        p,m=xz(r[8]); a0,b=roads[rid][2]
        need(tuple(2*v for v in p)==tuple(x+y for x,y in zip(a0,b)), 'MOUTH_ATTACH')
        shops[key]=Shop(key,ev[1],rid,age,int(ev[10]),int(r[6]),p,m)
    E=unique((int(r[2]),tuple(map(int,r[3:]))) for r in town('E'))
    F=unique((int(r[2]),tuple(map(int,r[3:]))) for r in town('F'))
    need(sorted(E)==sorted(F)==list(range(7)), 'MISSING_ERAS')
    counted,=town('C')
    def cell(i,j):
        return struct.unpack_from('<iiI8HbbBB',raw,68+32*(j*41+i))
    source={}
    for j in range(20):
        for i in range(20,40):
            c=cell(i,j)
            if c[-2]==0 and not c[-1]&2 and c[6]>100 and c[5]<800 and c[3]<=120 and c[10]==2:
                p=(-400000+i*10000,j*10000)
                source[p]={'index':[i,j],'xz_cm':p,'sample_height_cm':c[0],
                           'nature_cell_offset':68+32*(j*41+i),'class':'dry_ore_proxy'}
    n=len(source)
    need(n==int(counted[4]) and E[0][5]==n*240, 'ORE_CELL_RESERVE')
    for ep in range(7):
        need(sum(s.slots for s in shops.values() if s.epoch<=ep)==F[ep][3], 'JOB_CAPACITY')
        if ep:
            need(E[ep-1][5]==E[ep][4]+E[ep][5] and E[ep][4]==min(E[ep-1][5],n*(0,0,20,45,65,90,90)[ep]),'ORE_CONTINUITY')
    rail=[r for r in rows if r[0]=='R' and 'RAIL' in r[3] and '1' in r[1:3]]
    return {'context':h[2], 'roads':roads,'shops':shops,'sources':source,'n':n,'E':E,'F':F,
            'rail_proposals':len(rail)}


def graph(roads, ep):
    adj=defaultdict(list)
    for rid,(born,width,ends) in sorted(roads.items()):
        if born>ep: continue
        p,q=ends
        need(all((i+j)%2==0 for i,j in zip(p,q)), 'UNREPRESENTABLE_STREET_MIDPOINT')
        mid=tuple((i+j)//2 for i,j in zip(p,q))
        for x,y in [(p,mid),(mid,q)]:
            if x==y: continue
            adj[x].append((y,rid,cm(x,y))); adj[y].append((x,rid,cm(x,y)))
    return adj


def shortest(adj,p):
    todo=[(0,p)]; dist={p:0}; via={}
    while todo:
        d,node=heapq.heappop(todo)
        if dist[node]!=d: continue
        for other,rid,w in sorted(adj.get(node,())):
            if d+w<dist.get(other,10**18):
                dist[other]=d+w; via[other]=(node,rid); heapq.heappush(todo,(d+w,other))
    return dist,via


def trace(via, start, end):
    here=end; path=[]
    while here!=start:
        there,rid=via[here]; path.append((here,there,rid)); here=there
    return path


def leg(path, roads):
    segments=[{'from_xz_cm':p,'to_xz_cm':q,'source_street':r,'cm':cm(p,q),
               'kind':'planned_street' if r else 'native_parcel_mouth_attachment'} for p,q,r in path]
    need(all(a['to_xz_cm']==b['from_xz_cm'] for a,b in zip(segments,segments[1:])), 'BROKEN_ROUTE')
    return {'distance_cm':sum(s['cm'] for s in segments), 'segments':segments,
            'newest_street_epoch':max((roads[r][0] for _,_,r in path if r), default=0)}


def choose(d, max_leg_cm):
    """Fixed roles at first extracting epoch, no selecting new facilities every period."""
    age=POLICY['activation_epoch']; adj=graph(d['roads'],age)
    eligible=sorted((s for s in d['shops'].values() if s.epoch<=age and s.lot not in POLICY['no_reprogram']),
                    key=lambda s:(s.epoch,s.prior,s.lot))
    if len(eligible)<2: return None,'NO_TWO_DISTINCT_WORKSHOP_ALLOCATIONS'
    if not any(p in adj for p in d['sources']): return None,'NO_DRY_ORE_SAMPLE_AT_STREET_NODE'
    for proc in eligible:
        ds,via=shortest(adj,proc.attach)
        loading=[(ds[p]+cm(proc.attach,proc.mouth),p) for p in d['sources'] if p in ds and p in adj]
        unloading=[(ds[s.attach]+cm(proc.attach,proc.mouth)+cm(s.attach,s.mouth),s.prior,s.lot,s)
                   for s in eligible if s!=proc and s.attach in ds]
        if not loading or not unloading: continue
        l0,p=min(loading); l1,_,_,store=min(unloading)
        if max(l0,l1)>max_leg_cm: continue
        path1=trace(via,proc.attach,p)+[(proc.attach,proc.mouth,None)]
        back=trace(via,proc.attach,store.attach)
        path2=[(proc.mouth,proc.attach,None)]+[(q,p0,r) for p0,q,r in back[::-1]]+[(store.attach,store.mouth,None)]
        a,b=(leg(path,d['roads']) for path in (path1,path2))
        need(a['distance_cm']==l0 and b['distance_cm']==l1,'ROUTE_LENGTH')
        return (proc,store,p,a,b),None
    return None,'NO_TWO_CONNECTED_LEGS_WITHIN_CARRY_BUDGET'


def allocate(ep,d,proc,store,opening,bulk_open,selected_remaining):
    E=d['E'][ep]; n=d['n']
    need(n>0 and E[4]%n==0 and E[5]%n==0,'NONUNIFORM_RESOURCE_UNRESOLVED')
    credit=E[4]//n
    need(selected_remaining==credit+E[5]//n,'CELL_ACCOUNTING')
    rack=store.slots//POLICY['workshop_slots_per_store_cell']
    ratio=POLICY['feed_units_per_reference_unit']
    bulk_cap=proc.slots*POLICY['bulk_cells_per_workshop_slot']
    need(0<=opening<=rack and 0<=bulk_open<=bulk_cap, 'STORE_OPENING')
    available=min(credit,proc.slots//POLICY['workshop_slots_per_feed_unit'],(rack-opening)*ratio,
                  (bulk_cap-bulk_open)//(ratio-1)*ratio)
    feed=(available//ratio)*ratio
    reason=None
    if not credit: reason='NO_EXTRACTION_IN_SOURCE_FRAME'
    elif ep<max(proc.epoch,store.epoch): reason='FACILITIES_NOT_YET_ALLOCATED'
    elif d['F'][ep][3]<=0 or E[2]<=0: reason='NO_INDUSTRIAL_LABOUR_CONTEXT'
    elif opening==rack: reason='REFERENCE_STORE_FULL'
    elif bulk_cap-bulk_open<ratio-1: reason='BULK_BIN_FULL'
    elif feed==0: reason='INSUFFICIENT_COMPLETE_SAMPLE_BATCH'
    if reason: feed=0
    kept=feed//ratio; bulk=feed-kept
    # Untaken district output is not a new export, tailings or an invented use.
    return {'epoch':ep,'district_extracted':E[4],'district_reserve_end':E[5],
            'one_cell_open':selected_remaining,'one_cell_extracted':credit,'one_cell_reserve_end':E[5]//n,
            'district_output_not_assigned_here':E[4]-feed,'received_and_sorted':feed,
            'bulk_added':bulk,'bulk_open':bulk_open,'bulk_end':bulk_open+bulk, 'bulk_capacity':bulk_cap,'reference_to_store':kept,
            'store_open':opening,'store_end':opening+kept,'store_capacity':rack,'refusal':reason}


def plan(d,budget=POLICY['max_leg_cm']):
    chosen,why=choose(d,budget)
    base={'schema':'STRATA_DEV_SUPPLY_LG1','source':{'archive':ARCHIVE,'west_metro':METRO,'west_nature':NATURE,
          'west_assignments':ASSIGN,'planning_context':d['context'],'dry_ore_cells':d['n'],
          'rail_proposals_involving_town':d['rail_proposals']},'policy':POLICY,'leg_budget_cm':budget,
          'authority':'optional generated study, not history committed in 004 or traffic observed in the game',
          'present_abandoned_world':{'active_shipments':0,'stock_observed':None,'machine_state_observed':None},
          'physical_admission':False,'public_network':False,'world_mutated':False}
    if not chosen: return dict(base,refusal=why,eras=[],fixtures=[])
    proc,store,p,a,b=chosen
    opening=0; bulk=0; rem=240; eras=[]
    for ep in range(7):
        row=allocate(ep,d,proc,store,opening,bulk,rem); eras.append(row)
        opening=row['store_end']; bulk=row['bulk_end']; rem=row['one_cell_reserve_end']
    def facility(s,f):
        return {'role':f,'allocation':s.event,'lot':s.lot,'purpose':'workshop','job_slots_not_workers':s.slots,
                'allocated_epoch':s.epoch,'frontage':s.road,'native_mouth_xz_cm':s.mouth}
    source=d['sources'][p]
    fixtures=[]
    if any(r['received_and_sorted'] for r in eras):
        fixtures=[{'later_fitout':'manual sorting surface and two segregated bins','lot':proc.lot,
                   'reason':'raw input divides into bulk retained at sorting and labelled reference share',
                   'modeled_bulk_peak':max(r['bulk_end'] for r in eras)},
                  {'later_fitout':'numbered reference rack','lot':store.lot,'reason':'bounded accumulated retained samples',
                   'modeled_peak_occupied':max(r['store_end'] for r in eras)}]
    return dict(base,refusal=None,source_handoff=dict(source,kind='hypothetical handoff on a native planned-street node; not a mine portal'),
                facilities=[facility(proc,'sample_sorting'),facility(store,'retained_material_reference_store')],
                legs={'source_to_sort':a,'sort_to_store':b},eras=eras,fixtures=fixtures,
                unadmitted={'rail_or_truck':'no admitted transfer siding, dock, vehicle or freight proof',
                'power_heat_pipes':'manual pilot creates no powered machinery, thermal load or pipe demand',
                'alignment':'native planning lines only; no continuous constructed pavement or load proof',
                'portals':'no admission of mine, operating addresses or walkable industrial interiors',
                'after_exhaustion':'no further local extraction credited; stock persistence, removal and ruin unknown'})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source47',type=Path,nargs='?'); parser.add_argument('west_assignments',type=Path,nargs='?')
    parser.add_argument('--escrow',type=Path,help='offline ZIP of exactly the three frozen western members')
    parser.add_argument('--enable-lg1',action='store_true',required=True)
    opt=parser.parse_args()
    if opt.escrow:
        if opt.source47 or opt.west_assignments: parser.error('choose original inputs or --escrow')
        # Bound known-small escrow before decoding ZIP directory; pin outer bytes too.
        need(opt.escrow.stat().st_size==145247,'ESCROW_SIZE')
        buf=opt.escrow.read_bytes()
        need(sha(buf)=='13cc85c10e63bdcaa5dbec53da3db54ff9b7556099debbb455988e6158ccd0b6','ESCROW_DIGEST')
        with zipfile.ZipFile(io.BytesIO(buf)) as z:
            d=read_members(*(z.read(k) for k in ('metro.tsv','nature.bin','lot-assignments.tsv')))
    else:
        if not opt.source47 or not opt.west_assignments: parser.error('require source47 and west_assignments')
        need(opt.source47.stat().st_size<=1000000 and opt.west_assignments.stat().st_size<=500000,'SOURCE_SIZE')
        d=read(opt.source47.read_bytes(),opt.west_assignments.read_bytes())
    print(wire(plan(d)).decode())


if __name__=='__main__': main()
