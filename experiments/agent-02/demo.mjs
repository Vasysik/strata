import {createRenderer} from "./renderer.js";
createRenderer(document.getElementById("view"),{fixture:true}).catch(e=>{
    const status=document.getElementById("status");
    status.textContent="Renderer unavailable: "+e.message;
});
