"""Stage exact unified AGW1 through the standard small shared S1 player."""
import argparse
import json
from pathlib import Path
import shutil
from stage_successor_entry import stage,digest,one
from stage_successor_renderer import patch_a02
from stage_agc2_renderer import patch_agc2
from stage_ensemble_player import stage_projection
from stage_interior_renderer import patch_fixed_interior_renderer
PINS={
 'street-rational.json':'dfa3e13c9388561d19c2650a3228babb823b96a39a7faf491ba6f841f7b55c1c',
 'agw1-north-paving.json':'f63791c830fad8a515213106ca675b0c1452844c6fc291a21da87f8e28ab6ddf',
 'hillside-cut.json':'c38937d4a1d9ff13729516badc50741e17c996ac2c27adc1bf7ba189f9fec1a9',
 'hillside-lower.json':'0074a670f99608d7c573d84bfd111ac56f38efa3b56f1fc6f7932646d8d56c5b',
 'hillside-upper.json':'fd67d131a374737b7cedca580d34b020f99eb3fe58496a94b8d6cc41a7f76305',
 'historic-08da.json':'319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32',
 'agw1.wasm':'03484eb3753953874fd9d1c367fa80134d85d359f6d7a7974f39126834705fc0',
 'authored-interiors.json':'be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2',
 'dev-terrain.json':'67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c',
 'agc3-ensemble-index.json':'188ddfbb409b7077a98c1cf4c0951481198a209712626268ac850395a80565d3',
 'agc3-ensemble-receipt.json':'78720d73571b06d2bb21b2455150daae8f7bc8f2be14efd246cba3248e35763d',
}
def build(a):
    source=a.inputs
    for n,h in PINS.items():
        if digest(source/n)!=h:raise ValueError('AGW1 exact staged source mismatch: '+n)
    out=a.output;stage(a.legacy,out)
    patch_a02(out);patch_agc2(out);stage_projection(out);patch_fixed_interior_renderer(out)
    here=Path(__file__).parent
    for n in ('west-paving-source.mjs','west-unified-paving.mjs','west-unified-source.mjs','west-unified-runtime.mjs','west-unified-projection.mjs','west-unified-transaction.mjs',
             'historic-entry-source.mjs','historic-entry-projection.mjs','hillside-source.mjs','hillside-projection.mjs',
             'successor-agc2-runtime.mjs','successor-agc2-source.mjs','successor-ensemble-source.mjs'):
        shutil.copyfile(here/n,out/n)
    sub=out/'successor-input';sub.mkdir()
    for n in PINS:shutil.copyfile(source/n,sub/n)
    entry=out/'successor-entry.mjs'
    entry.write_text(one(entry.read_text()," if(!rootPins&&rawProducerPins){",""" if(!rootPins&&!rawProducerPins){
  const {makeWestUnifiedEntry}=await import('./west-unified-runtime.mjs');
  return makeWestUnifiedEntry({pageURL,fetchAsset});
 }
 if(!rootPins&&rawProducerPins){"""))
    r=out/'render/records.mjs'
    r.write_text(one(r.read_text(),'export async function projectScene(w, spec) {',"""export async function projectScene(w, spec) {
    if(spec?.westUnified){
        const {projectWestUnified}=await import("../west-unified-projection.mjs");
        return projectWestUnified(w,spec.westUnified,projectScene);
    }"""))
    for n in ('s1-app.mjs','runtime.mjs','city-runtime.mjs'):
        p=out/n
        s=one(p.read_text(),"scene.stage==='dev-city-successor-prism'","(scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-agw1')")
        if n=='s1-app.mjs':
            s=one(s,'actual.rawBuildingCount!==2','actual.rawBuildingCount!==(scene.firstWindowParcels??2)')
            s=one(s,'Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа',
                'Локальный DEV · один район, жилой подъезд и дом с подвалом · непрерывное перемещение')
        p.write_text(s)
    r=out/'render/renderer.js'
    r.write_text(one(r.read_text(),'c.kind===10?1:', '(c.kind===10||c.kind==="hillside-cut")?1:'))
    body=out/'index.html'
    body.write_text(one(body.read_text(),'<button id="discover" hidden>','<button id="physical-door" hidden></button><button id="discover" hidden>'))
    app=out/'s1-app.mjs'
    s=one(app.read_text(),"document.addEventListener('keydown',e=>{if(!playing)return;", """const doorButton=$('physical-door');
function showPhysicalDoor(){
 const d=playing?runtime?.doorAction?.():null;
 doorButton.hidden=!d;doorButton.disabled=!d?.enabled;
 if(d)doorButton.textContent=d.label;
}
async function tryPhysicalDoor(){
 if(!playing||!runtime?.doorAction?.()?.enabled)return;
 try{await runtime.toggleDoor();showPhysicalDoor();}
 catch(e){error(e.message);}
}
doorButton.onclick=tryPhysicalDoor;
document.addEventListener('keydown',e=>{if(!playing)return;""")
    s=one(s,"if(e.ctrlKey||e.altKey||e.metaKey)return;if(settings.keys","if(e.ctrlKey||e.altKey||e.metaKey)return;if(e.code==='KeyE'&&runtime?.toggleDoor){e.preventDefault();if(!e.repeat)void tryPhysicalDoor();return;}if(settings.keys")
    app.write_text(one(s,"   $('objective').textContent=canDiscover()","   showPhysicalDoor();\n   $('objective').textContent=canDiscover()"))
    m=json.loads((out/'build.json').read_text())
    m['stage']='strata-successor-agw1-single-local-world'
    m['assets']={f.relative_to(out).as_posix():digest(f) for f in sorted(out.rglob('*')) if f.is_file() and f!=out/'build.json'}
    (out/'build.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('legacy','output','inputs'):p.add_argument(n,type=lambda s:Path(s).resolve())
    build(p.parse_args())
