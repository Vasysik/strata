"""Read the actual post-keyup grounded pose, even for the final correction.
No change to an authored waypoint, allowed tolerance, player authority or game."""
import sys
from pathlib import Path
for name in sys.argv[1:]:
    p=Path(name);s=p.read_text()
    def once(a,b):
        global s
        assert s.count(a)==1,(p,a,s.count(a))
        s=s.replace(a,b)
    once(' def go(x,z,tol=13):\n  for _ in range(8):',' def go(x,z,tol=13):\n  for attempt in range(25):')
    once('polling=\'raf\',timeout=3000)\n     continue','''polling='raf',timeout=3000)
     p=snap()
     assert p['engine']['recoveries']=='0',(phase,p)
     if not p['engine']['grounded'] or math.hypot(x-p['feet'][0],z-p['feet'][2])>tol:continue''')
    once('   orient(math.atan2(dx,-dz))','   if attempt==24:break  # sample the last keyup; do not make an unchecked movement\n   orient(math.atan2(dx,-dz))')
    if 'seals={}' in s:
        once('after eight exact window transfers','and pond after 22 exact window transfers')
        once("'steps':steps[-32:],'stream':stream()", "'steps':steps[-32:],'stream':stream(),'retainedTransfers':list(seals.values())")
    p.write_text(s)
