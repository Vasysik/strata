"""Opt-in patch on a previously validated fixed interior stage, never the production player."""
from pathlib import Path
import argparse,json,shutil
from stage_successor_entry import one
from stage_ensemble_player import digest

# The actual independently admitted runtime digest must be inserted before CI can stage the branch.
PHYSICS_SHA='be54b149349f9326846041032d60e7ff585f8d0a8b5a39f62b34b0c408de3f09'

def stage(player,wasm):
    if not PHYSICS_SHA or digest(wasm)!=PHYSICS_SHA: raise ValueError('Exact independent AGD5 WASM required')
    file=player/'ensemble-pins.mjs'
    v=json.loads(file.read_text().removeprefix('export const ensemblePins=').removesuffix(';\n'))
    if not v.get('agc4WasmSha256') or v.get('agd5WasmSha256'):raise ValueError('Exclusively stage the first AGD5 over validated AGC4')
    body=player/'index.html'
    body.write_text(one(body.read_text(),'<button id="discover" hidden>','<button id="physical-door" hidden></button><button id="discover" hidden>'))
    app=player/'s1-app.mjs'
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
    shutil.copyfile(Path(__file__).with_name('agd5-paired-door.mjs'),player/'agd5-paired-door.mjs')
    shutil.copyfile(wasm,player/'successor-input'/'agd5.wasm')
    v['agd5WasmSha256']=PHYSICS_SHA
    file.write_text('export const ensemblePins='+json.dumps(v,sort_keys=True)+';\n')

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('player',type=Path);p.add_argument('wasm',type=Path)
    a=p.parse_args();stage(a.player,a.wasm)
