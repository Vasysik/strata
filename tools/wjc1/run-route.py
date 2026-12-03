import os,subprocess,pathlib,sys,tempfile,time
browser,game,out=sys.argv[1:];game=pathlib.Path(game);out=pathlib.Path(out);out.mkdir(exist_ok=True,parents=True)
env=dict(os.environ,PYTHONIOENCODING='utf8',PYTHONDONTWRITEBYTECODE='1')
with (out/'server.log').open('wb') as log:
 s=subprocess.Popen([sys.executable,'-Bu',str(game/'unified/START_UNIFIED.py'),'--bare-url','--qa'],env=env,stdout=subprocess.PIPE,stderr=log)
 try:
  url=s.stdout.readline().decode().strip();assert url.startswith('http://127.0.0.1:') and url.endswith('/'),url
  subprocess.run([sys.executable,'-Bu',str(pathlib.Path(__file__).with_name('walk.py')),browser,url,str(out),'full'],check=True,env=env)
 finally:s.terminate();s.wait(timeout=12)
