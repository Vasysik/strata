"""Package the exact tested A10 city without changing authoritative bytes."""
import hashlib,json,pathlib,stat,subprocess,sys,zipfile,shutil
from perf_stage import patch_runtime
from stage_successor import stage_successor
from stream_stage import patch_streaming
P=pathlib.Path
ROOT=P(__file__).resolve().parent
ARCHIVE='3d2ff1ea3069bdf98df5ac2c18ccd2610cca842caf4d0fbde220dd84cec608ca'
HEAD='73af0048f47e7f4774027dfe94f4354f15d01b7d'
CTX='23a6d3a44ca451e1e46b65852574c137bed4176beb9a1d92b5285d999bce5a70'
VERSION='0.1.0-preview.4'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p):return json.loads(p.read_bytes())
def dump(p,v):p.write_text(json.dumps(v,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
def patch(p,old,new):
 s=p.read_text();assert s.count(old)==1,(p,old);p.write_text(s.replace(old,new))
archive,out,nature_archive=map(P,sys.argv[1:]);assert sha(archive)==ARCHIVE
with zipfile.ZipFile(archive) as z:
 entries=z.infolist();names=[i.filename for i in entries];assert len(names)==len(set(names))==938 and sum(i.file_size for i in entries)<256*1024*1024
 assert all(not i.is_dir() and P(i.filename).as_posix()==i.filename and not P(i.filename).is_absolute() and '..' not in P(i.filename).parts and '\\' not in i.filename and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) for i in entries)
 b=json.loads(z.read('build.json'));assert b['commit']==HEAD and b['contextId']==CTX and b['canonicalWorld'] is False and b['network']=='offline' and b['actualBuildingPlans']==63 and b['transportArtifact']==15594041356
 assert set(names)==set(b['assets'])|{'build.json'} and all(hashlib.sha256(z.read(n)).hexdigest()==h for n,h in b['assets'].items())
 out.mkdir(parents=True,exist_ok=False);z.extractall(out)
original=dict(b['assets']);patch_runtime(out);patch_streaming(out);stage_successor(nature_archive,out);subprocess.run(['node',str(ROOT/'atlas-build.mjs'),str(out.resolve())],check=True)
shutil.copyfile(ROOT/'release-atlas.mjs',out/'release-atlas.mjs')
shutil.copyfile(ROOT/'release-music.mjs',out/'release-music.mjs')
subprocess.run([sys.executable,str(ROOT/'score.py'),str(out/'strata-score.wav')],check=True)
patch(out/'s1-app.mjs',"import {s1 as M} from './s1-state.mjs';","import {s1 as M} from './s1-state.mjs';\nimport {showReleaseAtlas} from './release-atlas.mjs';\nimport {installReleaseMusic} from './release-music.mjs';\ninstallReleaseMusic();")
patch(out/'s1-app.mjs','function showMap(){const p=run.feet,grid=', 'function showMap(){showReleaseAtlas(run.feet,stored);const p=run.feet,grid=')
patch(out/'index.html','<title>STRATA / S1</title>','<title>STRATA / '+VERSION+'</title>')
patch(out/'index.html','АРХИВ НЕОБИТАЕМЫХ ТЕРРИТОРИЙ / S1','АРХИВ НЕОБИТАЕМЫХ ТЕРРИТОРИЙ / '+VERSION)
patch(out/'index.html','<p>Здесь когда-то жили люди. Теперь остался только город.</p>','<p>Здесь когда-то жили люди. Теперь остался только город.</p><p class="sub">Ранняя офлайн-версия · 63 здания · 8 × 4 км. Возможна остановка движения на границах чанков; публичная сеть и бесконечная генерация ещё не приняты. <a style="color:inherit" href="./RELEASE.md" target="_blank" rel="noopener">О сборке</a></p>')
patch(out/'index.html','<h2>Исследованные места</h2>','<h2>Атлас территории</h2>')
patch(out/'index.html','</style>','dialog:has(#tab-atlas:not([hidden])){width:min(96vw,1150px);padding:16px} #atlas-view{max-height:62dvh;object-fit:contain} #release-music-volume{width:120px}</style>')
patch(out/'index.html','Только посещённые клетки, 10 м; @ — игрок, рамка — заметка.','Локальная карта посещений: 10 м; @ — игрок, рамка — заметка.')
release={'version':VERSION,'sourceArtifact':15610591340,'sourceArchiveSha256':ARCHIVE,'sourceCommit':HEAD,'sourceRun':46892902185,'contextId':CTX,'canonicalWorld':False,'network':'offline','E1':False,'scope':'bounded early preview, not STRATA 1.0','sourceBrowserRoutes':'PASS Chromium and Firefox','sourceClosedLoopbackPresence':'PASS Chromium and Firefox; not public federation','sourceSoak':'FAIL both browsers; stalled on actual waypoint at chunk boundary, unresolved','atlas':'3200 original natural tiles; 7 history states; finite source coverage','music':'Original synthesized 60-second loop; independent volume/mute','streaming':'Cooperative exact collider validation and private verified cache; stale-window rejection, live old scene during physical transaction; full browser performance gate pending','successorNature':'Pinned A03 #45 artifact 15611285551; distinct candidate; on-demand map 4/16/64 km regions, worker cache; no successor city/game yet','publicationAuthorized':False}
dump(out/'RELEASE.json',release)
(out/'RELEASE.md').write_text('# STRATA '+VERSION+'\n\nEarly offline city preview. Run `python -m http.server 8080` in this directory and open http://localhost:8080/.\n\n63 independently generated buildings, 8 × 4 km source terrain, actual road and planned rail geometry, history, local signed notebook, horizon streaming and interactive source-bound atlas (M). Original offline ambient score; settings contain separate music controls. Collider validation yields to the browser between short batches; identical cached source records can be reused. During asynchronous admission the old scene remains drawable, stale windows are discarded, and per-phase latency is recorded. M also opens a separate new-world nature map calculated on demand in a worker. That map does not depict the old city or enable traversal in the new world. WASD, mouse, Esc.\n\nKnown limitations: source A10 CI 46892902185 passed compose, both browser routes and closed loopback presence, but failed both 30-minute movement soaks. Long traversal can stall at chunk boundaries. No public federation, E1, independent replication, infinite world, physical rail or verified hydrology. The atlas shows bounded source terrain; historical parcels and current building extents are not a new world. DEV-CITY-v1 noncanonical context; saves may not migrate to future worlds. Publication and official world identity require owner approval.\n\nSource archive '+ARCHIVE+' / artifact 15610591340. Original world 004 and producer geometry are unchanged.\n')
b['version']=VERSION;b['release']=release;b['acceptance']='Early preview candidate; long-duration defect remains open; final package requires browser acceptance.'
b['assets']={p.relative_to(out).as_posix():sha(p) for p in sorted(out.rglob('*')) if p.is_file() and p.name!='build.json'}
assert set(k for k,h in original.items() if b['assets'][k]!=h)=={'s1-app.mjs','index.html','architecture-assets.mjs','district-stream.mjs','city-runtime.mjs'}
subprocess.run(['node',str(ROOT/'stream-test.mjs'),str(out.resolve())],check=True)
dump(out/'build.json',b);print('Release assets',len(b['assets']),'unchanged',len(original)-5)
