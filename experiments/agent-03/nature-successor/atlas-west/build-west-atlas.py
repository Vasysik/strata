"""Write a new, loopback-only map derivative; do not edit the source archive or live checkout."""
import argparse, ast, hashlib, re, zipfile
from pathlib import Path, PurePosixPath
P=argparse.ArgumentParser()
for n in ("agp1_zip","nature_wasm","out"):
    P.add_argument(n,type=Path)
a=P.parse_args()
here=Path(__file__).resolve().parent
atlas=here.parent/"atlas"
base="STRATA-AGP1-city-to-pond/"
def sha(b):
    return hashlib.sha256(b).hexdigest()
def need(ok,msg):
    if not ok:
        raise ValueError(msg)
zraw=a.agp1_zip.read_bytes()
wasm=a.nature_wasm.read_bytes()
need(sha(zraw)=="7ff375c8ddee2c44b0e59ece9e526608bdb17b9473f03ed7a638f5cee3641478","Exact original AGP1 required")
need(sha(wasm)=="80174742bf496cb80bb8f68145cf5d065a20ca96835281ef83cb5d2eb1895fa5","Exact original A03 WASM required")
need(not a.out.exists(),"Use a fresh output directory")
h=a.out.resolve()
with zipfile.ZipFile(a.agp1_zip) as z:
    for source in z.namelist():
        need(source.startswith(base) and ".." not in PurePosixPath(source).parts and "\\" not in source,"Unknown source path")
        if source.endswith("/"):
            continue
        p=h/source.removeprefix(base)
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(z.read(source))
launch=h/"START_UNIFIED.py"
text=launch.read_text()
mat=re.search(r"^PINS=(.*)$",text,re.M)
pins=ast.literal_eval(mat[1])
for k,v in pins.items():
    need(sha((h/k).read_bytes())==v,"AGP1 original entry differs: "+k)
terrain=h/"player/terrain"
local=terrain/"west-atlas"
local.mkdir()
for name in ("region-ground.mjs","nature-regions.mjs"):
    (terrain/name).write_bytes((atlas.parent/name).read_bytes())
(terrain/"nature_wasm.wasm").write_bytes(wasm)
for name in ("atlas-data.mjs","atlas-worker.mjs","atlas-view.mjs","index.html"):
    (local/name).write_bytes((atlas/name).read_bytes())
for name in ("west-host.mjs","west-source.mjs","west-view.mjs"):
    (local/name).write_bytes((here/name).read_bytes())
def edit(p,old,new):
    s=p.read_text()
    need(s.count(old)==1,"Exact patch anchor differs: "+p.name+" "+old)
    p.write_text(s.replace(old,new))
app=h/"player/west-runtime-v2.mjs"
edit(app,"import {candidate", 'import {createWestMapHost} from "./terrain/west-atlas/west-host.mjs";\nimport {candidate')
edit(app,"showMap:()=>false","showMap:createWestMapHost(scene,SHA)")
data=local/"atlas-data.mjs"
edit(data,"REGION_CM/(2*m)","25000/m")
view=local/"atlas-view.mjs"
edit(view,'import {REGION_CM as R,regionAt}', 'import {attachWest} from "./west-view.mjs";\nimport {REGION_CM as R,regionAt}')
edit(view,"x:-90000,z:50000,s:0","x:-93900,z:44600,s:0")
edit(view,"R*1.5/Math.max(w,h)","74000/Math.max(w,h)")
edit(view,"  if(sel){const","  panel.render(ctx,project,tiles.get(\"-1,0\"));\n  if(sel){const")
edit(view,'  out.value="Высота: "+meter(a.heightCm);',
 '''  const cm=panel.clipRead(x,z);
  if(cm!==null)out.dataset.heightCm=cm;
  out.value=cm===null?"A03: "+meter(a.heightCm):"Природная отметка C1: "+meter(cm);''')
start=view.read_text()
part=start.index("// Optional A10 handoff:")
view.write_text(start[:part]+'''// Host-verified runtime supplies the only player position. No query override.
const panel=attachWest({redraw,recenter:(x,z,span)=>{
 c={x,z,s:span/Math.max(w,h)};replan()
}});
startWorker();new ResizeObserver(resize).observe(cv);resize();
''')
page=local/"index.html"
edit(page,'<title>STRATA • Атлас местности</title>','<title>STRATA • Западный район</title>')
edit(page,'</style>', '''.layout{min-height:0}aside{padding:16px}h1{font-size:clamp(23px,3vw,32px)}.intro p{margin:4px 0}
#west-status{line-height:1.28;margin:5px 0}section{margin-top:10px;padding-top:8px}.layout{grid-template-columns:minmax(0,1fr) clamp(220px,28vw,290px)}
@media(max-width:720px){.layout{grid-template-columns:1fr}.mapbox{height:60vh;height:60dvh}}
</style>''')
edit(page,'01 / ФИЗИЧЕСКАЯ КАРТА','02 / ЗАПАДНЫЙ РАЙОН')
edit(page,'Атлас местности</h1><p class="small">Рельеф и вода из регионального генератора A03. Лист строится при перемещении.</p>',
 '''Западный район</h1><p class="small">AGP1 · сверенная карта местности.</p>
<p id="west-status" class="small" role="status">Нет сверенной связи с AGP1.</p><button id="west-player" disabled>К позиции игрока</button> <button id="west-fit" disabled>Весь подход</button>
<p><label><input id="west-layer" type="checkbox" checked> Район и путь к пруду</label></p>
<p class="small">Оранжевый пунктир: оси 13 улиц, не всё видно на местности. Бирюзовая линия: сухой подход. Светлые квадраты: сверенное покрытие, не гарантия прохода.</p>''')
edit(page,'Природная поверхность. Город, транспорт, исторические эпохи и позиция игрока не подключены.',
 '''За светлыми квадратами показана только природная карта A03, не границы играбельного мира. Дома, интерьер и история не нанесены.''')
# Preserve all original pins and source scripts. Only the single UI hook changes among old files.
added=[p for p in (h/"player").rglob("*") if p.is_file() and p.relative_to(h).as_posix() not in pins]
need(len(added)==10,"Unexpected new map asset count")
for p in [app]+added:
    pins[p.relative_to(h).as_posix()]=sha(p.read_bytes())
launch.write_text(text[:mat.start()]+"PINS="+repr(dict(sorted(pins.items())))+text[mat.end():])
print(h)

