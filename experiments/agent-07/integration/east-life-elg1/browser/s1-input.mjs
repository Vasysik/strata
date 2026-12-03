function inputState(){
 const allowed=k=>typeof k==="string"&&/^(Key[A-Z]|Arrow(Up|Down|Left|Right))$/.test(k)&&!["KeyM","KeyN","KeyE","KeyQ","KeyC","KeyF"].includes(k);
 const defaults=["KeyW","KeyA","KeyS","KeyD"];
 let keys=defaults.slice(),held=new Set(),touch=new Map(),enabled=false,yaw=0,pitch=0,jump=false,dx=0,dy=0;
 function clear(){held.clear();touch.clear();jump=false;dx=0;dy=0;enabled=false;}
 function enable(){clear();enabled=true;}
 function remap(v){if(!Array.isArray(v)||v.length!==4||new Set(v).size!==4||!v.every(allowed))throw Error("Invalid movement remap");keys=v.slice();clear();}
 function down(code){if(!enabled)return;if(code==="Space"&&!held.has(code))jump=true;held.add(code);}
 function up(code){held.delete(code);}
 function pointer(id,action){if(enabled&&Number.isInteger(id)&&["forward","left","back","right","sprint","crouch","climbUp","climbDown","jump"].includes(action)&&touch.size<16){if(action==="jump"&&!touch.has(id))jump=true;touch.set(id,action);}}
 function release(id){touch.delete(id);}
 function look(x,y){if(enabled&&Number.isFinite(x)&&Number.isFinite(y)){dx+=Math.max(-500,Math.min(500,x));dy+=Math.max(-500,Math.min(500,y));}}
 function sample(ns){
  if(!enabled)return {ns:0,x:0,z:0,climb:0,flags:0,yaw,pitch};
  yaw=((yaw+dx*.0028+Math.PI)%(Math.PI*2)+Math.PI*2)%(Math.PI*2)-Math.PI;pitch=Math.max(-Math.PI*.49,Math.min(Math.PI*.49,pitch-dy*.0028));dx=dy=0;
  const actions=new Set(touch.values()), active=(key,a)=>held.has(key)||actions.has(a);
  const forward=Number(active(keys[0],"forward"))-Number(active(keys[2],"back")),right=Number(active(keys[3],"right"))-Number(active(keys[1],"left"));
  const scale=Math.max(1,Math.hypot(forward,right));
  // Local camera yaw zero faces north (-Z), C1 x east/z south.
  const x=(Math.sin(yaw)*forward+Math.cos(yaw)*right)/scale,z=(-Math.cos(yaw)*forward+Math.sin(yaw)*right)/scale;
  const climb=Number(active("KeyE","climbUp"))-Number(active("KeyQ","climbDown"));
  const flags=Number(active("ShiftLeft","sprint")||held.has("ShiftRight"))|(Number(active("KeyC","crouch"))<<1)|(Number(jump)<<2)|8;jump=false;
  return {ns:Number.isFinite(ns)?Math.min(250000000,Math.max(0,Math.round(ns))):0,x,z,climb,flags,yaw,pitch};
 }
 function orient(y,p){if(!Number.isFinite(y)||!Number.isFinite(p)||Math.abs(y)>Math.PI||Math.abs(p)>Math.PI/2)throw Error("Invalid initial camera");yaw=y;pitch=p;dx=dy=0;}
 return {clear,enable,remap,down,up,pointer,release,look,sample,orient,get enabled(){return enabled;}};
}
export {inputState};
