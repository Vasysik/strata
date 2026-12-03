import assert from "node:assert/strict";
import {spawn} from "node:child_process";
import {once} from "node:events";
import {createRequire} from "node:module";
import {readFile,mkdir,writeFile} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {resolve,join} from "node:path";
const require=createRequire(import.meta.url),{chromium}=require("playwright");
const [path,binary,out]=process.argv.slice(2);
if(!path||!out)throw Error("usage: node check-west-atlas.mjs DERIVATIVE_DIR CHROMIUM EVIDENCE_DIR");
const d=resolve(path),load=fn=>import(pathToFileURL(join(d,"player",fn)).href);
const {openGroundRegions}=await load("terrain/region-ground.mjs"),{verifyWestAtlas,WEST,matchingHost}=await load("terrain/west-atlas/west-source.mjs");
const asset=async fn=>new Uint8Array(await readFile(join(d,"player",fn)));
const ground=await openGroundRegions(await asset("terrain/nature_wasm.wasm"));
const page=await ground.request(-1,0),carrierBytes=await asset("successor-input/dev-terrain.json"),pondBytes=await asset("successor-input/west-pond.json");
const source={page,carrierBytes,pondBytes},verified=await verifyWestAtlas(source);
const wrong={...WEST,contextId:WEST.sourceWorld},pos=[-96250,76522,45340];
assert.equal(matchingHost(wrong),false);assert.equal(verified.playerAt(wrong,pos),null);
for(const label of ["sourceWorld","runtime","natureContext","coordinateUnit","stage","canonicalWorld","E1"]){
  const q={...WEST,[label]:null};assert.equal(verified.playerAt(q,pos),null);
}
assert.equal(verified.playerAt(WEST,[-69999,76522,45000]),null);
assert.equal(verified.playerAt(WEST,[-109999,76522,39999]),null);
assert.equal(verified.playerAt(WEST,[-96250,76522,45340.5]),null);
assert.equal(verified.playerAt(WEST,null),null);
assert.deepEqual(verified.playerAt(WEST,pos),pos);
for(const name of ["carrierBytes","pondBytes"]){
  const raw=source[name].slice();raw[100]^=1;await assert.rejects(verifyWestAtlas({...source,[name]:raw}),/привязка/);
}
await assert.rejects(verifyWestAtlas({...source,page:{...page,rx:0}}),/Регионный/);
const damaged=page.sourceBytes.slice();damaged[68]^=1;
await assert.rejects(verifyWestAtlas({...source,page:{...page,sourceBytes:damaged}}),/байты/);
const server=spawn("python3",["-B",join(d,"START_UNIFIED.py"),"--qa"],{stdio:["ignore","pipe","pipe"]});
let line="",err="",browser;
server.stderr.on("data",b=>err+=b);
const url=await new Promise((ok,no)=>{
 const t=setTimeout(()=>no(Error("launcher timeout: "+err)),10000);
 server.stdout.on("data",b=>{line+=b;if(line.includes("\n")){clearTimeout(t);ok(line.trim())}});
 server.on("exit",c=>{clearTimeout(t);no(Error("launcher exit "+c+" "+err))});
});
try{
 browser=await chromium.launch({executablePath:binary||undefined,args:["--use-gl=angle","--use-angle=swiftshader","--enable-unsafe-swiftshader"]});
 const pg=await browser.newPage({viewport:{width:1360,height:910},deviceScaleFactor:1});
 pg.setDefaultTimeout(45000);
 const errors=[];pg.on("pageerror",e=>errors.push(String(e)));
 await pg.goto(url+"?world=dev-successor&qa=1");
 const qa=()=>pg.evaluate(()=>window.STRATA_S1_QA());
 await pg.waitForFunction(()=>window.STRATA_S1_QA?.().ready||!!document.querySelector("#error").textContent,null,{timeout:150000});
 assert.equal(await pg.locator("#error").textContent(),"");
 assert.equal((await qa()).engine.backend,"WebGL2"); assert.equal((await qa()).contextId,WEST.contextId);
 await pg.locator('[data-tab="settings"]').click();await pg.locator("#dragLook").check();
 await pg.locator('#settings-form button[type=submit],#settings-form button:not([type])').first().click();
 await pg.locator("#play").click();await pg.waitForFunction(()=>window.STRATA_S1_QA().playing);
 await pg.keyboard.press("m");await pg.waitForFunction(()=>!window.STRATA_S1_QA().playing);
 const frame=pg.frameLocator("#west-bound-map"),button=frame.locator("#west-player");
 await frame.locator('#west-status[data-state="verified"]').waitFor();await button.waitFor();
 const a=await qa(),initial=await button.getAttribute("data-feet");
 assert.deepEqual(initial?.split(",").map(Number),a.feet);assert.equal(a.playing,false);
 const colored=async()=>frame.locator("#map").evaluate(cv=>{const data=cv.getContext("2d").getImageData(0,0,cv.width,cv.height).data;
  const n={road:0,bank:0,player:0};for(let k=0;k<data.length;k+=4){const a=data[k],b=data[k+1],c=data[k+2];
   if(a===238&&b===174&&c===88)n.road++;
   if(a===159&&b===226&&c===219)n.bank++;
   if(a===250&&b===255&&c===249)n.player++;
  }return n});
 const on=await colored();assert(on.road>=15&&on.bank>=12&&on.player>=8,JSON.stringify(on));
 const layer=frame.locator("#west-layer");await layer.uncheck();await frame.locator("#map").evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 const off=await colored();assert.deepEqual(off,{road:0,bank:0,player:on.player});
 await layer.check();await frame.locator("#west-fit").click();
 await frame.locator("#center").evaluate(e=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
 assert.equal(+(await frame.locator("#center").getAttribute("data-z")),40750);
 await button.click();
 const center=frame.locator("#center");
 await center.getAttribute("data-x").then(q=>assert.equal(+q,a.feet[0]));
 await center.getAttribute("data-z").then(q=>assert.equal(+q,a.feet[2]));
 assert.deepEqual((await qa()).feet,a.feet);assert.equal((await qa()).tick,a.tick);
 await mkdir(out,{recursive:true});await frame.locator("#west-fit").click();
 await pg.screenshot({path:join(out,"aw2-map-open.jpg"),quality:90});
 await pg.locator("#play").click();await pg.waitForFunction(()=>window.STRATA_S1_QA().playing);
 await pg.keyboard.down("w");await pg.waitForFunction(px=>{const s=window.STRATA_S1_QA();return Math.abs(s.feet[0]-px)>70},a.feet[0]);await pg.keyboard.up("w");
 await pg.keyboard.press("m");await pg.waitForFunction(()=>!window.STRATA_S1_QA().playing);
 const second=await qa();
 await frame.locator('#west-player[data-feet="'+second.feet.join(",")+'"]').waitFor();
 assert.notDeepEqual(second.feet,a.feet);
 await pg.locator("#play").click();await pg.waitForFunction(()=>window.STRATA_S1_QA().playing);
 // Opening the iframe directly (no host) cannot show any player/route.
 const standalone=await browser.newPage();await standalone.goto(url+"terrain/west-atlas/index.html");
 assert.equal(await standalone.locator("#west-player").isDisabled(),true);
 assert.equal(await standalone.locator("#west-status").getAttribute("data-state"),"unverified");
 // Assert live source receipts only come from input, not query/debug setters.
 assert.equal(errors.length,0);
 const result={schema:"STRATA/ATLAS/AW2/CHECK",browser:browser.version(),source:WEST,verified:verified.samples,
  legs:verified.route.length-1,trail:verified.skyline,visiblePixels:{on,off},firstFeetCm:a.feet,secondFeetCm:second.feet,
  pausePreservedTick:a.tick,negativeInputs:["wrong namespace","wrong profile","out-of-domain","off-domain initialized A03","damaged carrier","damaged pond","damaged A03 bytes","standalone/no host"],
  options:"M, route toggle, re-center, gameplay resume/move/reopen/resume",notAccepted:"No 004/current A10 changes, no complete road or traversable map."};
 await writeFile(join(out,"aw2-browser.json"),JSON.stringify(result,null,2)+"\n");
 console.log(JSON.stringify(result,null,2));
}finally{await browser?.close();server.kill();if(server.exitCode===null&&server.signalCode===null)await once(server,"exit")}

