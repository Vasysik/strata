"""Original STRATA ambient score. Deterministic synthesis; no samples or external assets."""
import math, struct, wave, random, array, sys
from pathlib import Path
RATE=24000
BEAT=0.625
BARS=24
N=int(RATE*BEAT*4*BARS)
TAU=2*math.pi

def hz(note):
    return 440*2**((note-69)/12)

def compose(path):
    signal=array.array('f',[0])*N
    def add(start,duration,notes,gain,kind):
        length=int(duration*RATE); offset=int(start*RATE)
        for note in notes:
            f=hz(note); w=TAU*f/RATE
            for i in range(length):
                t=i/RATE
                if kind=='pad':
                    env=min(1,t/1.1,max(0,(duration-t)/1.8))
                    v=math.sin(w*i)+.25*math.sin(2*w*i+.22*math.sin(1.7*t))+.18*math.sin(w*i*1.003)
                elif kind=='bass':
                    env=min(1,t/.025)*math.exp(-t*2.7)*min(1,(duration-t)/.08)
                    v=math.sin(w*i)+.3*math.sin(2*w*i)
                else:
                    env=min(1,t/.012)*math.exp(-t*2.2)*min(1,(duration-t)/.12)
                    v=math.sin(w*i)+.24*math.sin(w*i*2.01)+.08*math.sin(w*i*3.99)
                signal[(offset+i)%N]+=gain*env*v
    chords=[(38,45,53,60),(34,41,50,57),(41,48,55,62),(36,43,51,58),(38,45,53,60),(33,40,48,55)]
    melody=[65,64,60,57,62,60,55,57,65,67,62,60]
    for bar in range(BARS):
        t=bar*4*BEAT; chord=chords[(bar//4)%len(chords)]
        if bar%2==0:
            add(t-.55,8*BEAT+1.1,chord,.026,'pad')
        for beat in (0,1.5,2.5):
            add(t+beat*BEAT,.65,(chord[0]-12,),.105,'bass')
        if bar%2==1:
            note=melody[(bar//2)%len(melody)]
            for delay,g in [(0,.075),(.375,.024),(.75,.010)]:
                add(t+BEAT+delay,1.65,(note,),g,'bell')
        for beat in (0,2):
            start=int((t+beat*BEAT)*RATE)
            for i in range(int(.24*RATE)):
                u=i/RATE
                signal[(start+i)%N]+=.06*math.sin(TAU*(44*u+2.6*(1-math.exp(-u*30))))*math.exp(-u*23)*min(1,u/.008)
    rng=random.Random(3847); low=0.
    for i in range(N):
        low=.997*low+.003*rng.uniform(-1,1)
        signal[i]+=.022*low
    # Short seam crossfade, no click. Do not normalize silence to full volume.
    fade=RATE//20
    for i in range(fade):
        a=i/fade
        signal[i]*=a
        signal[-1-i]*=a
    peak=max(abs(v) for v in signal)
    assert .07<peak<1,peak
    pcm=array.array('h',(round(max(-1,min(1,v))*32767) for v in signal))
    if sys.byteorder!='little':pcm.byteswap()
    with wave.open(str(path),'wb') as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(RATE);w.writeframes(pcm.tobytes())
    print('Original score',N/RATE,'seconds; peak',round(peak,3))

if __name__=='__main__':compose(Path(sys.argv[1]))
