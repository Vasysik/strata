"""A00 input closure and cross-producer review. No city generation or codec.
Usage: python candidate-intake.py candidate-inputs.json ZIP_DIR STAGE_DIR
ZIP_DIR contains a00-<artifact>.zip; use a fresh STAGE_DIR.
Exit 1 is deliberate on the known blocked input candidate, after writing receipt.
"""
import csv
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def obj(z, name):
    return json.loads(z.read(name))


def csv_rows(z, name):
    return list(csv.DictReader(io.StringIO(z.read(name).decode())))


def hashes(z, entries, prefix=""):
    for name, digest in entries.items():
        need(sha(z.read(prefix + name)) == digest, f"bad receipt: {prefix}{name}")
    return len(entries)


def run(lock_path, archive_dir, stage):
    lock = json.loads(lock_path.read_text())
    need(lock["schema"] == "strata-a00-development-intake-v1", "schema")
    need(lock["official_world_id"] is None and lock["status"] == "BLOCKED_NOT_GAME", "release forbidden")
    world = lock["source_world"]
    city_sha = lock["source_city_sha256"]
    zips = {}
    need(not stage.exists(), "fresh stage directory required")
    for a in lock["artifacts"]:
        path = archive_dir / f"a00-{a['artifact']}.zip"
        need(sha(path.read_bytes()) == a["sha256"], f"archive hash {a['role']}")
        z = zipfile.ZipFile(path)
        names = z.namelist()
        need(len(names) == len(set(names)) and sum(f.file_size for f in z.infolist()) < 128 * 1024 * 1024, "archive size/duplicates")
        need(all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and '\\' not in n for n in names), "archive paths")
        zips[a["role"]] = z
    x, arm, terrain, city, arch, material, gpu, physics, game = [zips[k] for k in ('a01-x86','a01-arm','terrain','city','arch','materials','gpu','physics','game')]
    need(x.read('source.txt').strip() == arm.read('source.txt').strip() == lock['artifacts'][0]['head'].encode(), 'A01 origin')
    need(x.read('native.txt') == arm.read('native.txt') and obj(x,'stream.json') == obj(arm,'stream.json'), 'A01 cross architecture')
    need(terrain.read('strata_web.wasm') == x.read('strata_web.wasm') and terrain.read('world-stream.mjs') == x.read('world-stream.mjs'), 'A03/A01 exact runtime')
    receipts = {'terrain': hashes(terrain, obj(terrain,'SHA256SUMS.json')), 'materials': hashes(material,obj(material,'hashes.json'))}
    city_receipt = {name.removeprefix('./'): digest for digest,name in [line.split(maxsplit=1) for line in city.read('SHA256SUMS').decode().splitlines()]}
    receipts['city'] = hashes(city,city_receipt)
    need(city.read('forward.tsv') == city.read('reverse.tsv'), 'city order dependence')
    need(city.read('strict-status.tsv') == b'history_fmt\t0\nadapter_fmt\t0\n', 'city strict status')
    need(sha(city.read('city.json')) == city_sha and terrain.read('city-support/city.json') == city.read('city.json'), 'city bytes')
    need(city.read('source-sha.txt').strip() == lock['artifacts'][3]['head'].encode(), 'city revision')
    need(arch.read('head.txt').strip() == lock['artifacts'][4]['head'].encode(), 'architecture revision')
    r = obj(terrain,'city-support/terrain-receipt.json')
    need(r['city_sha256'] == city_sha and r['source_world'] == world and r['canonical_world'] is False, 'terrain city scope')
    c = obj(city,'city.json')
    need(c['source_world'] == world and c['canonical_world'] is False, 'city source scope')
    frames = [(f['epoch'],t) for f in c['frames'] for t in f['towns']]
    lots = [(e,t['town'],l) for e,t in frames for l in t['lots']]
    final = [(e,t,l) for e,t,l in lots if e == c['frames'][-1]['epoch']]
    support = csv_rows(terrain,'city-support/lots.csv')
    keys = {(str(e),str(t),l['id'],l['building'],l['event'],l['street']) for e,t,l in lots}
    skeys = {tuple(s[k] for k in ('epoch','town','parcel','building','event','street')) for s in support}
    need(keys == skeys and len(keys) == len(lots) == len(support), 'engineering lot join')
    streets = {(str(e),str(t['town']),s['id'],s['event']) for e,t in frames for s in t['streets']}
    srows = csv_rows(terrain,'city-support/streets.csv')
    need(streets == {tuple(s[k] for k in ('epoch','town','street','event')) for s in srows} and len(streets)==len(srows), 'engineering street join')
    catalog = obj(terrain,'catalog.json')
    need(catalog['world'] == world, 'catalog source world')
    tile_hash = {(l,x,z):h for l,x,z,h,_ in catalog['tiles']}
    source_tiles = csv_rows(terrain,'city-support/source-tiles.csv')
    for s in source_tiles:
        cx,cz=int(s['cx']),int(s['cz']);h=s['natural_c1_hash'];px,pz=cx//5,cz//5
        page=terrain.read(f'pages/0_{px}_{pz}.bin');i=((cz-pz*5)*5+cx-px*5)*1057
        need(tile_hash[0,cx,cz] == h == sha(b'STRATA/record/C1\0\x0a\0'+page[i:i+1057]), 'engineering tile bytes')
    support_hashes={s['natural_c1_hash'] for s in source_tiles}
    need(all(set(s['source_tile_hashes'].split(';')) <= support_hashes for s in support+srows), 'engineering source coverage')
    m = obj(material,'city/city-materials.json')
    need(m['source_city_sha256']==city_sha and m['source_world']==world and m['canonical_world'] is False and m['bindings']==[], 'material scope')
    need({(l['id'],l['building'],l['event']) for _,_,l in final}=={(p['parcel'],p['building'],p['history']) for p in m['profiles']} and len(m['profiles'])==len(final), 'material lineage join')
    for p in m['profiles']:
        l=next(l for _,_,l in final if l['id']==p['parcel'])
        need(p['birth_epoch']==l['building_epoch'] and p['lot_birth_epoch']==l['born'] and p['maintenance']==l['maintenance'], 'material temporal binding')
    need({s['id'] for f in c['frames'][-1]['towns'] for s in f['streets']}=={s['id'] for s in m['roads']}, 'material road join')
    for name,z,prefix in [('gpu',gpu,'alpha/site/'),('game',game,'')]:
        b=obj(z,prefix+'build.json');need(b['world_id']==world, '004 game regression scope')
        receipts[name]=hashes(z,b['assets'],prefix)+hashes(z,b['legacy']['files'],prefix+'legacy/')
    need(sha(physics.read('physics-site/strata_a07_controller.wasm'))==physics.read('wasm.sha256').decode().split()[0], 'physics wasm digest')
    for engine in ('node','chromium','firefox'):
        q=obj(physics,f'{engine}/result.json');need(q['worldId']==world and q['routePoints']==544 and q['ticks']=='9328' and q['recoveries']==q['droppedEvents']=='0' and len(q['transitions'])==8, 'physics regression result')
    absent_access=0
    for e,t in frames:
        roads={s['id']:s for s in t['streets']}
        absent_access += sum(l['approach_cm'][0] not in roads[l['street']]['path_cm'] for l in t['lots'])
    blockers = {'missing_briefs':sum('brief' not in l for _,_,l in final), 'missing_access_snapshots':absent_access,
        'threshold_above_boundary_snapshots':sum(int(s['max_surface_cm'])>int(s['entrance_y_cm']) for s in support),
        'threshold_above_boundary_final':sum(int(s['max_surface_cm'])>int(s['entrance_y_cm']) for s in support if s['epoch']==str(c['frames'][-1]['epoch'])),
        'rail_unresolved':r['rail_crossings_unresolved'],'dev_codec':'pending','actual_city_plan_bindings':len(m['bindings']), 'live_combined_gpu_physics':'pending'}
    stage.mkdir(parents=True)
    for role,z in zips.items():
        z.extractall(stage/role)
    receipt={'candidate':lock['candidate'],'official_world_id':None,'status':'BLOCKED_NOT_GAME','verified_archives':len(zips),'receipts':receipts,
        'city_sha256':city_sha,'lots':len(final),'lot_snapshots':len(lots),'engineering_lot_join':len(support),'engineering_street_join':len(streets),
        'engineering_source_tiles':len(source_tiles),'material_profiles':len(m['profiles']),'material_plan_bindings':len(m['bindings']),
        'max_threshold_rise_cm':max(int(s['max_surface_cm'])-int(s['entrance_y_cm']) for s in support),'blockers':blockers}
    (stage/'intake-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt,indent=2))
    return 1


if __name__ == '__main__':
    args = [Path(x) for x in sys.argv[1:]]
    if json.loads(args[0].read_text())["schema"] == "strata-a00-development-intake-v2":
        from runpy import run_path
        sys.exit(run_path(str(Path(__file__).with_name("candidate-dev-intake.py")))["dev_intake"](*args))
    sys.exit(run(*args))
