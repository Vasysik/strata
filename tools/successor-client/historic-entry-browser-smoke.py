"""Same first-person S1 runtime; ordinary WASD validates HEN2 front leaf, vestibule and upper kitchen."""
import argparse,json,math
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

LEAF='b513d87a613329ddceeb222f0c0c213a210e4400b226bbb30e5e6f91da5c3675'
HOUSE='319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32'
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('url');p.add_argument('out',type=Path);p.add_argument('--browser',choices=('chromium','firefox'),required=True)
a=p.parse_args();assert urlsplit(a.url).hostname in ('127.0.0.1','localhost');a.out.mkdir(parents=True,exist_ok=True)
def dump(n,v):(a.out/n).write_text(json.dumps(v,ensure_ascii=False,indent=2))
with sync_playwright() as pw:
    opts=({'args':['--no-sandbox','--use-gl=angle','--use-angle=swiftshader','--enable-unsafe-swiftshader']} if a.browser=='chromium'
        else {'headless':False,'firefox_user_prefs':{'webgl.force-enabled':True}})
    browser=getattr(pw,a.browser).launch(**opts);results={}
    for variant in ('open','closed'):
        page=browser.new_page(viewport={'width':1280,'height':800});errors=[];bad=[]
        page.on('pageerror',lambda e:errors.append(str(e)));page.on('response',lambda h:bad.append([h.status,h.url]) if h.status>=400 else None)
        now=lambda:page.evaluate('STRATA_S1_QA()')
        def move(axis,target,tol=8):
            for k in range(22):
                current=now()['feet'][axis]
                if abs(current-target)<=tol:return
                positive=target>current
                key=(('w' if positive else 's') if axis==0 else ('d' if positive else 'a'))
                page.keyboard.down(key)
                try:
                    if abs(current-target)<36:page.wait_for_timeout(24)
                    else:
                        op='>=' if positive else '<='
                        page.wait_for_function(f'STRATA_S1_QA().feet?.[{axis}]{op}{target+(-4 if positive else 4)}',timeout=14000)
                finally:page.keyboard.up(key)
                page.wait_for_timeout(35)
            raise AssertionError((axis,target,now()['feet']))
        try:
            page.goto(a.url+'?world=dev-successor&qa=1'+('&fixedFrontDoor=closed' if variant=='closed' else ''))
            page.wait_for_function("STRATA_S1_QA().ready||document.querySelector('#error').textContent",timeout=120000)
            assert now()['ready'],page.locator('#error').text_content()
            audit=page.evaluate('STRATA_S1_GPU_AUDIT()');one=[b for b in audit['batches'] if b.get('doorId')==LEAF]
            assert len(one)==1 and one[0]['doorState']==variant and one[0]['sourceOverlaySha256']==HOUSE
            assert len(audit['batches'])==20 and len(audit['sourceCatalog']['tileHashes'])==2 and len(audit['sourceCatalog']['rawHashes'])==1
            dump(variant+'-actual-gpu.json',audit)
            page.locator('#play').click();page.wait_for_function('STRATA_S1_QA().playing')
            street=now();e=street['engine']
            assert e['fixedFrontDoor']==variant and e['originalRetainedPrisms']==125 and e['originalDeckRemoved']==2 and e['leafCount']==16
            page.screenshot(path=str(a.out/(variant+'-street.png')))
            if variant=='closed':
                page.keyboard.down('w')
                try:
                    page.wait_for_function('STRATA_S1_QA().feet?.[0]>-99115',timeout=16000)
                    page.wait_for_timeout(400);first=now()
                    page.wait_for_timeout(650);last=now()
                finally:page.keyboard.up('w')
                assert last['tick']-first['tick']>=25 and abs(last['feet'][0]-first['feet'][0])<=1 and 26<=(-99064.84-last['feet'][0])<=34
                assert last['engine']['recoveries']=='0' and last['engine']['grounded']
                results[variant]={'street':street,'retainedContact':last,'firstContact':first,'leafDrawSha':one[0]['sha256']}
                page.screenshot(path=str(a.out/'closed-contact.png'))
                continue
            move(0,-98997);vestibule=now();assert abs(vestibule['feet'][1]-76785)<=7;page.screenshot(path=str(a.out/'open-vestibule.png'))
            move(2,50749);move(0,-98575);mid=now();assert abs(mid['feet'][1]-76925)<=10,(mid['feet'])
            move(2,50873);move(0,-98997);upper=now();assert abs(upper['feet'][1]-77065)<=8,(upper['feet'])
            page.screenshot(path=str(a.out/'open-upper-landing.png'))
            move(2,51249);move(0,-98879);move(2,51307);move(0,-98398);move(2,51082)
            kitchen=now();page.screenshot(path=str(a.out/'open-kitchen.png'))
            assert abs(kitchen['feet'][1]-77065)<=8 and kitchen['engine']['recoveries']=='0' and kitchen['engine']['grounded']
            trace=page.evaluate('STRATA_S1_TRACE(10000)')['samples']
            assert len(trace)>50 and all(math.hypot(t['feet'][0]-u['feet'][0],t['feet'][2]-u['feet'][2])<=8*(t['tick']-u['tick']) and abs(t['feet'][1]-u['feet'][1])<=31*(t['tick']-u['tick']) for t,u in zip(trace[1:],trace))
            results[variant]={'street':street,'vestibule':vestibule,'midLanding':mid,'upperLanding':upper,'upperKitchen':kitchen,'leafDrawSha':one[0]['sha256']}
            dump('trace-open.json',trace)
        finally:
            dump(variant+'-http-errors.json',{'requests':bad,'page':errors})
            if variant not in results:
                page.screenshot(path=str(a.out/(variant+'-failed.png')))
                try:dump(variant+'-failed.json',{**now(),'error':page.locator('#error').text_content()})
                except Exception:pass
            page.close()
        assert not errors and not bad
    assert results['open']['leafDrawSha']!=results['closed']['leafDrawSha']
    dump('route.json',results)
    print('PASS actual shared S1 browser street -> front leaf -> vestibule -> switchback stairs -> upper kitchen; closed leaf stops',a.browser)
    browser.close()
