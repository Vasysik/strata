"""Read-only A00 release checkpoint audit. Never publishes or modifies a package."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import struct
import zipfile


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def obj(z, name):
    return json.loads(z.read(name))


def archive(root, pin):
    p = root / ('a00-%s.zip' % pin['artifact'])
    with p.open('rb') as f:
        require(hashlib.file_digest(f, 'sha256').hexdigest() == pin['sha256'], 'archive digest: '+str(pin['artifact']))
    z = zipfile.ZipFile(p)
    names = z.namelist()
    require(len(names) == len(set(names)) and all(not PurePosixPath(n).is_absolute() and '..' not in PurePosixPath(n).parts and '\\' not in n for n in names), 'archive path')
    return z


def checksums(z, name):
    entries = obj(z, name)
    require(set(entries) == set(z.namelist()) - {name}, 'receipt closure: '+name)
    require(all(sha(z.read(p)) == h for p,h in entries.items()), 'payload digest: '+name)
    return len(entries)


def site(z, lock, geometry):
    b = obj(z, 'build.json'); assets = b['assets']
    require(set(assets) == set(z.namelist()) - {'build.json'}, 'site asset closure')
    require(all(sha(z.read(p)) == h for p,h in assets.items()), 'site asset digest')
    require(b['canonicalWorld'] is False and b['network'] == 'offline', 'noncanonical offline only')
    for key in ('contextId','citySha256','grammarSha256','sourceWorld'):
        require(b[key] == lock[key], 'site '+key)
    for dst,src in [('context.bin','context/context.bin'),('dev-manifest.bin','context/dev-manifest.bin'),('history.json','city.json'),('grammar.txt','grammar.txt'),('manifest.bin','source-manifest.bin')]:
        require(z.read(dst) == geometry.read(src), 'frozen semantic bytes: '+dst)
    cat = obj(z,'city-catalog.json'); scene = obj(z,'scene.json')
    require(all(cat[k]==b[k]==scene[k] for k in ('contextId','sourceWorld','citySha256','grammarSha256','canonicalWorld')), 'scene/catalog identity')
    require(sha(z.read('city-catalog.json')) == scene['catalogSha256'], 'catalog digest')
    records = {p for p in geometry.namelist() if p.startswith('buildings/') and p.endswith(('.dev','colliders.pack'))}
    require({'city-'+p for p in records} == {p for p in assets if p.startswith('city-buildings/')}, 'architecture record closure')
    require(all(z.read('city-'+p)==geometry.read(p) for p in records), 'architecture record drift')
    require(len(cat['plans'])==b['actualBuildingPlans']==63, 'actual plan count')
    mat=obj(z,'materials/city-materials.json')
    require(mat['source_city_sha256']==lock['citySha256'] and mat['source_world']==lock['sourceWorld'], 'stale material scope')
    require(sha(z.read('materials/plan-bindings.json'))==scene['materials']['bindingsSha256'], 'material binding digest')
    require(sha(z.read('materials/city-materials.json'))==scene['materials']['indexSha256'], 'material index digest')
    return b,cat,len(records)


def terrain(z, lock, cat):
    t = obj(z,'terrain/catalog.json'); scene=obj(z,'scene.json')
    require(t['world']==lock['sourceWorld'] and sha(z.read('terrain/catalog.json'))==scene['terrainCatalogSha256'], 'terrain source')
    require(z.read('terrain/manifest.bin')==z.read('manifest.bin'), 'source manifest drift')
    pages={}
    for layer,x,y,size,h in t['pages']:
        p=z.read(f'terrain/pages/{layer}_{x}_{y}.bin')
        require(len(p)==size==25*1057 and sha(b'STRATA/a03-page/C1\0'+p)==h,'terrain page')
        require((layer,x,y) not in pages,'duplicate terrain page'); pages[layer,x,y]=p
    natural={}; records=0
    for layer,x,y,h,_ in t['tiles']:
        px,pz=x//5,y//5; offset=((y-pz*5)*5+x-px*5)*1057
        raw=pages[layer,px,pz][offset:offset+1057]
        require(raw[:34]==b'\1\0'+bytes.fromhex(lock['sourceWorld']) and sha(b'STRATA/record/C1\0\x0a\0'+raw)==h,'terrain record digest')
        require(struct.unpack_from('<qqIB',raw,34)==(x,y,t['epoch'],layer),'terrain record coordinates')
        records+=1
        if layer==0:
            require((x,y) not in natural,'duplicate natural tile'); natural[x,y]=struct.unpack_from('<121q',raw,87)
    minx,minz,maxx,maxz=t['bounds']; require(set(natural)=={(x,y) for x in range(minx,maxx) for y in range(minz,maxz)},'natural coverage')
    comparisons=0; region_edges=0
    for (x,y),a in natural.items():
        for dx,dy in ((1,0),(0,1)):
            b=natural.get((x+dx,y+dy))
            if b is None: continue
            require((a[10::11]==b[::11] if dx else a[110:]==b[:11]),'natural seam')
            comparisons+=11
            if (dx and (x+1)%40==0) or (dy and (y+1)%40==0): region_edges+=11
    require(all(tuple(map(int,k.split(','))) in natural for k in cat['chunkIndex']),'building chunk outside source coverage')
    return {'records':records,'naturalTiles':len(natural),'pages':len(pages),'naturalSeamSamples':comparisons,'regionalSeamSamples':region_edges,'boundsChunks':t['bounds'],'extentKm':[(maxx-minx)/10,(maxz-minz)/10],'outsideCoverage':'unavailable, not generated'}


def browser(z, sitezip, lock, expected):
    b=obj(z,'result.json'); stream=obj(z,'stream-evidence.json')
    require(b['browser']==expected and b['buildSha256']==sha(sitezip.read('build.json')), 'wrong browser/build pairing')
    require(b['contextId']==lock['contextId'] and b['citySha256']==lock['citySha256'], 'browser semantic scope')
    require(b['actualPhysicalRouteAccepted'] is True and b['waypoints']==len(obj(sitezip,'city-catalog.json')['route'])==377,'actual route not accepted')
    require(b['notesReload'] and b['end']['notes']==2 and b['end']['replicated']==0 and len(b['discoveredPlans'])==2,'local notebook')
    require(b['errors']==b['external']==obj(z,'errors.json')==[], 'browser/external error')
    require(all(b[k]['engine']['recoveries']==b[k]['engine']['droppedEvents']=='0' and b[k]['engine']['backend']=='WebGL2' for k in ('start','end')), 'physical recovery or backend')
    require(stream['error'] is None and stream['commits']==b['windowCommits']==len(stream['proofs'])==3,'transaction evidence')
    for p in stream['proofs']:
        c=p['catalog']; require(c['domain']=='DEV-CITY-v1' and c['contextId']==lock['contextId'] and c['terrainWorldId']==lock['sourceWorld'] and c['canonicalWorld'] is False,'GPU proof context')
    return {'browser':expected,'waypoints':b['waypoints'],'commits':stream['commits'],'notesReload':True,'discoveries':len(b['discoveredPlans']),'buildSha256':b['buildSha256']}


def run(root, lock):
    a={k:archive(root,v) for k,v in lock['archives'].items()}
    geom=a['geometry']; successor=a['successor']; frozen=checksums(geom,'SHA256SUMS.json'); changed=checksums(successor,'SHA256SUMS.json')
    require(geom.read('city.json')==successor.read('city.json') and geom.read('context/context.bin')!=successor.read('context/context.bin'),'successor context isolation')
    base,cat,n=site(a['baseline'],lock,geom); art,cat2,n2=site(a['art'],lock,geom)
    require(cat==cat2 and n==n2,'presentation changed city catalog')
    require(all(a['baseline'].read(p)==a['art'].read(p) for p in base['assets'] if p.startswith(('city-buildings/','terrain/','physics/','storage/'))),'presentation changed source/runtime')
    coverage=terrain(a['baseline'],lock,cat)
    browsers={k:browser(a[k],a['baseline' if k.startswith('baseline') else 'art'],lock,k.split('-')[-1]) for k in ('baseline-chromium','baseline-firefox','art-chromium','art-firefox')}
    return {'status':'CHECKPOINTS_VERIFIED_NOT_PUBLICATION_APPROVAL','officialWorldId':None,'contextId':lock['contextId'],'baselineAssets':len(base['assets']),'artAssets':len(art['assets']),'frozenGeometryHashes':frozen,'successorGeometryHashes':changed,'exactArchitectureFilesPerSite':n,'presentationChangedAssets':sum(base['assets'][p]!=art['assets'][p] for p in base['assets']),'mapCoverage':coverage,'browsers':browsers,'releaseBlockers':['A10 final owner-reviewable release/Pages package not pinned','visible far exterior and real normal-controls review','A11 independent acceptance of exact final bytes','owner version/tag and publication approval'],'successorNotRelease':True}


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('lock',type=Path);p.add_argument('archive_dir',type=Path);args=p.parse_args()
    print(json.dumps(run(args.archive_dir,json.loads(args.lock.read_text())),indent=2))
