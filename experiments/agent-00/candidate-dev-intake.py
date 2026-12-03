# A00 exact DEV-CITY intake; uses producer bytes, never generates buildings.
import hashlib
import csv
import io
import struct
import json
from pathlib import Path, PurePosixPath
import sys
import zipfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encoded(obj):
    return (json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=True) + '\n').encode()


def dev_intake(lock_path, archive_dir, stage):
    lock = json.loads(lock_path.read_text())
    require(lock['schema'] == 'strata-a00-development-intake-v2' and lock['official_world_id'] is None, 'not a development lock')
    require(not stage.exists(), 'fresh stage required')
    archives = {}
    for a in lock['artifacts']:
        path = archive_dir / f"a00-{a['artifact']}.zip"
        with path.open('rb') as f:
            require(hashlib.file_digest(f, 'sha256').hexdigest() == a['sha256'], f"archive digest {a['role']}")
        z = zipfile.ZipFile(path)
        names = z.namelist()
        require(len(names) == len(set(names)) and all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and '\\' not in n for n in names), 'unsafe archive path')
        archives[a['role']] = z
    def obj(role, name):
        return json.loads(archives[role].read(name))
    def verify(role, name, text=False):
        z = archives[role]
        entries = ({p.removeprefix('./'): h for h,p in (line.split(maxsplit=1) for line in z.read(name).decode().splitlines())} if text else json.loads(z.read(name)))
        require(all(digest(z.read(p)) == h for p,h in entries.items()), f'{role} receipt')
        return len(entries)
    receipts = {r: verify(r,n,t) for r,n,t in [('city','SHA256SUMS',True),('engineering','SHA256SUMS.json',False),('support','SHA256SUMS.json',False),('terrain','SHA256SUMS.json',False),('materials','hashes.json',False),('arch','SHA256SUMS.json',False),('transport','SHA256SUMS.json',False)]}
    city = archives['city']; c = obj('city','city.json'); world = lock['source_world']; city_sha = digest(city.read('city.json'))
    require(c['canonical_world'] is False and c['source_world'] == world and city_sha == lock['city_sha256'], 'city identity')
    require(city.read('designs.tsv') == city.read('repeat.tsv') and city.read('choose-fmt.log') == b'', 'chooser parity/format')
    requests = {q['building']:q for q in c['design_requests']}; events = {e['id']:e for e in c['events']}
    require(len(requests) == len(c['design_requests']) and all(q['chooser_status']=='PASS' and digest(encoded(q['brief']))==q['brief_sha256'] for q in requests.values()), 'causal briefs')
    snapshots = [(f['epoch'],t,l) for f in c['frames'] for t in f['towns'] for l in t['lots']]
    final = [l for e,t,l in snapshots if e == c['frames'][-1]['epoch']]
    for e,t,l in snapshots:
        q = requests[l['building']]; built=events[l['construction']]; state=events[l['state_event']]
        road=next(s for s in t['streets'] if s['id']==l['street'])
        require(l['design_brief_sha256']==q['brief_sha256'] and l['construction_brief_sha256']==digest(encoded(q)) and l['design']==q['design'], 'construction brief join')
        require(built['subject']==state['subject']==l['building'] and built['epoch']==l['construction_epoch']==q['epoch'] and state['epoch']<=e, 'event join')
        require(l['approach_cm'][0]==l['road_attachment_cm'] and l['road_attachment_cm'] in road['path_cm'] and l['approach_cm'][-1]==l['parcel_boundary_entrance_cm'], 'attachment join')
    original = obj('city','engineering.json'); eng = obj('engineering','engineering.json'); support = obj('support','review.json')
    require(c['engineering_sha256']==digest(city.read('engineering.json')) and original['source_city_sha256']==eng['source_city_sha256']==c['source_city_sha256'], 'engineering source identity')
    # Later engineering receipt adds checks, not changed source geometry.
    require(all(eng[k]==v for k,v in original.items() if k not in ('lots','roads')), 'engineering scope change')
    for k in ('lots','roads'):
        require(len(original[k])==len(eng[k]) and all(all(b.get(f)==v for f,v in a.items()) for a,b in zip(original[k],eng[k])), f'engineering {k} changed')
    require(city.read('road-surface.json')==archives['engineering'].read('road-surface.json') and city.read('parcel-support.json')==archives['engineering'].read('parcel-support.json'), 'surface bytes changed')
    require(support['context']['design_city_sha256']==city_sha and support['context']['source_world']==world, 'selected support scope')
    require({(l['id'],l['building'],l['construction'],l['design']['width_cm'],l['design']['depth_cm']) for l in final}=={(l['parcel'],l['building'],l['construction'],l['width_cm'],l['depth_cm']) for l in support['lots']}, 'selected support join')
    # Source C1 identity: verify actual natural tile bytes referenced by engineering.
    catalog=obj('terrain','catalog.json'); require(catalog['world']==world, 'terrain world')
    tiles={h:(layer,x,z) for layer,x,z,h,_ in catalog['tiles']}
    refs=set(h for l in eng['lots']+eng['roads']+support['lots'] for h in l['source_tile_hashes'])
    for h in refs:
        layer,x,z=tiles[h]; require(layer==0,'non-natural support')
        px,pz=x//5,z//5; page=archives['terrain'].read(f'pages/0_{px}_{pz}.bin'); i=((z-pz*5)*5+x-px*5)*1057
        require(digest(b'STRATA/record/C1\0\x0a\0'+page[i:i+1057])==h,'source terrain record digest')
    x,arm=archives['codec-x86'],archives['codec-arm']; source=archives['terrain'].read('manifest.bin'); arch=archives['arch']; grammar=arch.read('grammar.txt')
    require(x.read('development-native.txt')==arm.read('development-native.txt')==x.read('development-oracle.txt')==arm.read('development-oracle.txt'), 'DEV golden parity')
    require(x.read('grammar.txt')==arm.read('grammar.txt') and x.read('development.mjs')==arm.read('development.mjs') and ('commit='+c['architecture_chooser_ref']+'\n').encode() in x.read('grammar.txt'), 'chooser grammar mismatch')
    require(source==x.read('development/context.bin')[8:168] and digest(b'STRATA/world/C1\0'+source)==world, 'source manifest')
    # Assemble descriptor exactly as existing A01 ABI, then validate with both actual WASM modules.
    descriptor=b'STRDEV01'+source+bytes.fromhex(city_sha)+bytes.fromhex(digest(grammar))
    manifest=bytearray(x.read('development/dev-manifest.bin')); manifest[64:96]=bytes.fromhex(digest(descriptor))
    context_id=digest(b'STRATA/world/C1\0'+manifest)
    require(context_id==lock['context_id'] and digest(descriptor)==lock['context_sha256'] and digest(manifest)==lock['dev_manifest_sha256'], 'pinned development descriptor')
    require(arch.read('context/context.bin')==descriptor and arch.read('context/dev-manifest.bin')==manifest and arch.read('source-manifest.bin')==source, 'A05 context bytes')
    require(arch.read('city.json')==city.read('city.json') and arch.read('engineering.json')==archives['engineering'].read('engineering.json') and arch.read('review.json')==archives['support'].read('review.json') and arch.read('selected-support.json')==archives['support'].read('selected-support.json'), 'A05 exact producer inputs')
    for line in grammar.decode().splitlines()[3:]:
        h,name=line.split('  ',1)
        if name in arch.namelist(): require(digest(arch.read(name))==h,'grammar input receipt')
    summary=obj('arch','summary.json'); require(summary['context_id']==context_id and summary['source_city_sha256']==city_sha and not summary['physical_route_accepted'],'architecture scope')
    require(archives['arch-evidence'].read('head.txt').strip()==next(a['head'] for a in lock['artifacts'] if a['role']=='arch').encode() and sorted(archives['arch-evidence'].read('export.log').splitlines())==sorted(archives['arch-evidence'].read('reverse.log').splitlines()),'architecture export evidence')
    def rows(name): return list(csv.DictReader(io.StringIO(arch.read(name).decode()),delimiter='\t'))
    def devhash(tag,b): return digest(b'STRATA/record/DEV-CITY-v1\0'+struct.pack('<H',tag)+b)
    expected={l['id']:l for l in final}; buildings=rows('buildings.tsv'); chunk_index=obj('arch','chunk-index.json'); covered={}; counts={'plans':0,'meshes':0,'colliders':0,'components':0,'rooms':0,'portals':0,'gpu_bytes':0,'steps':0}
    require(len(buildings)==len(expected) and {b['parcel'] for b in buildings}==set(expected), 'building closure')
    for b in buildings:
        l=expected[b['parcel']]; p='buildings/'+b['parcel']+'/'; plan=arch.read(p+'plan.dev'); brief=arch.read(p+'brief.json')
        require((b['source_building'],b['construction'],b['state_event'],b['use'])==(l['building'],l['construction'],l['state_event'],l['use']), 'A05 lineage')
        require(plan[:34]==b'\x02\0'+bytes.fromhex(context_id) and plan[34:130].hex()==b['building_id']+b['parcel']+b['construction'] and devhash(4,plan)==b['source_hash'], 'DEV plan source')
        require(digest(brief)==l['construction_brief_sha256'] and brief==encoded(requests[l['building']]), 'raw causal brief')
        # Fixed-size metadata suffix of the exact one-program A05 export; Rust/WASM validates full records.
        suffix=plan[-(8+4+6+6+32+32+1+12+24+64+(68 if l['construction_epoch']>l['born'] else 0)):]
        # Verify source metadata independently from receipt, not just plan hash.
        require(suffix[:64].hex()==b['source_building']+b['state_event'], 'DEV source state')
        require(struct.unpack_from('<3qIII',suffix,64)==(*l['natural_anchor_cm'],l['born'],l['construction_epoch'],events[l['state_event']]['epoch']), 'DEV birth/anchor/state')
        previous=l['construction_epoch']>l['born']; require(suffix[100]==int(previous),'DEV previous flag')
        pos=101
        if previous:
            q=max((q for q in requests.values() if q['parcel']==l['id'] and q['epoch']<l['construction_epoch']),key=lambda q:q['epoch'])
            require(suffix[pos:pos+64].hex()==q['building']+q['event'] and struct.unpack_from('<I',suffix,pos+64)[0]==q['epoch'],'DEV previous construction');pos+=68
        require(suffix[pos:pos+64].hex()==l['construction_brief_sha256']+l['design_brief']['lineage'],'DEV brief/lineage digest');pos+=64
        tech,sections,basements,gross,n,purpose,capacity=struct.unpack_from('<HHHQIHI',suffix,pos)
        purpose_codes={'cottage':1,'worker-housing':1,'panel-nine':1,'school':3,'clinic':4,'workshop':6,'heating':8,'substation':9}
        require(n==1 and purpose==purpose_codes[l['use']] and capacity==l['design']['capacity'] and sections==l['design']['sections'] and gross==l['design']['gross_area_cm2'] and basements==0 and tech=={'LowRise':1,'Panel':2,'Frame':3,'AdvancedFrame':4}[l['design_brief']['technology']], 'DEV program/technology/capacity')
        comps=rows(p+'components.tsv'); cr=rows(p+'colliders.tsv'); packed=arch.read(p+'colliders.pack'); off=0
        require(len(comps)==len(cr)==int(b['components']) and {r['id'] for r in comps}=={r['component'] for r in cr}, 'collider closure')
        for row in cr:
            size=int(row['bytes']); raw=packed[off:off+size];off+=size
            require(len(raw)==size and raw[:34]==plan[:34] and raw[34:130].hex()==row['id']+row['component']+b['source_hash'] and devhash(7,raw)==row['hash'],'collider source')
        require(off==len(packed),'collider pack trailing bytes')
        for row in rows(p+'meshes.tsv'):
            raw=arch.read(p+row['record']);gpu=arch.read(p+row['gpu']);require(raw[:34]==plan[:34] and devhash(6,raw)==row['hash'] and digest(gpu)==row['gpu_sha256'] and len(gpu)==int(row['indices'])*28,'mesh/gpu digest')
            covered.setdefault(row['cx']+','+row['cz'],set()).add(b['parcel']);counts['meshes']+=1;counts['gpu_bytes']+=len(gpu)
        counts['plans']+=1;counts['components']+=len(comps);counts['colliders']+=len(cr);counts['rooms']+=len(rows(p+'rooms.tsv'));counts['portals']+=len(rows(p+'portals.tsv'));counts['steps']+=len(rows(p+'steps.tsv'))
        require(int(b['rooms'])==len(rows(p+'rooms.tsv')) and int(b['portals'])==len(rows(p+'portals.tsv')),'room/portal receipt')
    require(covered=={k:set(v) for k,v in chunk_index.items()} and counts['plans']==summary['buildings'] and counts['meshes']==summary['mesh_batches'] and counts['colliders']==counts['components']==summary['components_and_colliders'] and counts['portals']==summary['portals'],'actual geometry closure')
    transport=obj('transport','summary.json'); require(transport['physical_transport_accepted'] is False and transport['natural_grade_changes']==0,'transport scope')
    m=obj('materials','city/city-materials.json')
    require({(l['id'],l['building'],l['state_event']) for l in final}=={(p['parcel'],p['building'],p['history']) for p in m['profiles']}, 'material lineage')
    require(m['source_city_sha256']!=city_sha and not m['bindings'], 'material mismatch review changed')
    evidence=obj('firefox','stream-evidence.json'); require(evidence['commits']==len(evidence['proofs']) and evidence['error'] is None and evidence['physical']['revision']==evidence['proofs'][-1]['generation'], 'stream evidence')
    require(all(p['sourceCatalog']['worldId']==world and len(p['sourceCatalog']['planHashes'])==1 for p in evidence['proofs']), 'not 004 regression')
    stage.mkdir(parents=True)
    for role,z in archives.items():
        if role=='firefox': continue # retain exact proof, not video archive contents
        require(sum(f.file_size for f in z.infolist()) < 128*1024*1024, 'stage size cap')
        z.extractall(stage/role)
    (stage/'context.bin').write_bytes(descriptor); (stage/'dev-manifest.bin').write_bytes(manifest)
    (stage/'grammar.txt').write_bytes(grammar)
    report={'canonical_world':False,'official_world_id':None,'status':'BLOCKED_NOT_GAME','verified_archives':len(archives),'receipts':receipts,'source_world':world,'city_sha256':city_sha,'context_id':context_id,'context_sha256':digest(descriptor),'dev_manifest_sha256':digest(manifest),'grammar_sha256':digest(grammar),'chooser_ref':c['architecture_chooser_ref'],'construction_requests':len(requests),'lot_snapshots':len(snapshots),'final_lots':len(final),'source_terrain_hashes':len(refs),'selected_support_lots':len(support['lots']),'actual_solids_verified':sum(l['actual_solids_verified'] for l in support['lots']),'step_formula_penetration_lots':sum(l['step_partial_burial'] for l in support['lots']),'material_city_sha256':m['source_city_sha256'],'material_profiles':len(m['profiles']),'material_bindings':len(m['bindings']),'actual_building_plans':counts['plans'],'geometry':counts,'occupied_chunks':len(covered),'transport_road_union_triangles':transport['road_union_triangles'],'firefox_004_commits':evidence['commits'],'blockers':['A05 actual solids emitted; independent A03 final foundation/route acceptance pending','A06 material city digest stale','A02/A07 DEV v2 and terrain-only render path not delivered','rail and actual foundation/threshold acceptance outstanding']}
    (stage/'intake-receipt.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report,indent=2))
    return 1


if __name__ == '__main__':
    sys.exit(dev_intake(*(Path(p) for p in sys.argv[1:])))
