import assert from "node:assert/strict";
import {createHash} from "node:crypto";
import {readFile,mkdir,writeFile} from "node:fs/promises";
import {fileURLToPath} from "node:url";
import {join} from "node:path";
import {createServer} from "node:http";
import {createRequire} from "node:module";
import {openGroundRegions,verifyGroundSeam,REGION_CM as R} from "../region-ground.mjs";
import {visible,camera,zoomAt,worldAt,MIN_RX,MAX_RX,groundAt,vectorWater,STEP} from "./atlas-data.mjs";
const {chromium}=createRequire(import.meta.url)("playwright");
const [wasmPath,browserPath,outputDir]=process.argv.slice(2);
if(!wasmPath)throw Error("usage: node check-atlas.mjs A03_WASM [chromium binary] [evidence dir]");
const here=fileURLToPath(new URL(".",import.meta.url));
const code=new Uint8Array(await readFile(wasmPath)),hash=b=>createHash("sha256").update(b).digest("hex");
const src=await openGroundRegions(code),pages=new Map();
async function ref(x,z){const k=[x,z].join();if(!pages.has(k))pages.set(k,await src.request(x,z));return pages.get(k)}
// Independent oracle: walk the actual mesh indices and evaluate its triangle plane using signed cross products.
function oracle(p,x,z){
  const u=x-p.rx*R,v=z-p.rz*R,face=(Math.floor(v/STEP)*40+Math.floor(u/STEP))*6,ps=p.localPositionsCm;
  const cross=(a,b,c,d)=>a*d-b*c;
  for(let k=face;k<face+6;k+=3){
    const t=[...p.triangles.subarray(k,k+3)],vec=t.map(i=>[ps[i*3],ps[i*3+1],ps[i*3+2]]),[a,b,c]=vec;
    let den=cross(b[0]-a[0],b[2]-a[2],c[0]-a[0],c[2]-a[2]);
    let wb=cross(u-a[0],v-a[2],c[0]-a[0],c[2]-a[2]),wc=cross(b[0]-a[0],b[2]-a[2],u-a[0],v-a[2]),wa=den-wb-wc;
    if(den<0){den=-den;wa=-wa;wb=-wb;wc=-wc}if(Math.min(wa,wb,wc)<0)continue;
    return Math.floor((wa*a[1]+wb*b[1]+wc*c[1])/den);
  }
  throw Error("point outside actual triangles");
}
const initial=await ref(3,4),other=await ref(4,4);
assert.equal(verifyGroundSeam(initial,other),41);
let sampled=0;
for(const p of [initial,other])for(let z=0;z<40;z++)for(let x=0;x<40;x++){
  for(const [a,b] of [[11,32],[7701,4803],[5001,4999]]){
    const u=x*STEP+a,v=z*STEP+b;assert.equal(groundAt(p.sourceBytes,u,v).heightCm,oracle(p,p.rx*R+u,p.rz*R+v));sampled++;
  }
}
assert.throws(()=>groundAt(initial.sourceBytes,-1,0));assert.throws(()=>groundAt(initial.sourceBytes,R,0));
for(const side of [MIN_RX,MAX_RX]){
  const c=camera({x:(side+.5)*R,z:(side+.5)*R,s:R*3/800},800,700);
  const a=visible(c,800,700,11000);assert(a.length>0&&a.length<=25);
  assert(a.every(p=>p.every(q=>q>=MIN_RX&&q<=MAX_RX)));
}
const cameraA={x:-8020,z:138817,s:545},wa=worldAt(cameraA,830,661,150,334);
const zb=zoomAt(cameraA,830,661,.8,150,334);
assert(worldAt(zb,830,661,150,334).every((n,i)=>Math.abs(n-wa[i])<1e-6));
const edgeRead=vectorWater(other),edgeOriginal=JSON.parse(new TextDecoder().decode(other.waterBytes));
assert.equal(edgeRead.edges.length,edgeOriginal.channel_edges.length);
assert.equal(edgeRead.faces.length,edgeOriginal.triangles.length);
const routes=new Map();
for(const name of ["atlas-data.mjs","atlas-worker.mjs","atlas-view.mjs","index.html"])
  routes.set("/atlas/"+name,[name.endsWith("html")?"text/html":"text/javascript",await readFile(join(here,name))]);
for(const name of ["region-ground.mjs","nature-regions.mjs"])routes.set("/"+name,["text/javascript",await readFile(join(here,"..",name))]);
routes.set("/nature_wasm.wasm",["application/wasm",code]);routes.set("/favicon.ico",["image/x-icon",Buffer.alloc(0)]);
const server=createServer((req,res)=>{const entry=routes.get(new URL(req.url,"http://127.0.0.1").pathname);
  res.writeHead(entry?200:404,{"Content-Type":entry?.[0]??"text/plain"});res.end(entry?.[1]??"not found")});
