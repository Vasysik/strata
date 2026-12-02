"""Adapt the pinned A08 real two-client gate to the immutable DEV city.
The A08 implementation and its authentication/RTC/offline assertions stay intact.
Only the world identity, source-road direction and bounded browser launch change.
"""
import argparse,json,pathlib,subprocess,sys
def main():
 p=argparse.ArgumentParser()
 p.add_argument("site",type=pathlib.Path);p.add_argument("out",type=pathlib.Path)
 p.add_argument("a08",type=pathlib.Path);p.add_argument("--browser",choices=["chromium","firefox"],required=True)
 a=p.parse_args();site=a.site.resolve();out=a.out.resolve();root=a.a08.resolve()
 b=json.loads((site/"build.json").read_text());c=json.loads((site/"city-catalog.json").read_text())
 assert b["canonicalWorld"] is False and b["contextId"]==c["contextId"] and b["closedDevelopmentPresence"]=={"default":False,"loopbackOnly":True,"E1":False,"replicated":0}
 # Select a real point on the source road from the verified tour.
 tour=json.loads((site/"city-tour.json").read_text());origin=c["spawn"]
 target=next(q["feet"] for q in tour["checkpoints"] if sum((q["feet"][i]-origin[i])**2 for i in (0,2))>=10000)
 dx,dz=target[0]-origin[0],target[2]-origin[2]
 axis=0 if abs(dx)>=abs(dz) else 2
 sign=1 if target[axis]>origin[axis] else -1
 heading={ (0,1):"math.pi/2",(0,-1):"-math.pi/2",(2,1):"math.pi",(2,-1):"0" }[axis,sign]
 s=(root/"game-presence/browser.py").read_text()
 def patch(old,new):
  nonlocal s
  assert s.count(old)==1,old
  s=s.replace(old,new)
 patch('WORLD="347321482b9cdf11462e106f343e8999c2f50c80b43db196adb5db752b96733b"',f'WORLD="{b["contextId"]}"')
 patch('return pw.chromium.launch()','return pw.chromium.launch(args=["--no-sandbox","--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"])')
 patch('return pw.firefox.launch(headless=False,env=dict(os.environ,DISPLAY=":"+display))','return pw.firefox.launch(headless=False,env=dict(os.environ,DISPLAY=":"+display),firefox_user_prefs={"webgl.force-enabled":True})')
 patch('before=s["game"]["feet"];angle=math.pi/2-s["game"]["view"]["yaw"]',f'before=s["game"]["feet"];angle={heading}-s["game"]["view"]["yaw"]')
 patch('STRATA_S1_QA().feet[0]>q+50",arg=before[0]',f'{sign}*(STRATA_S1_QA().feet[{axis}]-q)>50",arg=before[{axis}]')
 patch('s["game"]["feet"][0]>start[i]["game"]["feet"][0]+50',f'{sign}*(s["game"]["feet"][{axis}]-start[i]["game"]["feet"][{axis}])>50')
 patch('x=start[1-i]["game"]["feet"][0]',f'x=start[1-i]["game"]["feet"][{axis}]')
 patch('Number(p.pose.feet[0])>x+50)',f'{sign}*(Number(p.pose.feet[{axis}])-x)>50)')
 out.mkdir(parents=True,exist_ok=True)
 # Preserve original ROOT resolution. No edit to the checked-out A08 file.
 test=root/"game-presence/a10-dev-browser.generated.py"
 test.write_text(s)
 (out/"test-input.json").write_text(json.dumps({"contextId":b["contextId"],"sourceWorld":b["sourceWorld"],"roadOrigin":origin,"roadTarget":target,"axis":axis,"sign":sign,"E1":False},indent=2))
 try:subprocess.run([sys.executable,str(test),str(site),str(out),"--browser",a.browser],check=True)
 finally:test.unlink(missing_ok=True)
if __name__=="__main__":main()
