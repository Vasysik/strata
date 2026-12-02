"""Stage exact HEN2 historic entry in the standard S1 player, without old scenes."""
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
 'dev-terrain.json':'67abcc14e7c5dd0af5410b4bb9b2c4c9be74415d70d2fa1733a00898e1721c6c',
 'historic-base.json':'0108e8eafbf12faed63fa71160c5140f2e38cea10c35086f9d086b34e61432cb',
 'historic-08da.json':'319eca39726fe777d9788a9fc397ac6a5595351f71df2da4601ba0ab170bce32',
 'hen2.wasm':'705af64bed354328d819d0f816349c4aea72d9dd353628c3da99d318398dd358',
}
def build(a):
    src=list(zip(PINS,(a.terrain,a.base,a.house,a.wasm)))
    for n,p in src:
        if digest(p)!=PINS[n]:raise ValueError('Independent HEN2 input checksum: '+n)
    out=a.output;stage(a.legacy,out)
    patch_a02(out);patch_agc2(out);stage_projection(out);patch_fixed_interior_renderer(out)
    here=Path(__file__).parent
    for f in ('historic-entry-source.mjs','historic-entry-runtime.mjs','historic-entry-projection.mjs','successor-agc2-runtime.mjs','successor-agc2-source.mjs','successor-ensemble-source.mjs'):
        shutil.copyfile(here/f,out/f)
    sub=out/'successor-input';sub.mkdir()
    for n,p in src:shutil.copyfile(p,sub/n)
    entry=out/'successor-entry.mjs'
    entry.write_text(one(entry.read_text()," if(!rootPins&&rawProducerPins){",""" if(!rootPins&&!rawProducerPins){
  const {makeHistoricEntry}=await import('./historic-entry-runtime.mjs');
  return makeHistoricEntry({pageURL,fetchAsset});
 }
 if(!rootPins&&rawProducerPins){"""))
    r=out/'render/records.mjs'
    r.write_text(one(r.read_text(),'export async function projectScene(w, spec) {',"""export async function projectScene(w, spec) {
    if(spec?.historicEntry){
        const {projectHistoric}=await import("../historic-entry-projection.mjs");
        return projectHistoric(w,spec.historicEntry,projectScene);
    }"""))
    for n in ('s1-app.mjs','runtime.mjs','city-runtime.mjs'):
        p=out/n
        s=one(p.read_text(),"scene.stage==='dev-city-successor-prism'","(scene.stage==='dev-city-successor-prism'||scene.stage==='dev-city-successor-hen2')")
        if n=='s1-app.mjs':
            s=one(s,'actual.rawBuildingCount!==2','actual.rawBuildingCount!==(scene.firstWindowParcels??2)')
            s=one(s,'Локальный DEV-пилот · 8 участков рельефа · 2 поворотных здания · без интерьеров, сети и игрового атласа',
                'Локальный DEV · жилой дом, подъезд и квартира наверху · наружная дверь в фиксированном открытом положении')
        p.write_text(s)
    m=json.loads((out/'build.json').read_text())
    m['stage']='strata-successor-hen2-authored-front-entrance-local-dev'
    m['assets']={f.relative_to(out).as_posix():digest(f) for f in sorted(out.rglob('*')) if f.is_file() and f!=out/'build.json'}
    (out/'build.json').write_text(json.dumps(m,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('legacy','output','terrain','base','house','wasm'):p.add_argument(n,type=lambda s:Path(s).resolve())
    build(p.parse_args())
