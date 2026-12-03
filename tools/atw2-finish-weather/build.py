"""Reproducibly join exact saved ATW1 presentation and exactly accepted three-house geometry; never repin physics."""
from pathlib import Path
import hashlib,sys,zipfile,io,json
H=lambda b:hashlib.sha256(b).hexdigest()
def ck(v,s):
 if not v:raise ValueError(s)
def repl(s,o,n):
 ck(s.count(o)==1,'Unknown anchor '+o[:60]);return s.replace(o,n,1)
def sl(s,a,b):
 ck(s.count(a)==s.count(b)==1 and s.index(a)<s.index(b),'Different frame bounds');return s[s.index(a):s.index(b)]
BASE='2e50b52e8d241e273a0c6f916edafce6d8f0e09b5286f1b71199e876f96bdc5f'
WX='8e26976cc9e3750ed0835a3fea4cae822abc05b103e57088d12c16d8e930ff28'
BASEP='STRATA-AGW2-local-dev/'
WXG='STRATA-ATW1/game/'
def load(p,h):
 d=Path(p).read_bytes();ck(H(d)==h,'Rejected archive input '+str(p));return zipfile.ZipFile(io.BytesIO(d))
def main(base,wx,out):
 b=load(base,BASE);w=load(wx,WX)
 u=BASEP+'unified/';rr='player/render/renderer.js';ss='START_UNIFIED.py'
 br=b.read(u+rr).decode();wr=w.read(WXG+rr).decode();sv=b.read(u+ss).decode()
 ck(H(br.encode())=='4d1216c8a4227bbc8aa3494d722a0e15ed5796ae8ad0ca9e50731d75c7cdda5b' and H(wr.encode())=='74d085697791112ada6e705d43a8c8f3100d4a42d73a1812259e0f8ffed9b54b','Unknown renderer')
 ck(H(sv.encode())=='aab68bee73107b84b9e66333f1d8e45d783f2ae7e0ecc04eabe95a238fa473db','Unknown launcher')
 key='c.kind==="successor-interior-leaf"';fkey=key+'||c.kind==="agw2-exterior-finish"||c.kind==="agw2-interior-finish"'
 begin=sl(br,'const finishComparison=','function drawList(m)')
 hide=sl(br,'  if(finishComparison&&globalThis.__STRATA_HIDE_FINISH__','  const matrix=chunkMatrix(m,c);\n  if(matrix')
 before=sl(br,'  // QA-only, read both color buffers','  cachedDraws=drawList(matrix);\n  backend.draw(matrix);')
 after=sl(br,'  if(pair){','  state.cpuSubmitMs=performance.now()-start;')
 ancestor=br
 for x in [begin,hide,before,after]:ancestor=repl(ancestor,x,'')
 ancestor=repl(ancestor,fkey,key)
 ck(H(ancestor.encode())=='58b30d3dd86f4c80d8427d9a522a02fa6696195bd2582b109021e5a0098f0e9d','Known common renderer ancestor is not reconstructible')
 merged=repl(wr,'function drawList(m){',begin+'function drawList(m){')
 merged=repl(merged,'  const matrix=chunkMatrix(m,c);\n  if(matrix',hide+'  const matrix=chunkMatrix(m,c);\n  if(matrix')
 merged=repl(merged,key+')?2:c.kind',fkey+')?2:c.kind')
 merged=repl(merged,'  cachedDraws=drawList(matrix);\n  backend.draw(matrix);',before+'  cachedDraws=drawList(matrix);\n  backend.draw(matrix);')
 merged=repl(merged,'  state.cpuSubmitMs=performance.now()-start;',after+'  state.cpuSubmitMs=performance.now()-start;')
 # Added finish is sheltered when interior; aperture illumination cannot spill to a different source parcel.
 home=json.loads(w.read('STRATA-ATW1/tools/inputs/08da.json'));fp=json.loads(b.read(u+'player/agw2-finish-pins.mjs').decode().split('=',1)[1].strip().rstrip(';'))
 p=fp['08da'];ck(H(w.read('STRATA-ATW1/tools/inputs/08da.json').rstrip(b'\n'))==p['bundle'] and home['interior_raw_sha256']==p['inside'] and home['interior']['house_raw_sha256']==p['house'],'Aperture does not belong to accepted rooms')
 merged=repl(merged,'const sheltered=c.kind==="successor-interior-static"||c.kind==="successor-interior-leaf";','const opaqueFinish=c.kind==="agw2-interior-finish";const sheltered=opaqueFinish||c.kind==="successor-interior-static"||c.kind==="successor-interior-leaf";')
 merged=repl(merged,'sheltered&&c.sourceOverlaySha256==="%s"?1:0'%p['house'],'sheltered&&(c.sourceOverlaySha256==="%s"||(opaqueFinish&&c.sourceHash==="%s"&&c.parcel==="%s"))?1:0'%(p['house'],p['inside'],p['parcel']))
 # QA-only effect isolation on the same renderer, camera and geometry. No mutable ordinary route.
 merged=repl(merged,'let pendingComparison=null','let qaOmit=null,pendingComparison=null')
 merged=repl(merged,'minutes.some(t=>!Number.isFinite(t)||t<0||t>5200000)','minutes.some(v=>{const t=typeof v==="object"?v?.minute:v;return !Number.isFinite(t)||t<0||t>5200000||(typeof v==="object"&&!["window","wet","sky"].includes(v?.omit));})')
 merged=repl(merged,'for(const t of minutes){\n   pinnedMinute=t;', 'for(const v of minutes){\n   qaOmit=typeof v==="object"?v.omit:null;const t=typeof v==="object"?v.minute:v; pinnedMinute=t;')
 merged=repl(merged,'finally{pinnedMinute=before;weatherNow=null;draw(m);','finally{qaOmit=null;pinnedMinute=before;weatherNow=null;draw(m);')
 merged=repl(merged,'gl.uniform1i(wx.wxRoom,sheltered&&','gl.uniform1i(wx.wxRoom,qaOmit!=="window"&&sheltered&&')
 merged=repl(merged,'gl.uniform1f(wx.wxWet,w.wet);','gl.uniform1f(wx.wxWet,qaOmit==="wet"?0:w.wet);')
 merged=repl(merged,'if(w)drawSky(m,w);','if(w&&qaOmit!=="sky")drawSky(m,w);')
 n=w.read(WXG+'player/render/atw-west.bin');ck(n==zipfile.ZipFile(io.BytesIO(b.read(u+'source/source47.zip'))).read('-1_0/nature.bin'),'region source mismatch')
 a=w.read(WXG+'player/render/atmosphere.mjs')
 sv=repl(sv,H(br.encode()),H(merged.encode()));sv=repl(sv,'HOME=Path(__file__)',"PINS.update("+repr({'player/render/atmosphere.mjs':H(a),'player/render/atw-west.bin':H(n)})+")\nHOME=Path(__file__)")
 changes={u+rr:merged.encode(),u+ss:sv.encode(),u+'player/render/atmosphere.mjs':a,u+'player/render/atw-west.bin':n}
 note='''STRATA / западный район. Проверка атмосферы и трёх домов.
Запуск: py -3 START.py (или python3 START.py); откройте первую ссылку «Единый западный район» и нажмите «Войти в мир».
T: мокрый пасмурный день → ночь → сухой ясный день → ход местного времени (1 игровая минута за 5 секунд). Четыре запасные ссылки запускают исходные сценарии без изменений.
Освещаются реальные поверхности района; у одного кухонного проёма 08da виден локальный дневной свет. Это не включённые лампы. Влажное дорожное покрытие, туман и небо зависят от местных данных и художественной модели времени. Не реализованы осадки частицами, лужи, разводка электричества или глобальная погода.
'''
 changes[BASEP+'ПОГОДА.txt']=note.encode()
 all={n:b.read(n) for n in b.namelist()};all.update(changes)
 with zipfile.ZipFile(out,'x',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
  for name,raw in sorted(all.items()):
   info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=0o100644<<16;z.writestr(info,raw,compresslevel=9)
 print(json.dumps({'base':BASE,'weather':WX,'app':H(Path(out).read_bytes()),'memberCount':len(all),'unchanged':len(all)-len(changes),'changes':{k:H(v) for k,v in changes.items()}},indent=2))
if __name__=='__main__':main(*sys.argv[1:])
