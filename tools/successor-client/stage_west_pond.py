"""Local WPD1, real final street and natural bank, original water facets only."""
import argparse,json,shutil
from pathlib import Path
from stage_successor_entry import stage,digest,one
from stage_successor_renderer import patch_a02
from stage_agc2_renderer import patch_agc2
from stage_ensemble_player import stage_projection
PINS={
 'dev-terrain.json':'67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c',
 'west-pond.json':'e35bbad84cf1596aba1e6acf9e8e395a497ebca5027567e4ed6f4578d3fbff03',
 'wpd1.wasm':'a874236ec3e89313fd5e067013aa76603dda68ea4dd29bacffa7d843f1e1654d',
}
def build(a):
    source=list(zip(PINS,(a.terrain,a.pond,a.wasm)))
    for n,p in source:
        if digest(p)!=PINS[n]:raise ValueError('Exact WPD1 input mismatch: '+n)
    out=a.output;stage(a.legacy,out);patch_a02(out);patch_agc2(out);stage_projection(out)
    here=Path(__file__).parent
    for n in ('west-pond-source.mjs','west-pond-projection.mjs','west-pond-runtime.mjs','successor-agc2-runtime.mjs','successor-agc2-source.mjs'):
        shutil.copyfile(here/n,out/n)
    sub=out/'successor-input';sub.mkdir()
    for n,p in source:shutil.copyfile(p,sub/n)
    entry=out/'successor-entry.mjs'
    entry.write_text(one(entry.read_text()," if(!rootPins&&rawProducerPins){",""" if(!rootPins&&!rawProducerPins){
  const {makePondEntry}=await import('./west-pond-runtime.mjs');
  return makePondEntry({pageURL,fetchAsset});
 }
 if(!rootPins&&rawProducerPins){"""))
    r=out/'render/records.mjs'
    r.write_text(one(r.read_text(),'export async function projectScene(w, spec) {',"""export async function projectScene(w, spec) {
    if(spec?.westPond){
        const {projectPond}=await import("../west-pond-projection.mjs");
        return projectPond(w,spec.westPond,projectScene);
    }"""))
    r=out/'render/renderer.js'
    r.write_text(one(r.read_text(),'c.kind===10?1:c.kind==="successor-exterior"?2:c.kind==="road"?3:0',
      '(c.kind===10||c.kind==="pond-natural"||c.kind==="pond-water")?1:c.kind==="successor-exterior"?2:c.kind==="road"?3:0'))
    for n in ('s1-app.mjs','runtime.mjs','city-runtime.mjs'):
        p=out/n;s=one(p.read_text(),"scene.stage==='dev-city-successor-prism'","(scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-wpd1')")
        if n=='s1-app.mjs':
            s=one(s,'actual.rawBuildingCount!==2','actual.rawBuildingCount!==(scene.firstWindowParcels??2)')
            s=one(s,'Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа',
                'Локальный DEV · последний отрезок улицы, затем сухой подход к пруду · отдельная точка входа')
        p.write_text(s)
    p=out/'build.json';b=json.loads(p.read_text());b['stage']='strata-successor-wpd1-west-pond-natural-bank'
    b['assets']={f.relative_to(out).as_posix():digest(f) for f in sorted(out.rglob('*')) if f.is_file() and f!=p}
    p.write_text(json.dumps(b,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('legacy','output','terrain','pond','wasm'):p.add_argument(n,type=lambda x:Path(x).resolve())
    build(p.parse_args())
