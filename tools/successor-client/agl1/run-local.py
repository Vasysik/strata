"""Run a real course against the local game; both share the same loopback namespace."""
import os,subprocess,sys
from pathlib import Path
w=Path(__file__).parent
stage,metro,east,out,engine=sys.argv[1:];m=Path(metro);out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
with (out/'server.log').open('wb') as log:
 p=subprocess.Popen([sys.executable,'-Bu',str(Path(stage)/'unified/START_UNIFIED.py'),'--qa'],stdout=subprocess.PIPE,stderr=log)
 try:
  url=p.stdout.readline().decode().strip();assert url.startswith('http://127.0.0.1:')
  subprocess.run([sys.executable,'-B',w/'course.py',url,out,m/'west-one-world-preflight.json',m/'agw2-authored-connector.json',*[Path(east)/(k+'-route-input.json') for k in ('b481','736c','lower')],'--browser',engine],check=True)
 finally:p.terminate();p.wait(timeout=10)
