(()=>{const I=window.INDOOR={phase:"idle",frames:[],gpu:[]};let prev=0;function frame(ts){if(prev&&I.phase.startsWith("e_"))I.frames.push({phase:I.phase,gap:ts-prev});prev=ts;requestAnimationFrame(frame)}requestAnimationFrame(frame);
const gl=WebGL2RenderingContext.prototype,old=gl.readPixels;
gl.readPixels=function(...args){const phase=I.phase,a=performance.now(),b=old.apply(this,args);if(phase.startsWith("e_"))I.gpu.push([a,phase,"readPixels",performance.now()-a,args[2]*args[3]]);return b};})();
