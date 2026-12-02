#!/usr/bin/env python3
import json,sys,os,threading,functools,http.server
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(sys.argv[1]).resolve(); engines=sys.argv[2:] or ['chromium','firefox']; out=root/'screenshots';out.mkdir(exist_ok=True)
results=[]
server=http.server.ThreadingHTTPServer(("127.0.0.1",0),functools.partial(http.server.SimpleHTTPRequestHandler,directory=str(root)))
threading.Thread(target=server.serve_forever,daemon=True).start()
with sync_playwright() as pw:
    for engine in engines:
        opts={'headless':True}
        if engine=='chromium' and os.environ.get('CHROMIUM_PATH'): opts.update(executable_path=os.environ['CHROMIUM_PATH'],args=['--no-sandbox'])
        browser=getattr(pw,engine).launch(**opts);page=browser.new_page(viewport={'width':1440,'height':1000},device_scale_factor=1); errors=[];page.on('pageerror',lambda e: errors.append(str(e))); page.set_content((root/'index.html').read_text(encoding='utf-8'),wait_until='load') if os.environ.get('PREVIEW_INLINE_TEST') else page.goto(f'http://127.0.0.1:{server.server_port}/index.html');page.locator('#era-title').wait_for();assert page.locator('#dag [data-event]').count()==38;assert page.locator('#dag [data-edge]').count()==47;assert page.locator('#event-count').inner_text()=='38/38'
        states=[]
        for i,count in enumerate([0,2,2,4,6,6,6]):
            page.locator(f'#eras [data-epoch="{i}"]').click(); assert page.locator('#epoch').input_value()==str(i);assert page.locator('#map-count').inner_text().startswith(f'{count} parcels');states.append(page.locator('#era-title').inner_text())
            if i in (0,3,6):page.screenshot(path=str(out/f'{engine}-state-{i}.png'),full_page=True)
        page.locator('#until-events').click();page.locator('#eras [data-epoch="0"]').click();assert page.locator('#event-count').inner_text()=='0/38'
        page.locator('#selected').click();assert page.locator('#epoch').input_value()=='6';assert 'grade +13 cm' in page.locator('#parcel-detail').inner_text();assert 'abandoned' in page.locator('#parcel-detail').inner_text();assert page.locator('#grades tr').count()==6
        page.locator('#event-detail button').first.click();assert page.locator('#event-detail strong').inner_text()!='Decay / Maintenance shock';page.locator('#event-detail button').last.click();assert page.locator('#event-detail strong').inner_text()=='Decay / Maintenance shock'
        page.locator('#all-events').click();assert page.locator('#events button').count()==38
        page.locator('#both').click();assert page.locator('#metrics .metric b').first.inner_text()=='82'
        images=[]
        for mode in ('natural','surface','delta'):
            page.locator('#'+mode).click(); assert page.locator('#'+mode).get_attribute('aria-pressed')=='true';images.append(page.locator('#local').evaluate('(c)=>c.toDataURL()'))
        assert len(set(images))==3
        page.locator('#local').screenshot(path=str(out/f'{engine}-terrain.png'));page.locator('#dag').screenshot(path=str(out/f'{engine}-causality.png'));page.screenshot(path=str(out/f'{engine}-overview.png'),full_page=True)
        page.set_viewport_size({'width':390,'height':844});assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1');page.screenshot(path=str(out/f'{engine}-mobile.png'),full_page=True);assert not errors,errors
        results.append({'browser':engine,'version':browser.version,'states':states,'events':38,'causal_edges':47,'terrain_modes':3,'responsive':True,'load_mode':'inline document' if os.environ.get('PREVIEW_INLINE_TEST') else 'local HTTP','page_errors':errors,'status':'PASS'});browser.close()
(root/'browser-results.json').write_text(json.dumps(results,indent=2)+'\n');print(json.dumps(results,indent=2))
