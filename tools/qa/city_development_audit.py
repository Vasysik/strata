"""Independent QA of A04's provisional, real urban development export.
No generation, canonical encoding, geometry creation, or game acceptance.
"""
import argparse
import collections
import hashlib
import itertools
import json
import re
import unittest
import zipfile
from pathlib import Path

WORLD = '347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b'
HEAD = '47acf4169c5e13febf4d52880c9579f763e3f36b'
ZIP = 'd0163e192085340e9bee9810a44ddd6c575c6e7f0d197ae9a9c24ef1a9f5fa69'


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(b):
    return hashlib.sha256(b).hexdigest()


def unique(rows):
    result = {x['id']: x for x in rows}
    need(len(result) == len(rows) and all(re.fullmatch('[a-f0-9]{64}', k) for k in result), 'duplicate/invalid ID')
    return result


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def disjoint(bounds):
    need(all(a[0] < a[2] and a[1] < a[3] for a in bounds), 'invalid footprint')
    need(not any(overlaps(a, b) for a, b in itertools.combinations(bounds, 2)), 'overlapping footprints')


def xz(p):
    return (p[0], p[2])


def path_check(path, step):
    need(len(path) >= 2 and all(len(p) == 3 and all(type(x) is int for x in p) for p in path), 'invalid path')
    for a, b in zip(path, path[1:]):
        run = abs(a[0] - b[0]) + abs(a[2] - b[2])
        need(0 < run <= step and abs(a[1]-b[1])*1000 <= 120*run, 'path step/slope')