await new Promise(r=>server.listen(0,"127.0.0.1",r));
let browser;const report={scope:"Optional physical atlas; no game, player position, urban, transport or history overlay.",
  upstream:"cd0bf486c9d346fceda852c93ef284760960cb92",wasm:hash(code),sampledHeightComparisons:sampled,seamRecords:41};
try{
  browser=await chromium.launch({executablePath:browserPath||undefined,headless:true,args:["--disable-dev-shm-usage"]});
  report.browser=browser.version();const url="http://127.0.0.1:"+server.address().port+"/atlas/index.html";
  const pg=await browser.newPage({viewport:{width:1150,height:770},deviceScaleFactor:1});
  pg.setDefaultTimeout(45000);const errors=[];pg.on("pageerror",e=>errors.push(String(e)));
  const idle=async p=>{await p.waitForFunction(()=>document.querySelector("#status")?.dataset.ready==="true",{},{timeout:45000})};
  const cameraOf=p=>p.locator("#center").evaluate(e=>({x:+e.dataset.x,z:+e.dataset.z,s:+e.dataset.scale}));
  const gotoRegion=async(p,x,z)=>{await p.locator("#rx").fill(String(x));await p.locator("#rz").fill(String(z));
    await p.locator("#locate button").click();
    await p.waitForFunction(([x,z])=>Math.abs(+document.querySelector("#center").dataset.x-(x+.5)*400000)<1&&
      Math.abs(+document.querySelector("#center").dataset.z-(z+.5)*400000)<1,[x,z]);await idle(p)};
  const readClick=async(p,px,py)=>{
    const box=await p.locator("#map").boundingBox();await p.mouse.click(box.x+px,box.y+py);
    const expected=worldAt(await cameraOf(p),box.width,box.height,px,py).map(Math.round);
    await p.waitForFunction(([x,z])=>{const d=document.querySelector("#reading").dataset;
      return +d.x===x&&+d.z===z&&d.heightCm!==undefined},expected);
    const s=await p.locator("#reading").evaluate(e=>({...e.dataset,label:e.value}));
    const source=await ref(+s.rx,+s.rz);assert.equal(s.nature,source.natureSha256);assert.equal(s.hydro,source.waterSha256);
    assert.deepEqual([+s.x,+s.z],expected);assert.equal(+s.heightCm,oracle(source,...expected));
    const w=JSON.parse(new TextDecoder().decode(source.waterBytes));assert.equal(+s.faces,w.triangles.length);assert.equal(+s.edges,w.channel_edges.length);
    return {pointCm:expected,region:[+s.rx,+s.rz],heightCm:+s.heightCm,source:s.nature,water:s.hydro,waterFaces:+s.faces,channels:+s.edges};
  };
  await pg.goto(url);await gotoRegion(pg,3,4);
  const box=await pg.locator("#map").boundingBox(),px=Math.floor(box.width/2),py=Math.floor(box.height/2);
  report.west=await readClick(pg,px+17,py-10);
  // Real pointer drag from west to east, not a camera/test setter.
  const before=await cameraOf(pg),distance=Math.round(box.width*.61);
  const startX=Math.round(box.x+box.width*.84),startZ=Math.round(box.y+box.height*.52);
  await pg.mouse.move(startX,startZ);await pg.mouse.down();await pg.mouse.move(startX-distance,startZ,{steps:5});await pg.mouse.up();
  await pg.waitForFunction(x=>+document.querySelector("#center").dataset.x>x,before.x+199999);
  await idle(pg);const after=await cameraOf(pg);
  assert(Math.abs(after.x-before.x-distance*before.s)<1);report.dragCm=after.x-before.x;
  report.east=await readClick(pg,px+15,py+10);assert.deepEqual(report.west.region,[3,4]);assert.deepEqual(report.east.region,[4,4]);
  const ax=px-90,ay=py+53,beforeWheel=worldAt(after,box.width,box.height,ax,ay);
  await pg.mouse.move(box.x+ax,box.y+ay);await pg.mouse.wheel(0,-120);
  await pg.waitForFunction(s=>+document.querySelector("#center").dataset.scale<s,after.s);
  const afterWheel=await cameraOf(pg),fixed=worldAt(afterWheel,box.width,box.height,ax,ay);
  assert(Math.max(...fixed.map((t,i)=>Math.abs(t-beforeWheel[i])))<1);
  await idle(pg);report.wheelAnchorErrorCm=Math.max(...fixed.map((t,i)=>Math.abs(t-beforeWheel[i])));
  // Use native DOM input events and visible paint: hydro-colored pixels must be present only with water enabled.
  const paint=()=>{const cv=document.querySelector("#map"),g=cv.getContext("2d").getImageData(0,0,cv.width,cv.height).data;
    let water=0;for(let i=0;i<g.length;i+=4)if(g[i]===55&&g[i+1]===119&&g[i+2]===137)water++;
    return water};
  // Compare actual visible shoreline placement, not merely its total pixel count.
  const sourceLeaf=await ref(4,4),oo=sourceLeaf.originCm,wgeom=JSON.parse(new TextDecoder().decode(sourceLeaf.waterBytes));
  const vp=wgeom.vertices_rational_cm.map(([u,v,d])=>[
    Number(BigInt(u)-BigInt(d)*oo[0])/d+Number(oo[0]),Number(BigInt(v)-BigInt(d)*oo[1])/d+Number(oo[1])]);
  const points=[];
  for(const [a,b,c] of wgeom.triangles){const tri=[vp[a],vp[b],vp[c]];
    const C=tri[0].map((_,i)=>(tri[0][i]+tri[1][i]+tri[2][i])/3);
    const dist=(P,Q)=>Math.abs((Q[0]-P[0])*(P[1]-C[1])-(P[0]-C[0])*(Q[1]-P[1]))/Math.hypot(Q[0]-P[0],Q[1]-P[1]);
    if(Math.min(...tri.map((a,i)=>dist(a,tri[(i+1)%3])))<afterWheel.s*2.5)continue;
    const x=Math.floor((C[0]-afterWheel.x)/afterWheel.s+box.width/2),y=Math.floor((C[1]-afterWheel.z)/afterWheel.s+box.height/2);
    if(x>1&&x<box.width-1&&y>1&&y<box.height-1)points.push([x,y]);
  }
  const exact=await pg.evaluate(points=>{const cv=document.querySelector("#map"),ctx=cv.getContext("2d");return points.filter(([x,y])=>{
    const pix=ctx.getImageData(x,y,1,1).data;return pix[0]===55&&pix[1]===119&&pix[2]===137}).length},points);
  assert(points.length>=12&&exact>=points.length*.95,JSON.stringify({exact,probes:points.length}));
  report.sourceShorelinePixelTests={exact,probes:points.length};
  const on=await pg.evaluate(paint);assert(on>100);
  await pg.locator("#hydro").uncheck();await pg.waitForFunction(()=>!document.querySelector("#hydro").checked);
  await pg.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  assert.equal(await pg.evaluate(paint),0);
  await pg.locator("#hydro").check();await pg.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
  assert.equal(await pg.evaluate(paint),on);report.actualStandingWaterPixels=on;
  if(outputDir)await mkdir(outputDir,{recursive:true});
  // Fresh page and a different request order, same precise click and both receipts on return.
  const second=await browser.newPage({viewport:{width:1150,height:770}});second.setDefaultTimeout(45000);
  await second.goto(url);await gotoRegion(second,4,4);await gotoRegion(second,3,4);
  assert.deepEqual(await readClick(second,px+17,py-10),report.west);report.reverseOrder=true;
  const c=await cameraOf(second);await second.locator("#rx").fill(String(MAX_RX+1));await second.locator("#locate button").click();
  assert.equal(await second.locator("#rx").evaluate(e=>e.validity.rangeOverflow),true);assert.deepEqual(await cameraOf(second),c);
  await second.locator("#plus").click();await second.waitForFunction(s=>+document.querySelector("#center").dataset.scale<s,c.s);
  await second.locator("#minus").click();await idle(second);
  // Mobile, opened at explicit DEV centimetres for the game-map handoff. No test hooks.
  const mobile=await browser.newPage({viewport:{width:390,height:720},deviceScaleFactor:1});
  await mobile.goto(url+"?x_cm=1599000&z_cm=1810000");await idle(mobile);
  const mobileCam=await cameraOf(mobile);assert.equal(mobileCam.x,1599000);assert.equal(mobileCam.z,1810000);
  assert(await mobile.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
  const mobileBox=await mobile.locator("#map").boundingBox();report.mobile=await readClick(mobile,Math.floor(mobileBox.width/2),Math.floor(mobileBox.height/2));
  await mobile.close();await second.close();
  // Failed producer must not paint or declare a fallback region.
  const bad=await browser.newPage({viewport:{width:390,height:720}});
  const badCode=code.slice();badCode[badCode.length-1]^=1;routes.set("/nature_wasm.wasm",["application/wasm",badCode]);
  await bad.goto(url);await bad.waitForFunction(()=>document.querySelector("#status")?.textContent.includes("unadmitted A03 WASM"));
  assert.equal(await bad.locator("#status").getAttribute("data-cache"),"0");report.rejectedMutatedWasm=true;
  assert.equal(errors.length,0);report.pageErrors=errors;
  if(outputDir){await pg.screenshot({path:join(outputDir,"atlas-regional.jpg"),type:"jpeg",quality:88});
    await writeFile(join(outputDir,"atlas-browser-check.json"),JSON.stringify(report,null,2)+"\n")}
  console.log(JSON.stringify(report,null,2));
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve))}

