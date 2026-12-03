"""Verify an already-built STRATA portable ZIP; this tool never builds or patches the game."""
import argparse, contextlib, hashlib, io, json, os, queue, re, secrets, signal
import subprocess, sys, tempfile, threading, traceback, zipfile
from pathlib import Path, PurePosixPath
from importlib.util import module_from_spec, spec_from_file_location
from types import SimpleNamespace
from urllib.parse import urlsplit
from urllib.request import build_opener, ProxyHandler
from unittest.mock import patch

BASE = '673df5c2922c3ecd282b8d622e1ea46cda51a45e0e30333ffe172b3b5f1d7984'
INDEX = '188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3'
WASM = {'agw1': ('03484eb3753953874fd9d1c367fa80134d85d359f6d7a7974f39126834705fc0',651588),
        'agp1': ('e2a69ebcc08c462753fc2c440b3d36904b69ccb998795f17c35a5b89d177f80b',701335)}
RETAINED = {
    'agw1-north-paving.json':'f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf',
    'authored-interiors.json':'be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2',
    'hillside-cut.json':'c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9',
    'hillside-lower.json':'0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b',
    'hillside-upper.json':'fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305',
    'historic-08da.json':'319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32',
    'street-rational.json':'dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c'}
ADDED = {'agw2-house-b481.json':('6ecfce6eae87666e94a2908f8eacef65488c7b0aa50e5681dbb7606c1fbf1402',281857),
         'agw2-house-736c.json':('9f573b1e761840be4f779363792680e66d5c11db8e8dd1d9a5b07f93cf91ce89',307002)}
ADDED.update({
    'agw2-finish-08da.json':('a94e9689f2d3e88abee85416a3bf7681d236beae24aa59d8ad5e1c25ead8747a',384961),
    'agw2-finish-b481.json':('36ebf3368c9ad07498e22f311b56de9bb6fc52555d9712e32b0cd67f7b5f1c96',705800),
    'agw2-finish-736c.json':('77d8dd29e31b309cf951ebbe57e71a95d65d12c8ffde641237dd120620702535',686934)})
ENV = dict(os.environ,PYTHONIOENCODING='utf-8',PYTHONUTF8='1',PYTHONDONTWRITEBYTECODE='1')
PUBLIC = re.compile(r'^Единый западный район: (http://127\.0\.0\.1:[1-9]\d*/\?world=dev-successor)$')
sha = lambda b: hashlib.sha256(b).hexdigest()

def need(value,msg):
    if not value: raise ValueError(msg)

@contextlib.contextmanager
def launcher(root,out):
    args = (['py','-3'] if os.name=='nt' else [sys.executable])+['START.py']
    with (out/'server.log').open('wb') as err:
        proc=subprocess.Popen(args,cwd=root,env=ENV,stdout=subprocess.PIPE,stderr=err,
                              encoding='utf-8',start_new_session=os.name!='nt')
        lines=queue.Queue()
        def pump():
            for line in proc.stdout: lines.put(line.rstrip('\r\n'))
            lines.put(None)
        threading.Thread(target=pump,daemon=True).start()
        try:
            first=lines.get(timeout=90)
            need(first and PUBLIC.fullmatch(first),f'First public link refused: {first!r}')
            more=[lines.get(timeout=90) for _ in range(4)]
            need(all(more) and all('http://127.0.0.1:' in x and 'qa=' not in x for x in more), 'missing previous launches')
            (out/'launch.txt').write_text('\n'.join([first,*more]),encoding='utf-8')
            yield PUBLIC.fullmatch(first)[1]
        finally:
            if os.name=='nt':
                subprocess.run(['taskkill','/F','/T','/PID',str(proc.pid)],capture_output=True,timeout=20)
            elif proc.poll() is None: os.killpg(proc.pid,signal.SIGTERM)
            try: proc.wait(timeout=12)
            except subprocess.TimeoutExpired:
                if os.name=='nt': proc.kill()
                else: os.killpg(proc.pid,signal.SIGKILL)
                proc.wait(timeout=8)

