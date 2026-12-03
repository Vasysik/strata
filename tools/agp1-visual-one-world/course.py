"""Generate the combined test from the exact complete accepted contour route. No movement API injection."""
import sys,hashlib
from pathlib import Path
src,dst=map(Path,sys.argv[1:]);s=src.read_text();assert hashlib.sha256(src.read_bytes()).hexdigest()=='5bf6a225476a38b6194005a79e4395a8be58b29333d41e7091c2e163af73699b'
s=s.replace("DOOR='", "pond_route=exact(Path(__file__).parent/'original-route.json','0a6c17d6c11f798e64e679905788f60664dc1db691cea8fcd518f0e1cc3803c7')\nseals={}\nDOOR='")
s=s.replace("    steps.append({'phase':phase","    for q in stream()['transfers']:seals[q['revision']]=q\n    steps.append({'phase':phase")
i=s.index(' def leg(i):');j=s.index(' try:\n  page.add_init_script',i);s=s[:i]+Path(__file__).with_name('detour-snippet.txt').read_text()+s[j:]
a="  moves=stream()['transfers'];assert [(r['from'],r['to']) for r in moves]==[(-11,-12),(-12,-11),(-11,-10),(-10,-11),(-11,-10),(-10,-9),(-9,-10),(-10,-11)]\n  assert all(r['exactPose'] and r['poseBefore']==r['poseAfter'] and r['latches']==[1,2,1,2] for r in moves)"
b="""  for q in stream()['transfers']:seals[q['revision']]=q
  moves=[seals[k] for k in sorted(seals)];sequence=[-11,-12,-11, -12,-11,-10, -11,-12,-11,-10,-9,-10,-8, -10,-9,-10,-11, -10,-11,-10,-9,-10,-11]
  assert [(r['from'],r['to']) for r in moves]==list(zip(sequence,sequence[1:])),[(r['from'],r['to']) for r in moves]
  assert all(r['exactPose'] and r['poseBefore']==r['poseAfter'] and r['latches']==([1,2,1,2] if i<5 else [2,2,2,1]) for i,r in enumerate(moves))
  assert end['engine']['heavyLatch']==2 and end['engine']['historicalLatch']==2 and end['engine']['doorNonce']==2 and end['engine']['recoveries']=='0'
"""
assert s.count(a)==1;s=s.replace(a,b)
dst.write_text(s)
