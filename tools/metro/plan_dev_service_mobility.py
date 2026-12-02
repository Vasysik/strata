#!/usr/bin/env python3
"""Opt-in modeled service programs, explicitly separate from old world and route admission."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import hashlib
import heapq
import io
import json
from math import isqrt
from pathlib import Path
import zipfile

ARCHIVE = '1b3d72ae124ba2fb871f1c0491a7fa7917b1568ffc4ce4440e3db254124b4c17'
ASSIGN = '941f6c874369ad999f7a02a90fef3839bad7102dd9eabb970fd5a07a1d3b6e63'
METRO = '5b6b970241b4eb082e6ca44c848d4464acda678a003d485c9af26d6ee8ad39f4'
# Explicit hypothetical successor service policy: not historical rates or travel observations.
POLICY = {
    'id': 'WEST_PILOT_PROGRAMS_V1', 'town': 1, 'epoch': 3,
    'reference_week': 'one modeled operating week at epoch 3, not present-day abandoned city',
    'priority': ['district_housing_repairs_intake', 'industrial_tool_exchange_counter'],
    'scenario_labels': ['reduced', 'reference', 'extended'],
    'scenario_sessions_per_week': [1, 2, 4], 'appointments_per_session': 6,
    'profiles': {
        'district_housing_repairs_intake': {'origin': 'housing', 'slot_group': 24},
        'industrial_tool_exchange_counter': {'origin': 'workshop', 'slot_group': 32},
    },
    'distance_budgets_cm': [20000, 30000, 40000], 'baseline_distance_cm': 30000,
    'arrival_mode_assumption': 'walk between source parcel-mouth anchors via planned street centerlines',
    'duty_or_appointment_observed': False,
}

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), ensure_ascii=True).encode()

def sha(b):
    return hashlib.sha256(b).hexdigest()

def verify(ok, msg):
    if not ok:
        raise ValueError(msg)

def xy(s):
    return [tuple(map(int, p.split(','))) for p in s.split(';')]

def length(a, b):
    # Nearest integer centimetre, never host-dependent floating point.
    n = sum((x-y)**2 for x, y in zip(a,b))
    return (isqrt(4*n)+1)//2

@dataclass(frozen=True)
class Lot:
    id: str
    aid: str
    road: str
    era: int
    use: str
    units: int
    point: tuple
    mouth: tuple
    prior: int
    quota: int
    side: int

def read(archive, assignments):
    verify(sha(archive) == ARCHIVE, 'ARCHIVE_HASH_MISMATCH')
    verify(sha(assignments) == ASSIGN, 'ASSIGNMENT_HASH_MISMATCH')
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        native = z.read('-1_0/metro.tsv')
    verify(sha(native) == METRO, 'METRO_HASH_MISMATCH')
    return decode([r.split('\t') for r in native.decode().splitlines()],
                  [r.split('\t') for r in assignments.decode().splitlines()])

def decode(rows, assignments):
    h, = [r for r in rows if r[0]=='H']
    head, = [r for r in assignments if r[0]=='H']
    verify(head[1:]==[h[2], 'LOT_ASSIGNMENT_DEV1'] and h[3:5]==['-1','0'], 'CONTEXT_MISMATCH')
    t,e = str(POLICY['town']), str(POLICY['epoch'])
    def frame(k):
        one, = [r for r in rows if r[:3]==[k,t,e]]
        return list(map(int, one[3:]))
    f, eco = frame('F'), frame('E')
    roads = {r[2]:(xy(r[5]),int(r[3]),int(r[4])) for r in rows
             if r[:2]==['S',t] and int(r[3])<=int(e)}
    aa = {a[2]:a for a in assignments if a[0]=='A' and a[5]==t and int(a[6])<=int(e)}
    lots = {}
    for r in rows:
        if r[:2]!=['L',t] or int(r[4])>int(e):
            continue
        a = aa[r[2]]
        coords,era,width=roads[r[3]]
        verify(a[3]==r[3] and a[6:8]==r[4:6] and a[11]==r[6] and int(a[15])==width
               and len(coords)==2 and era<=int(r[4]), 'LOT_ASSIGNMENT_FRONTAGE_MISMATCH')
        point, mouth = xy(r[8])
        verify(tuple(x+y for x,y in zip(*coords))==tuple(2*x for x in point), 'NONMIDPOINT_ATTACH')
        lots[r[2]]=Lot(r[2],a[1],r[3],int(r[4]),r[5],int(r[6]),point,mouth,
                       int(a[10]),int(a[9]),int(a[12]))
    verify(len(roads)==f[5] and len(lots)==len(aa)==f[6], 'FRAME_SCOPE_MISMATCH')
    # Aggregate workshop and residential counts can only cap cohort allocations; not individual placements.
    for use, expected in [('housing',f[2]),('workshop',f[3]),('public',f[4])]:
        verify(sum(l.units for l in lots.values() if l.use==use)==expected, 'CAPACITY_LEDGER_MISMATCH')
    return h, f, eco, roads, lots

def paths(roads, d):
    adj=defaultdict(list)
    for rid,(coords,_,_) in sorted(roads.items()):
        a,b=coords
        mid=tuple((x+y)//2 for x,y in zip(a,b))
        for p,q in [(a,mid),(mid,b)]:
            adj[p].append((length(p,q),q,rid)); adj[q].append((length(p,q),p,rid))
    # Stable edge and coordinate order only break equal-length route ties. Distance-only model.
    todo=[(0,d)]; dist={d:0}; via={}
    while todo:
        n,p=heapq.heappop(todo)
        if n!=dist[p]:continue
        for w,q,road in sorted(adj[p]):
            if n+w<dist.get(q,10**18):
                dist[q]=n+w; via[q]=(p,road); heapq.heappush(todo,(n+w,q))
    return dist,via

def road_path(src,dst,via):
    p=src.point; ans=[src.road]
    while p!=dst.point:
        p,r=via[p]
        if ans[-1]!=r:ans.append(r)
    if ans[-1]!=dst.road:ans.append(dst.road)
    return ans

def prepare(data):
    h,f,eco,roads,lots=data
    public=sorted((l for l in lots.values() if l.use=='public' and l.era==POLICY['epoch']
                   and l.quota>l.prior),key=lambda l:(l.prior,l.id))
    base={}
    for d in public:
        dist,via=paths(roads,d.point)
        base[d.id]=(via,sorted((dist[l.point]+length(l.point,l.mouth)+length(d.point,d.mouth),l.id)
                          for l in lots.values() if l.use!='public' and l.point in dist))
    return public,base

def allocation(candidates,lots,group):
    # Each session assumes at most one booking / group of capacity slots per origin.
    # Retain earlier bookings when extending sessions. Rotation gives each eligible origin a turn.
    counts=defaultdict(int); schedules={}
    for sessions in POLICY['scenario_sessions_per_week']:
        quota=sessions*POLICY['appointments_per_session']
        while sum(counts.values())<quota:
            changed=False
            for _,sid in candidates:
                if counts[sid]<lots[sid].units*sessions//group:
                    counts[sid]+=1; changed=True
                if sum(counts.values())>=quota:break
            if not changed:break
        schedules[sessions]=dict(counts)
    return schedules

def proposal_set(data,prepared,budget):
    h,f,eco,roads,lots=data; public,base=prepared; out=[]; used=set()
    for name in POLICY['priority']:
        profile=POLICY['profiles'][name]; kind=profile['origin']; group=profile['slot_group']
        # A partial housing fill has no per-lot distribution; decline rather than uniformly impute it.
        refuse=None
        if not (f[1]>0 and f[0]//4>f[4] and eco[3]>0):refuse='NO_MODELED_PUBLIC_SHORTFALL_OR_SERVICE_ECONOMY'
        elif kind=='housing' and f[1]!=f[2]:refuse='UNKNOWN_RESIDENTIAL_COHORT_DISTRIBUTION'
        elif kind=='workshop' and not (eco[2]>0 and eco[4]>0 and f[3]>0):refuse='NO_ACTIVE_EXTRACTION_AND_WORKSHOP_CONTEXT'
        ranked=[]
        for d in public:
            if refuse or d.id in used:continue
            via,options=base[d.id]
            eligible=[(n,i) for n,i in options if n<=budget and lots[i].use==kind]
            # Source-normalized catchment coverage; shorter routes score more.
            score=sum(lots[i].units*(budget+1-n) for n,i in eligible)
            if eligible and score>0 and any(lots[i].units*4//group for _,i in eligible):
                ranked.append((-score,d.prior,d.id,eligible))
        if not ranked:
            out.append({'proposal':name,'refusal':refuse or 'NO_REACHABLE_ELIGIBLE_DISTINCT_FRONTAGE'});continue
        ranked.sort(); neg,prior,did,eligible=ranked[0]; d=lots[did]; via,_=base[did]
        if len(ranked)>1 and ranked[1][:2]==ranked[0][:2]:
            out.append({'proposal':name,'refusal':'INDISTINGUISHABLE_PROGRAM_SITES'});continue
        used.add(did); s=allocation(eligible,lots,group); trips=[]
        for distance,sid in eligible:
            counts=[s[k].get(sid,0) for k in POLICY['scenario_sessions_per_week']]
            if not counts[-1]:continue
            l=lots[sid]; route=road_path(l,d,via)
            trips.append({'origin_lot':sid,'origin_assignment':l.aid,'origin_activation_epoch':l.era,
                          'origin_capacity_units':l.units,'origin_mouth_cm':l.mouth,'origin_frontage_side':l.side,
                          'destination_lot':did,'destination_mouth_cm':d.mouth,
                          'direction':'origin_to_service_only', 'walking_alignment_cm':distance,
                          'opposite_sides_same_frontage':l.road==d.road and l.side==-d.side,
                          'at_grade_vs_separated':'NOT_COMPARED_NO_ATTESTED_CROSSING_CONFLICT',
                          'street_ids':route,'newest_street_epoch':max(roads[r][1] for r in route),
                          'scenario_bookings':counts,'conditional_arrivals_range':[0,counts[-1]]})
        out.append({'proposal':name,'status':'UNBUILT_HISTORICAL_SCENARIO_PROPOSAL','destination_lot':did,
                    'destination_assignment':d.aid,'destination_source_era':d.era,'destination_frontage':d.road,
                    'destination_frontage_side':d.side,'source_budget_unfilled_at_allocation':d.quota-d.prior,
                    'unassigned_competing_uses':['other generic public services'],
                    'active_portal':None,'planning_score_capacity_cm':-neg,'eligible_origins':len(eligible),
                    'eligible_origin_capacity_units':sum(lots[i].units for _,i in eligible),
                    'visit_unit':'one hypothetical inbound booking per modeled operating week',
                    'evidence_class':'conditional policy scenario; no observed trips, occupants or walkable doors',
                    'scenario_totals':[sum(v.values()) for v in s.values()],'od':trips})
    return out

def plan(data):
    h,f,e,roads,lots=data; prep=prepare(data)
    cases={b:proposal_set(data,prep,b) for b in POLICY['distance_budgets_cm']}
    main=cases[POLICY['baseline_distance_cm']]
    return {'schema':'STRATA_DEV_DIRECTED_SERVICE_PROPOSALS_1','policy':POLICY,'policy_sha256':sha(canonical(POLICY)),
            'source':{'archive_sha256':ARCHIVE,'west_metro_sha256':METRO,'assignments_sha256':ASSIGN,
                      'context':h[2],'nature_sha256':h[8],'town':1,'epoch':3,
                      'town_frame':dict(zip(['population_target','modeled_housed','housing_slots','workshop_job_slots',
                                           'public_capacity','streets','lots'],f)),
                      'economy_frame':dict(zip(['food_support','farm_jobs','extraction_job_proxy','service_job_proxy',
                                               'extracted','remaining_ore','unconstrained_people','demand'],e))},
            'proposals':main,'sensitivity':{str(b):[{k:p[k] for k in ('proposal','destination_lot','scenario_totals',
                            'eligible_origins','refusal') if k in p} for p in pp] for b,pp in cases.items()},
            'choice_limits':{'public_service_identity':'counterfactual policy alternatives; native service unspecified',
                             'directed_walks':'conditional scheduled demand at planned mouths, not trips made',
                             'crossing_decision':'BLOCKED_NO_ATTESTED_CROSSING_NEED',
                             'alignment_admission':'NOT_ASSESSED_NO_FOOTWAY_PORTALS_OR_TRAFFIC_CONFLICT',
                             'engineering_admission':False,'world_mutated':False,'observed_trips':None}}

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source47',type=Path);ap.add_argument('west_assignments',type=Path)
    ap.add_argument('--enable-pilot-programs',action='store_true',required=True)
    a=ap.parse_args()
    print(canonical(plan(read(a.source47.read_bytes(),a.west_assignments.read_bytes()))).decode())

if __name__=='__main__':main()