def browser_gate(url,track,out,exe):
    from PIL import Image, ImageChops, ImageStat
    from playwright.sync_api import sync_playwright
    wasmpath='/successor-input/'+track+'.wasm'
    origin=url.split('/?')[0]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(args=['--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader'],
                                  **({'executable_path':exe} if exe else {}))
        try:
            ctx=browser.new_context(viewport={'width':960,'height':640},device_scale_factor=1,service_workers='block')
            resp=[]; errors=[]; foreign=[]; badreq=[]
            def intercept(route):
                u=route.request.url
                if u.startswith(origin+'/'): route.continue_()
                else: foreign.append(u); route.abort()
            ctx.route('**/*',intercept)
            page=ctx.new_page()
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('requestfailed',lambda r:badreq.append([r.url,r.failure]))
            page.on('response',lambda r:resp.append([urlsplit(r.url).path,r.status,r.headers.get('content-type','')]))
            try:
                page.goto(url,wait_until='domcontentloaded',timeout=120000)
                page.wait_for_function("!document.querySelector('#play').disabled||!!document.querySelector('#error').textContent",timeout=120000)
                need(page.locator('#play').is_enabled(),page.locator('#error').text_content())
                need(page.url==url and page.evaluate("typeof globalThis.STRATA_S1_QA==='undefined'"),'not public')
                page.locator('#play').click()
                page.wait_for_function("!document.querySelector('#hud').hidden && !!document.querySelector('#objective').textContent && !document.querySelector('#objective').textContent.includes('Подгрузка')",timeout=120000)
                def view(name):
                    img=page.screenshot(type='png',path=str(out/(name+'.png')))
                    return Image.open(io.BytesIO(img)).convert('RGB').crop((80,115,870,505))
                def diff(a,b):
                    return round(sum(ImageStat.Stat(ImageChops.difference(a,b)).mean)/3,4)
                page.wait_for_timeout(650)
                idle_a=view('idle')
                page.wait_for_timeout(500); before=view('before-W')
                page.keyboard.down('w')
                try: page.wait_for_timeout(1250)
                finally: page.keyboard.up('w')
                page.wait_for_timeout(160);after=view('after-W')
                control,travel=diff(idle_a,before),diff(before,after)
                need(travel>max(.35,control*1.35),f'no image response above idle: idle={control} W={travel}')
                # The game's source readers call ReadableStream.cancel() in finally after
                # validating a bounded body. Chromium may report net::ERR_ABORTED after
                # its HTTP 200 response. Never allow an unserved path, other error,
                # external URL, wasm/module failure, or an endpoint without a hash proof.
                known=set(RETAINED)|{'west-pond.json'}|(set(ADDED) if track=='agp1' else set())
                def completed_json(u,error):
                    path=urlsplit(u).path; role=path.removeprefix('/successor-input/')
                    return (error=='net::ERR_ABORTED' and u==origin+path and path.startswith('/successor-input/')
                        and (role in known or re.fullmatch(r'agc3/[0-9a-f]{64}\.json',role)) and
                        any(p==path and status==200 and typ.split(';')[0]=='application/json' for p,status,typ in resp))
                unexpected=[(u,e) for u,e in badreq if not completed_json(u,e)]
                need(not errors and not unexpected and not foreign and all(200<=s<400 for _,s,_ in resp),
                     'browser requests/errors: '+repr([errors,unexpected,foreign,[x for x in resp if x[1]>=400]]))
                need(any(p==wasmpath and s==200 and m.split(';')[0]=='application/wasm' for p,s,m in resp),'wrong WASM in actual game')
                expected_seen=set(RETAINED)|{'west-pond.json'}| (set(ADDED) if track=='agp1' else set())
                seen={p.removeprefix('/successor-input/') for p,s,_ in resp if p.startswith('/successor-input/') and s==200}
                need('west-pond.json' in seen,'public start must load exact extension source')
                # Some roles are lazy. Their independent HTTP preflight comes next.
                return {'ordinaryURL':page.url,'objective':page.locator('#objective').text_content(),'W_MAE':travel,
                        'idle_MAE':control,'coldRequestedRoles':sorted(expected_seen&seen),'post200CancelledJSON':[urlsplit(u).path for u,_ in badreq],
                        'browser':browser.version}
            finally:
                (out/'browser.json').write_text(json.dumps(dict(responses=resp,pageErrors=errors,external=foreign,
                    failed=badreq),indent=2),encoding='utf-8')
        finally: browser.close()

