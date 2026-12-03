// Original procedural synthesis; no samples, URLs or third-party assets.
export class Ambience {
 constructor(){this.ctx=null;this.master=null;this.nodes=[];}
 async start(){
  if(!this.ctx){
   const C=globalThis.AudioContext||globalThis.webkitAudioContext;if(!C)throw Error('Web Audio unavailable');
   const c=this.ctx=new C();this.master=c.createGain();this.master.gain.value=0;this.master.connect(c.destination);
   const b=c.createBuffer(1,c.sampleRate*2,c.sampleRate),d=b.getChannelData(0);for(let i=0;i<d.length;i++)d[i]=Math.random()*2-1;
   this.noise=b;
   for(const [kind,freq] of [['wind',160],['rain',2400],['hum',65]]){
    const src=kind==='hum'?c.createOscillator():c.createBufferSource();
    if(kind==='hum'){src.type='sine';src.frequency.value=freq;}else{src.buffer=b;src.loop=true;}
    const filter=c.createBiquadFilter();filter.type=kind==='rain'?'highpass':'lowpass';filter.frequency.value=freq;
    const gain=c.createGain();gain.gain.value=0;const pan=c.createStereoPanner();
    src.connect(filter).connect(gain).connect(pan).connect(this.master);src.start();this.nodes.push({kind,gain,pan});
   }
  }
  await this.ctx.resume();
  if(this.ctx.state!=='running')throw Error('Audio not resumed');
 }
 update(s,paused){
  if(!this.ctx)return;const t=this.ctx.currentTime;this.master.gain.setTargetAtTime(paused?0:s.settings.volume,t,.06);
  const distance=Math.hypot(s.x-10,s.y-2),inside=distance<=1,attenuation=1/(1+distance*distance*.16);
  for(const n of this.nodes){const value=n.kind==='wind'?(inside?.025:.12):n.kind==='rain'?(inside?.018:.075):.18*attenuation;n.gain.gain.setTargetAtTime(value,t,.12);n.pan.pan.setTargetAtTime(n.kind==='hum'?Math.max(-1,Math.min(1,(10-s.x)/6)):0,t,.1);}
 }
 // Legacy preview: exterior-only atmospheric layer. No fabricated industrial source.
 updateExterior(settings,paused){
  if(!this.ctx)return;const t=this.ctx.currentTime;
  this.master.gain.setTargetAtTime(paused?0:settings.volume,t,.06);
  for(const n of this.nodes){n.gain.gain.setTargetAtTime(n.kind==='wind'?.12:n.kind==='rain'?.075:0,t,.12);n.pan.pan.setTargetAtTime(0,t,.1);}
 }
 // A06 supplies acoustic gains from the real room/material/environment adapter.
 updateS1(settings,paused,acoustic){
  if(!this.ctx)return;const t=this.ctx.currentTime;
  const valid=acoustic&&['wind','rain','hum'].every(k=>Number.isFinite(acoustic[k])&&acoustic[k]>=0&&acoustic[k]<=1)&&Number.isFinite(acoustic.pan)&&Math.abs(acoustic.pan)<=1;
  this.master.gain.setTargetAtTime(paused||!valid?0:settings.volume,t,.06);
  for(const n of this.nodes){const value=valid?acoustic[n.kind]*.18:0;n.gain.gain.setTargetAtTime(value,t,.12);n.pan.pan.setTargetAtTime(valid&&n.kind==='hum'?acoustic.pan:0,t,.1);}
 }
 // Procedural step uses A06's reviewed material/room hints, not a measured recording.
 stepProfile(p){
  if(!this.ctx||this.ctx.state!=='running'||!p||!Number.isFinite(p.stepHz)||p.stepHz<80||p.stepHz>8000||!Number.isFinite(p.stepDecayMs)||p.stepDecayMs<20||p.stepDecayMs>500)return;
  const c=this.ctx,t=c.currentTime,src=c.createBufferSource(),f=c.createBiquadFilter(),g=c.createGain(),decay=p.stepDecayMs/1000;
  src.buffer=this.noise;f.type='bandpass';f.frequency.value=p.stepHz;f.Q.value=1.5;g.gain.setValueAtTime(.17,t);g.gain.exponentialRampToValueAtTime(.001,t+decay);src.connect(f).connect(g).connect(this.master);
  // Two bounded, quiet synthetic room reflections; RT60 is a tuning hint.
  const echoes=[];
  if(Number.isFinite(p.rt60Ms)&&p.rt60Ms>=150&&p.rt60Ms<=3000){for(const [factor,gain] of [[.06,.12],[.12,.06]]){const delay=c.createDelay(.5),wet=c.createGain();delay.delayTime.value=p.rt60Ms/1000*factor;wet.gain.value=gain;g.connect(delay).connect(wet).connect(this.master);echoes.push([delay,wet]);}}
  src.start(t,0,decay+.01);src.onended=()=>{src.disconnect();f.disconnect();setTimeout(()=>{g.disconnect();for(const [delay,wet] of echoes){delay.disconnect();wet.disconnect();}},500);};
 }
 step(material){
  if(!this.ctx||this.ctx.state!=='running')return;const c=this.ctx,t=c.currentTime,src=c.createBufferSource(),f=c.createBiquadFilter(),g=c.createGain();src.buffer=this.noise;f.type='bandpass';f.frequency.value=({metal:1800,gravel:900,concrete:350})[material]||350;f.Q.value=material==='metal'?4:1;g.gain.setValueAtTime(.2,t);g.gain.exponentialRampToValueAtTime(.001,t+.13);src.connect(f).connect(g).connect(this.master);src.start(t,0,.15);src.onended=()=>{src.disconnect();f.disconnect();g.disconnect();};
 }
}
