import {inputState} from './s1-input.mjs';
function tests(make){
 let n=0;const ok=v=>{if(!v)throw Error("input assertion "+n);n++};const i=make();
 i.down("KeyW");ok(i.sample(1).flags===0);i.enable();i.down("KeyW");let a=i.sample(300000000);ok(a.z===-1&&a.x===0&&a.ns===250000000&&a.flags===8);
 i.down("KeyD");a=i.sample(1);ok(Math.abs(Math.hypot(a.x,a.z)-1)<1e-12);i.down("Space");ok((i.sample(1).flags&4)===4);i.down("Space");ok((i.sample(1).flags&4)===0);i.up("Space");i.down("Space");ok((i.sample(1).flags&4)===4);
 i.pointer(1,"climbUp");ok(i.sample(1).climb===1);i.release(1);ok(i.sample(1).climb===0);i.look(200,20);i.clear();ok(i.sample(1).flags===0);i.enable();a=i.sample(1);ok(a.x===0&&a.z===0&&a.yaw===0&&a.pitch===0);
 i.remap(["ArrowUp","ArrowLeft","ArrowDown","ArrowRight"]);i.enable();i.down("ArrowUp");ok(i.sample(1).z===-1);
 i.look(Math.PI/2/.0028,0);a=i.sample(1);ok(a.x>.9&&Math.abs(a.z)<.2); // dx clamp 500 = 1.4 rad
 i.clear();i.enable();i.pointer(2,"right");ok(Math.hypot(i.sample(1).x,i.sample(1).z)>.9);i.release(2);ok(i.sample(1).x===0);
 return n;
}
console.log('PASS '+tests(inputState)+' assertions');
