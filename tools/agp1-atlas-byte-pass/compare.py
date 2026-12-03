from pathlib import Path
import sys,json,statistics as st
d,p=Path(sys.argv[1]),sys.argv[2];all={}
for tag in ['base','candidate']:
 xs=[json.loads((d/f'{p}-{i}-{tag}.json').read_text())['results'] for i in [1,2]]
 all[tag]=[z for x in xs for z in x]
for a,b in zip(all['base'],all['candidate']):
 for k in ['allRangeDigests','mesh','batches','pages','freshTextureReads','latch','nonce','exactPoseAndTick']:
  assert a[k]==b[k],k
 assert a['pages']==18 and a['batches']==42 and a['freshTextureReads']==36
summary={tag:{k:[z[k] for z in rows] for k in ['t','gap','physicsPrepareToSealMs']} for tag,rows in all.items()}
med={k:[st.median(summary[x][k]) for x in ['base','candidate']] for k in ['t','gap','physicsPrepareToSealMs']}
v={'exactGPURanges':42,'freshTexturesEveryTime':36,'inputs':'ABBA, 3 W/E switches each trial','times':summary,'pairedMedians':med}
(d/'comparison.json').write_text(json.dumps(v,indent=2));print(json.dumps(v))