def inventory(url,track):
    opener=build_opener(ProxyHandler({})); origin=url.split('/?')[0]
    seen={}
    def read(name,digest,size=None,mime='application/json'):
        with opener.open(origin+'/successor-input/'+name,timeout=90) as f:
            need(f.status==200 and f.headers.get_content_type()==mime,'bad HTTP/MIME: '+name)
            length=int(f.headers['Content-Length'])
            need(0<length<=8*1024*1024,'length: '+name)
            b=f.read(length+1)
            need(len(b)==length and (size is None or size==length) and sha(b)==digest,'bytes/hash: '+name)
            seen[name]={'sha256':digest,'bytes':length}
            return json.loads(b) if mime=='application/json' else None
    data=read('agc3-ensemble-index.json',INDEX)
    lots=data['parcels']; need(len(lots)==len({p['parcel_id'] for p in lots})==37,'independent registry mismatch')
    for p in lots:
        need(re.fullmatch('[0-9a-f]{64}',p['parcel_id']) and re.fullmatch('[0-9a-f]{64}',p['raw_sha256']),'bad parcel ID')
        read('agc3/'+p['parcel_id']+'.json',p['raw_sha256'])
    for k,h in RETAINED.items(): read(k,h)
    if track=='agp1':
        for k,(h,n) in ADDED.items(): read(k,h,n)
    pond=read('west-pond.json','e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03',22128)
    rows=pond['mixed_chunks'];need(len(rows)==8 and [r['chunk_xz'] for r in rows]==[[x,z] for x in (-10,-9) for z in range(4)] and pond['flowing_river_or_culvert_generated'] is False,'mixed roster')
    content=pond.copy();claimed=content.pop('content_sha256');need(claimed=='d90444c4c2ad0eb25538596d8f3f87623e42b62a31aeeaf459cf5e24a40275bc' and sha(b'STRATA/A03/west-pond-access-dev1\x00'+json.dumps(content,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode())==claimed,'original pond commitment')
    need(sum(len(r['water']['standing_water_triangles']) for r in rows)==21 and all(r['water']['collision_admitted'] is False and r['water']['channel_surface_generated'] is False and all(t[3]==4 for t in r['water']['standing_water_triangles']) for r in rows),'non-authored water or aquatic collision')
    read(track+'.wasm',*WASM[track],mime='application/wasm')
    return seen

def line_endings(root,track):
    # Exercise the actual archive's production raw-role normalizer in a fresh cache
    # per case, feeding the actual exporter stdout with four terminator variations.
    launcher=root/'unified'/'START_UNIFIED.py'
    spec=spec_from_file_location('portable_gate_subject',launcher)
    mod=module_from_spec(spec); sys.dont_write_bytecode=True; spec.loader.exec_module(mod)
    name='street-rational.json';file,digest,arguments,selector=mod.ROLES[name]
    need(set(mod.ROLES)==set(RETAINED)|(set(ADDED) if track=='agp1' else set()),'unknown/missing geometry role; review independent pins')
    need(selector is None and digest==RETAINED[name],'unselected raw role required')
    source=root/'unified'/'source'
    b=subprocess.run([sys.executable,'-B',str(source/file),*[str(launcher.parent/a) for a in arguments]],
        capture_output=True,check=True,timeout=90,cwd=source,env=ENV).stdout
    newline=b'\r\n' if b.endswith(b'\r\n') else b'\n'
    need(b.endswith(newline) and (os.name!='nt' or newline==b'\r\n'),'expected actual native newline')
    body=b[:-len(newline)]; need(sha(body)==digest,'native source differs before admission')
    results={}
    for label,ending,allow in [('LF',b'\n',True),('CRLF',b'\r\n',True),('double',b'\r\n\r\n',False),('bare-CR',b'\r',False)]:
        with patch.object(mod.subprocess,'run',return_value=SimpleNamespace(stdout=body+ending)) as invoke:
            try: payload=mod.generated_assets()(name)
            except ValueError: accepted=False
            else: accepted=True; need(sha(payload)==digest,'unverified bytes')
            need(invoke.called and accepted==allow,'newline mismatch '+label)
            results[label]='accepted' if accepted else 'refused'
    return {'native':newline.hex(),'cases':results}

def missing_source(root,out,relative):
    src=root/'unified'/relative
    need(src.is_file(),'expected required source missing before negative test')
    dst=src.with_name('withheld-by-test-'+secrets.token_hex(4))
    src.rename(dst)
    try:
        # START opens unified first. Its source verifier must identify the missing
        # input, exit with failure and emit no playable link or fallback scenario.
        r=subprocess.run([sys.executable,'START.py'],cwd=root,env=ENV,capture_output=True,timeout=35)
        msg=(r.stderr+r.stdout).decode('utf-8','replace')
        (out/('missing-'+src.name+'.log')).write_text(msg,encoding='utf-8')
        need(r.returncode!=0 and relative in msg and b'http://127.0.0.1' not in r.stdout,'missing source did not fail closed')
        return {'source':relative,'exit':r.returncode,'publicURLs':0}
    finally: dst.rename(src)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path);parser.add_argument('expected_sha256')
    parser.add_argument('track',choices=list(WASM));parser.add_argument('out',type=Path)
    parser.add_argument('--chromium',default=None,help='local browser executable; CI uses pinned Playwright Chromium')
    a=parser.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    rep={'result':'FAIL','track':a.track,'archive':a.archive.name,'platform':sys.platform}
    try:
        digest=sha(a.archive.read_bytes());rep['archiveSHA256']=digest
        need(re.fullmatch('[0-9a-f]{64}',a.expected_sha256) and digest==a.expected_sha256 and
             digest=='2b748e14e19ae8b1652d6852faeff1dfd5cd7ac852cc1e0e27923e414aa22c0a' and a.track=='agp1','wrong independently supplied archive identity/track')
        with tempfile.TemporaryDirectory(prefix='STRATA ') as d:
            where=Path(d)/'Тест игры';top='STRATA-West-and-Pond-local-dev'
            with zipfile.ZipFile(a.archive) as z:
                names=z.namelist()
                need(len(names)==len(set(names)) and all((p:=PurePosixPath(n)).parts[0]==top and
                    '..' not in p.parts and '\\' not in n and ':' not in n for n in names),'archive layout')
                prefix=top+'/unified/player/successor-input/'
                saved={n.removeprefix(prefix) for n in names if n.startswith(prefix)}
                need(not any(n in RETAINED or n in ADDED or n.startswith('agc3/') and n.endswith('.json') for n in saved),
                     'generated geometry was baked into player payload')
                z.extractall(where)
            root=where/top
            with launcher(root,out) as url:
                rep['browser']=browser_gate(url,a.track,out,a.chromium)
                rep['endpoints']=inventory(url,a.track)
                need(all(path.removeprefix('/successor-input/') in rep['endpoints'] for path in rep['browser']['post200CancelledJSON']),
                     'cancelled source outside independent exact-byte preflight')
            rep['lineEndings']=line_endings(root,a.track)
            rep['missingSource']=[missing_source(root,out,n) for n in
                ('source/source47.zip','source/historic/export_dev_historic_houses.py','source/historic/finish_bundle.py','player/successor-input/west-pond.json','player/successor-input/agp1.wasm')]
            rep['result']='PASS'
    except Exception:
        rep['failure']=traceback.format_exc()
        raise
    finally:
        (out/'result.json').write_text(json.dumps(rep,ensure_ascii=False,indent=2),encoding='utf-8')
if __name__=='__main__': main()
