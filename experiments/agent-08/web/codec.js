// A01/A09 WASM bridge. The lab can run without this; A10 game mode requires it.
window.loadStrataNetworkCodec=async function(url){
  const response=await fetch(url);
  if(!response.ok)throw Error("canonical codec unavailable: "+response.status);
  const {instance}=await WebAssembly.instantiate(await response.arrayBuffer(),{});
  const w=instance.exports;
  function input(manifest,...parts){
    if(!(manifest instanceof Uint8Array)||manifest.length!==160)throw Error("manifest length");
    const size=160+parts.reduce((n,p)=>n+p.length,0);
    if(size>2048)throw Error("WASM mailbox limit");
    const b=new Uint8Array(w.memory.buffer,w.a08_input_ptr(),size);
    b.set(manifest);let at=160;
    for(const p of parts){b.set(p,at);at+=p.length;}
  }
  function output(n,expected){
    if(n!==expected)throw Error("canonical codec rejected record");
    return new Uint8Array(w.memory.buffer,w.a08_output_ptr(),n).slice();
  }
  const hex=b=>Array.from(b,v=>v.toString(16).padStart(2,"0")).join("");
  return Object.freeze({
    worldId(manifest){input(manifest);return hex(output(w.a08_world_id(),32));},
    encodePose(manifest,author,session,seq,p){
      if(author.length!==32||session.length!==16)throw Error("identity length");
      input(manifest,author,session);
      return output(w.a08_encode_pose(seq,p.tick,...p.feet,p.yaw,p.pitch,...p.velocity,p.stance),141);
    },
    validatePose(manifest,pose){if(pose.length!==141)return false;input(manifest,pose);return w.a08_validate_pose()===1;},
    verifyEvent(manifest,frame){
      if(frame.length<232||frame.length>1512)return null;
      input(manifest,frame);
      const n=w.a08_verify_event(frame.length);
      return n===32?hex(output(n,32)):null;
    }
  });
};
