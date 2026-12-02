"""Transactional streaming responsiveness patch against exact admitted A10 runtime."""
from pathlib import Path

def patch_streaming(site):
    site=Path(site)
    p=site/'district-stream.mjs'
    s=p.read_text()
    def replace(old,new):
        nonlocal s
        assert s.count(old)==1,old
        s=s.replace(old,new)
    replace("maxPrepareMs=0,proofs=[];","maxPrepareMs=0,proofs=[],commitCount=0,discardedProofs=0,staleBuilds=0,phaseMax={},phaseSamples={};")
    replace("const mark=p=>{phase=p;phaseAt=performance.now();};","""const mark=p=>{
  const now=performance.now(),elapsed=now-phaseAt;
  if(phase!=='idle'&&phase!=='initial'&&phase!=='failed'){
   phaseMax[phase]=Math.max(phaseMax[phase]??0,elapsed);
   phaseSamples[phase]=(phaseSamples[phase]??0)+1;
  }
  phase=p;phaseAt=now;
 };""")
    replace("proofs.push({generation:w.revision","commitCount++;if(proofs.length===4096){proofs.shift();discardedProofs++;}proofs.push({generation:w.revision")
    replace(";need(proofs.length<=4096,'Evidence budget');",";")
    replace("renderer.pause(!playing||busy||!!error);","renderer.pause(!playing||!!error);")
    replace("   if(next.key===active.key)return;\n   busy=true;renderer.pause(true);mark('gpu-prepare');","""   if(next.key===active.key)return;
   // The old physical window remains active during fetch. Never stage a
   // target whose required closure no longer covers the actual player.
   const actual=sim.snapshot();
   need(actual.pose,'Missing physical pose after fetch');
   if(source.windowKey(actual.pose.feet,active)!==next.key){staleBuilds++;return;}
   // Suspend physical ticks, not the old verified drawable scene.
   busy=true;mark('gpu-prepare');""")
    replace("   sim.prepareDistrict(next.physics,catalog);physicsPrepared=true;","   mark('physics-prepare');sim.prepareDistrict(next.physics,catalog);physicsPrepared=true;")
    replace("if(playing&&!error&&!closed)renderer.pause(false);","if(error||closed)renderer.pause(true);")
    replace("maxPrepareMs,busy,error,commits:proofs.length,physical:","maxPrepareMs,busy,error,commits:commitCount,discardedProofs,staleBuilds,phaseMax:{...phaseMax},phaseSamples:{...phaseSamples},physical:")
    replace("commits:proofs.length,proofs:structuredClone(proofs)","commits:commitCount,discardedProofs,staleBuilds,proofs:structuredClone(proofs)")
    p.write_text(s)
    p=site/'city-runtime.mjs'
    s=p.read_text()
    replace("need(!paused,'Controller paused');stream.check();if(stream.blocked())return null;\n    lastInput={yaw:yawCd(sample.yaw),pitch:pitchCd(sample.pitch)};","""need(!paused,'Controller paused');stream.check();
    lastInput={yaw:yawCd(sample.yaw),pitch:pitchCd(sample.pitch)};
    if(stream.blocked())return null;""")
    p.write_text(s)
    p=site/'s1-app.mjs'
    s=p.read_text()
    replace("if(!snapshot){requestAnimationFrame(frame);return;}","if(!snapshot){runtime.draw({snapshot:null,yaw:sample.yaw,pitch:sample.pitch,fov:settings.fov,reducedMotion:settings.reduced});$('objective').textContent='Подгрузка района · можно осматриваться';requestAnimationFrame(frame);return;}")
    p.write_text(s)
