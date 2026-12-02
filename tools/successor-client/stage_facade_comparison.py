"""Proof-only rendering opt-in after an ordinary historic or unified game staging."""
import argparse,hashlib,shutil
from pathlib import Path
from stage_successor_entry import one
PIN='9aef4a3f757fd9907f523cf2136092d4f3c98661f44c4d25f57fa73a3f465e4d'
def patch(player,raw,kind):
 if len(raw.read_bytes())!=96564 or hashlib.sha256(raw.read_bytes()).hexdigest()!=PIN:
  raise ValueError('Exact individually verified 08da relief bytes required')
 shutil.copyfile(raw,player/'successor-input/historic-facade-relief.json')
 shutil.copyfile(Path(__file__).with_name('facade-relief.mjs'),player/'facade-relief.mjs')
 paint=player/'render/renderer.js'
 paint.write_text(one(paint.read_text(),'c.kind==="successor-interior-leaf")?2','c.kind==="successor-interior-leaf"||c.kind==="facade-relief")?2'))
 runtime=player/('west-unified-runtime.mjs' if kind=='unified' else 'historic-entry-runtime.mjs')
 s="import {fetchFacade} from './facade-relief.mjs';\n"+runtime.read_text()
 marker=' const url=new URL(pageURL);' if kind=='unified' else ' const url=new URL(pageURL),variant=2;'
 s=one(s,marker,marker+"""
 const face=url.searchParams.get('facadeProof');
 if(face!==null&&(url.searchParams.get('qa')!=='1'||!['off','on'].includes(face)))throw Error('Facade before/after is proof-only');
 const relief=face==='on'?await fetchFacade(url,fetchAsset):null;""")
 s=one(s,'generation:revision,heavyToken,streets}', 'generation:revision,heavyToken,streets,relief}') if kind=='unified' else one(s,'input:{...p,variant},generation:revision}', 'input:{...p,variant},generation:revision,relief}')
 runtime.write_text(s)
 proj=player/('west-unified-projection.mjs' if kind=='unified' else 'historic-entry-projection.mjs')
 s="import {appendFacade} from './facade-relief.mjs';\n"+proj.read_text()
 if kind=='unified':
  s=one(s,'{input,states,generation,heavyToken,streets}', '{input,states,generation,heavyToken,streets,relief}')
  s=one(s,'return heavyToken?projectInterior(base,{token:heavyToken,west:input.west,generation}):base;',
       'return appendFacade(heavyToken?await projectInterior(base,{token:heavyToken,west:input.west,generation}):base,relief);')
 else:
  s=one(s,'{input,generation},project','{input,generation,relief},project')
  s=one(s,'return {verts,chunks,atlas:{...ground.atlas,pages}', 'return appendFacade({verts,chunks,atlas:{...ground.atlas,pages}')
  s=one(s,'sourceHashes:chunks.map(x=>x.sourceHash)};', 'sourceHashes:chunks.map(x=>x.sourceHash)},relief);')
 proj.write_text(s)
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('player',type=Path);p.add_argument('raw',type=Path);p.add_argument('kind',choices=('historic','unified'))
 a=p.parse_args();patch(a.player,a.raw,a.kind)
