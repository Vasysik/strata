// Entry for the exact local AGP1 derivative. Main/frozen 004 are never wired here.
import { WEST, HOST_FIELDS, MESSAGE, matchingHost } from "./west-source.mjs";
const local=()=>location.protocol==="http:"&&["127.0.0.1","localhost"].includes(location.hostname);
export function createWestMapHost(scene,runtime){
  const source={...scene,runtime,natureContext:WEST.natureContext,coordinateUnit:WEST.coordinateUnit};
  const id=Object.fromEntries(HOST_FIELDS.map(k=>[k,source[k]]));
  if(!local()||!matchingHost(id))return ()=>false;
  let frame=null,host=null,feet=null,idSeq=0;
  function send(){if(frame?.contentWindow)frame.contentWindow.postMessage({schema:MESSAGE,source:id,feet,idSeq},location.origin)}
  return function showMap(raw){
    const nextHost=document.getElementById("tab-atlas");if(!nextHost)return false;
    feet=Array.isArray(raw)&&raw.length===3&&raw.every(Number.isSafeInteger)?raw.slice():null;idSeq++;
    if(!frame||host!==nextHost){
      host=nextHost;frame=document.createElement("iframe");frame.id="west-bound-map";
      frame.title="Сверенная карта западного района STRATA";
      frame.style.cssText="display:block;width:100%;height:min(67vh,680px);border:1px solid #6f7a6a;background:#26332e";
      const style=document.createElement("style");
      style.textContent=`
        #menu:has(#tab-atlas:not([hidden]) #west-bound-map) {padding:12px}
        #menu:has(#tab-atlas:not([hidden]) #west-bound-map) > :is(h1,p.sub,p:not([id]),#status) {display:none}
        #menu:has(#tab-atlas:not([hidden]) #west-bound-map) > nav {margin:8px 0}
        #tab-atlas:has(#west-bound-map) > h2 {margin:6px 0}
      `;
      host.append(style);
      frame.addEventListener("load",send);
      window.addEventListener("message",e=>{if(e.origin===location.origin&&e.source===frame?.contentWindow&&e.data?.schema===MESSAGE&&e.data?.request==="ready")send()});
      frame.src=new URL("./index.html",import.meta.url);host.querySelector("#map-info").after(frame);
      for(const node of Array.from(host.children))if(node!==frame&&!["H2","STYLE"].includes(node.tagName))node.hidden=true;
    }else send();
    return true;
  };
}

