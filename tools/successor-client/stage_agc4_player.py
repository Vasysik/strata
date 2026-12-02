
from pathlib import Path
import argparse,json,shutil
from stage_landing_trace import start as base
from stage_ensemble_player import digest
from stage_interior_renderer import patch_fixed_interior_renderer
PINS={'authored-interiors.json':'be5a91ff96ed2f9026c9c8d2e2093a48c7bbca125836533a30a6fedb30ad08b2','agc4.wasm':'e9436a06faaf336a905e6e62a2e5b5e4d6012ac7cba3f00e4c4d3a9020dc6eb4',
'agc4-landing.json':'3969c63264e22f2d05acb4f0e0d3f41144d6a8b5009a9e169e098c8d791bdbfb','agc4-kitchen.json':'412dd39469508f5a633c6adf08ddbffa4d8a801bed2996799ca1d18054c89848'}
if __name__=='__main__':
 p=argparse.ArgumentParser()
 for n in ('legacy','output','terrain','index','receipt','wasm','trace','authored','agc4','landing','kitchen'):
  p.add_argument(n,type=lambda v:Path(v).resolve())
 a=p.parse_args();parts=list(zip(PINS,(a.authored,a.agc4,a.landing,a.kitchen)))
 for n,q in parts:
  if digest(q)!=PINS[n]:raise ValueError(f'Exact AGC4 stage input hash: {n}')
 base(a);patch_fixed_interior_renderer(a.output)
 for n,q in parts:
  if n!='authored-interiors.json':shutil.copyfile(q,a.output/'successor-input'/n)
 shutil.copyfile(Path(__file__).with_name('agc4-trace.mjs'),a.output/'agc4-trace.mjs')
 p=a.output/'ensemble-pins.mjs'
 v=json.loads(p.read_text().removeprefix('export const ensemblePins=').removesuffix(';\n'))
 v['agc4WasmSha256']=PINS['agc4.wasm']
 p.write_text('export const ensemblePins='+json.dumps(v,sort_keys=True)+';\n')