def chunk_index(lots):
    chunks = collections.defaultdict(list)
    for lot in lots:
        x0, z0, x1, z1 = lot['footprint_cm']
        for x in range(x0//10000, (x1-1)//10000+1):
            for z in range(z0//10000, (z1-1)//10000+1):
                chunks[f'{x},{z}'].append(lot['building'])
    return {k: sorted(v) for k, v in chunks.items()}


def check(city, expected_index):
    need(city['schema'] == 'strata-urban-development-v1' and city['canonical_world'] is False
         and city['source_world'] == WORLD and city['status'] == 'development-only'
         and city['frozen_adapter_fmt'] == 'FAIL' and 'world_id' not in city, 'development isolation')
    events = unique(city['events'])
    need(all(len(e['predecessors']) == len(set(e['predecessors'])) and all(
        p in events and (events[p]['epoch'], events[p]['stage']) < (e['epoch'], e['stage'])
        for p in e['predecessors']) for e in events.values()), 'causal event order')
    need([f['epoch'] for f in city['frames']] == list(range(7)), 'epoch coverage')
    previous = {}
    metrics = []
    for frame in city['frames']:
        epoch = frame['epoch']
        need(sorted(t['town'] for t in frame['towns']) == [0, 1], 'town coverage')
        all_lots = []
        all_blocks = []
        for town in frame['towns']:
            tid = town['town']
            roads, blocks, lots = (unique(town[k]) for k in ('streets', 'blocks', 'lots'))
            old = previous.get(tid, {'lots': {}, 'blocks': {}, 'roads': {}, 'population': 0})
            need(set(old['lots']) <= set(lots) and set(old['blocks']) <= set(blocks)
                 and set(old['roads']) <= set(roads), 'fabric disappeared')
            for key, record in old['roads'].items():
                need(roads[key] == record, 'street identity changed')
            for key, record in old['blocks'].items():
                need(blocks[key] == record, 'block identity changed')
            adj = collections.defaultdict(set)
            for road in roads.values():
                a, b = tuple(road['a_cm']), tuple(road['b_cm'])
                need(a != b and (a[0] == b[0] or a[1] == b[1]), 'nonorthogonal street')
                path_check(road['path_cm'], 1000)
                need(xz(road['path_cm'][0]) == a and xz(road['path_cm'][-1]) == b, 'street endpoints')
                e = events[road['event']]
                need(e['kind'] == 'street' and e['subject'] == road['id'] and e['town'] == tid
                     and e['epoch'] == road['born'] <= epoch, 'street event')
                adj[a].add(b); adj[b].add(a)
            origin = tuple(town['origin_cm'])
            visited, queue = {origin}, [origin]
            while queue:
                for n in adj[queue.pop()] - visited:
                    visited.add(n); queue.append(n)
            need(set(adj) <= visited, 'disconnected street graph')
            block_bounds = {}
            for block in blocks.values():
                x, z = block['corner_cm']; s = block['size_cm']
                corners = [(x,z),(x+s,z),(x+s,z+s),(x,z+s)]
                required = {frozenset((a,b)) for a,b in zip(corners, corners[1:]+corners[:1])}
                actual = {frozenset((tuple(roads[k]['a_cm']),tuple(roads[k]['b_cm']))) for k in block['streets']}
                need(len(block['streets']) == 4 and required == actual and s > 0, 'block boundary streets')
                e = events[block['event']]
                need(e['kind'] == 'block' and e['subject'] == block['id'] and e['town'] == tid
                     and e['epoch'] == block['born'] <= epoch, 'block event')
                block_bounds[block['id']] = (x,z,x+s,z+s)
            all_blocks.extend(block_bounds.values())
            new, replaced, exact = [], 0, 0
            for lid, lot in lots.items():
                b = block_bounds[lot['block']]; x0,z0,x1,z1 = lot['footprint_cm']
                need(b[0] <= x0 < x1 <= b[2] and b[1] <= z0 < z1 <= b[3], 'lot outside block')
                need(lot['street'] in blocks[lot['block']]['streets'], 'lot street unrelated')
                road = roads[lot['street']]
                path = lot['approach_cm']; path_check(path, 100)
                need(path[-1] == lot['entrance_cm'], 'approach endpoint')
                ex, ez = xz(lot['entrance_cm'])
                need(x0 <= ex <= x1 and z0 <= ez <= z1 and (ex in (x0,x1) or ez in (z0,z1)), 'entrance not on footprint boundary')
                sx, sz = xz(path[0]); a, b = road['a_cm'], road['b_cm']
                need(min(a[0],b[0]) <= sx <= max(a[0],b[0]) and min(a[1],b[1]) <= sz <= max(a[1],b[1]), 'approach not on street segment')
                exact += path[0] in road['path_cm']
                need(0 <= lot['occupancy'] <= lot['housing'] and lot['jobs'] >= 0
                     and 0 <= lot['pad_relief_cm'] <= 200 and lot['grade_delta_cm'] == 0
                     and (not lot['abandoned'] or lot['occupancy'] == 0), 'lot capacity/ground')
                e = events[lot['event']]
                need(e['subject'] == lot['building'] and e['town'] == tid and e['epoch'] <= epoch, 'lot event binding')
                if lid not in old['lots']:
                    new.append(lot)
                    need(lot['born'] == lot['building_epoch'] == epoch and e['kind'] == 'construction'
                         and blocks[lot['block']]['event'] in e['predecessors'], 'construction birth')
                else:
                    last = old['lots'][lid]
                    need(all(lot[k] == last[k] for k in ('born','block','street','footprint_cm','entrance_cm','approach_cm')), 'parcel relocation')
                    if last['building'] != lot['building']:
                        replaced += 1
                        need(lot['building_epoch'] == epoch and e['kind'] == 'replacement'
                             and last['event'] in e['predecessors'], 'replacement lineage')
                    elif lot['event'] != last['event']:
                        need(last['event'] in e['predecessors'] and e['kind'] in ('closure','decay'), 'decline lineage')
            all_lots.extend(lots.values())
            need(len({l['building'] for l in lots.values()}) == len(lots), 'duplicate active construction')
            m = town['metrics']; pop = sum(l['occupancy'] for l in lots.values()); cap = sum(l['housing'] for l in lots.values())
            jobs = sum(l['jobs'] for l in lots.values() if not l['abandoned'])
            need(pop == m['population'] <= cap == m['housing'] and jobs == m['jobs']
                 and m['migration'] == pop-old['population'] and m['lot_count'] == len(lots)
                 and replaced == m['replacements'] and len(new) == m['infill']+m['expansion'], 'aggregate conservation')
            footprint = sum((l['footprint_cm'][2]-l['footprint_cm'][0])*(l['footprint_cm'][3]-l['footprint_cm'][1]) for l in lots.values())
            area = sum(b['size_cm']**2 for b in blocks.values())
            metrics.append({'epoch':epoch,'town':tid,'lots':len(lots),'blocks':len(blocks),'streets':len(roads),
                            'population':pop,'housing_capacity':cap,'jobs':jobs,'footprint_m2':footprint/10000,
                            'block_area_m2':area/10000,'footprint_share':footprint/area if area else 0,
                            'infill_prior_epoch_blocks':sum(l['block'] in old['blocks'] for l in new),
                            'new_lots_in_new_blocks':sum(l['block'] not in old['blocks'] for l in new),
                            'producer_infill':m['infill'],'replacements':replaced,
                            'abandoned':sum(l['abandoned'] for l in lots.values()),'exact_street_attachments':exact,
                            'rail_intersections':sum(s['rail_intersection'] for s in roads.values()),
                            'uses':dict(collections.Counter(l['use'] for l in lots.values()))})
            previous[tid] = {'lots':lots,'blocks':blocks,'roads':roads,'population':pop}
        disjoint(all_blocks)
        disjoint([l['footprint_cm'] for l in all_lots])
        need(len({l['id'] for l in all_lots}) == len({l['building'] for l in all_lots}) == len(all_lots), 'cross-town identity collision')
    need(chunk_index(all_lots) == expected_index, 'chunk index mismatch')
    final = metrics[-2:]
    return {'events':len(events),'frames':len(city['frames']),'metrics':metrics,'final_lots':sum(t['lots'] for t in final),
            'final_blocks':sum(t['blocks'] for t in final),'final_streets':sum(t['streets'] for t in final),
            'final_population':sum(t['population'] for t in final),'prior_epoch_infill':sum(t['infill_prior_epoch_blocks'] for t in metrics),
            'final_exact_attachments':sum(t['exact_street_attachments'] for t in final),'chunks':len(expected_index),
            'development_data_checks':'PASS','demand_counterfactuals':'not proven','engineering_and_geometry':'not accepted',
            'canonical_city':'not approved','game_acceptance':False}


def audit(path, out):
    with path.open('rb') as f:
        need(hashlib.file_digest(f,'sha256').hexdigest() == ZIP, 'unexpected A04 ZIP')
    with zipfile.ZipFile(path) as z:
        names=z.namelist(); need(len(names)==len(set(names)) and len(names)==16, 'archive inventory')
        receipt={}
        for line in z.read('SHA256SUMS').decode().splitlines():
            h,n=line.split('  ./',1)
            need(re.fullmatch('[a-f0-9]{64}',h) and re.fullmatch('[A-Za-z0-9_.-]+',n) and n not in receipt, 'receipt path')
            receipt[n]=h
        need(set(names)==set(receipt)|{'SHA256SUMS'} and all(digest(z.read(n))==h for n,h in receipt.items()), 'archive file digest')
        need(z.read('source-sha.txt').decode().strip()==HEAD and z.read('forward.tsv')==z.read('reverse.tsv'), 'source/order parity')
        result=check(json.loads(z.read('city.json')),json.loads(z.read('chunk-index.json')))
        result.update(artifact=15557270735,source=HEAD,zip_sha256=ZIP,verified_files=len(receipt),
                      city_sha256=digest(z.read('city.json')),strict_status=z.read('strict-status.tsv').decode(),forward_reverse_equal=True)
    out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='metrics'},indent=2))


class Tests(unittest.TestCase):
    def test_overlap(self):
        disjoint([(0,0,1,1),(1,0,2,1)])
        with self.assertRaises(ValueError):
            disjoint([(0,0,2,2),(1,1,3,3)])

    def test_negative_chunk(self):
        self.assertEqual(chunk_index([{'footprint_cm':[-10001,-1,1,1],'building':'a'}]),
                         {f'{x},{z}':['a'] for x in (-2,-1,0) for z in (-1,0)})

    def test_slope(self):
        path_check([[0,0,0],[100,12,0]],100)
        with self.assertRaises(ValueError):
            path_check([[0,0,0],[100,13,0]],100)


if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('archive',nargs='?',type=Path);p.add_argument('report',nargs='?',type=Path);a=p.parse_args()
    if a.self_test:
        unittest.main(argv=[__file__])
    else:
        audit(a.archive,a.report)
