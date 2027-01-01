"""Render the sound mix and sample phone-based facial controls at 30 fps."""
from pathlib import Path
import json
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt, resample
from scipy.ndimage import gaussian_filter1d

ROOT=Path(__file__).resolve().parent
SR=24000
seconds=60
mix=np.zeros(SR*seconds)
speech=np.zeros_like(mix)
rng=np.random.default_rng(495)
def add(at, sound):
    first=round(at*SR)
    mix[first:first+len(sound)]+=sound

def noise(length,low,high):
    raw=rng.standard_normal(round(length*SR))
    x=sosfilt(butter(3,[low,high],fs=SR,btype="band",output="sos"),raw)
    return x/x.std()

def time(d):
    return np.arange(round(d*SR))/SR

phones=json.loads((ROOT/'phones.json').read_text())
times=(np.arange(1800)+.5)/30
jaw=np.zeros_like(times)
roundness=np.zeros_like(times)
seal=np.zeros_like(times)
# Target jaw width and lip rounding. Pitch marks continue the preceding vowel.
targets={
    "a":(.96,0),"o":(.67,.85),"u":(.32,1),"w":(.26,.93),
    "i":(.31,0),"j":(.28,.03),"e":(.54,.07),"\u025b":(.72,.05),
    "\u0264":(.58,.11),"\u0259":(.50,.22),"\u0268":(.29,.08),"\u0265":(.29,.74),
    "m":(0,0),"p":(0,0),"f":(.1,.12),"\u014b":(.28,.14),"n":(.18,.02),
    " ":None,
}
def voice(line, at, speed):
    rate,raw=wavfile.read(ROOT/("master_001.wav" if line==0 else f"heng_{line:03d}.wav"))
    assert rate==SR
    nonzero=np.nonzero(abs(raw.astype(float))>150)[0]
    offset=max(0,nonzero[0]-1800)
    alignment=phones['master_001' if not line else f'heng_{line:03d}']
    assert sum(d for _,d in alignment)*600==len(raw)
    # The vocoder leads the duration lattice by around two 25ms ticks.
    elapsed=-offset-1200
    shape=(0,0)
    for phone,ticks in alignment:
        lo=at+elapsed/(SR*speed)-.025
        elapsed+=ticks*600
        hi=at+elapsed/(SR*speed)-.025
        if phone in '^$,?.':
            shape=(0,0)
        elif phone not in '\u2192\u2197\u2198\u2193':
            shape=targets.get(phone,(.2,.08)) or (.48*shape[0],.55*shape[1])
        idx=(times>=lo)&(times<hi)
        jaw[idx],roundness[idx]=shape
        if phone in "mp":
            seal[(times>=lo-.02)&(times<hi)]=1
    raw=raw[offset:nonzero[-1]+4200]
    x=resample(raw.astype(float),round(len(raw)/speed))
    x*=.104/np.sqrt(np.mean(x*x))
    x=np.tanh(x*1.33)*.83
    start=round(at*SR)
    speech[start:start+len(x)]=x
    for delay,amount in [(0.051,.058),(.118,.055),(.198,.037),(.278,.022)]:
        add(at+delay,x*amount*(1.8 if line==0 else 1))
    print(line,at, round(at+len(x)/SR,2))

for cue in [(1,4.83,.89),(2,9.42,.88),(0,13.83,.83),(3,19.41,.86),
            (4,23.48,.88),(5,28.62,.86),(6,30.01,.85),(7,48.23,.82),(8,51.05,.8)]:
    voice(*cue)
add(0,speech)
# Lead into vowels with the lips, soften the jaw, then enforce bilabial closure.
level=np.sqrt(np.mean(speech.reshape(1800,-1)**2,axis=1))
energy=gaussian_filter1d(np.clip(level/.16,0,1)**.56,1.05)
openness=gaussian_filter1d(jaw,.93)*(.38+.62*energy)*np.clip(energy*5,0,1)
openness*=1-gaussian_filter1d(seal,.42)
rounding=gaussian_filter1d(roundness,1.08)*np.clip(energy*4,0,1)
(ROOT/'lips.json').write_text(json.dumps(np.c_[openness,rounding].round(4).tolist()))

# Wind, cloth, blade transients and a single petal landing.
t=time(seconds)
mix+=noise(seconds,80,440)*(.006+.0027*np.sin(t*1.77)+.0012*np.sin(t*3.1))
mix+=noise(seconds,650,3600)*(.0014+.0009*np.sin(t*.66))
for at,d,vol,lo,hi in [(3.4,1.4,.021,76,620),(12.13,1.8,.024,470,4300),
                        (18.28,.9,.018,300,2300),(25.64,1.34,.029,320,2600),
                        (27.2,1.15,.035,1150,6700),(32.49,.86,.038,130,2200),
                        (33.39,.75,.087,160,2650),(35.28,2.45,.05,50,1200),
                        (37.06,1.34,.089,45,420),(40.6,3.1,.037,100,3050),
                        (44.24,3.18,.015,300,3500),(46.83,1.3,.01,1020,5530)]:
    add(at,noise(d,lo,hi)*vol*np.sin(time(d)*np.pi/d)**3)
for at in (4.6,5.59,6.55,7.28):
    t=time(.36)
    add(at,(.55 if at>7 else 1.)*(noise(.36,70,280)*.081+noise(.36,1800,4400)*.022)*np.exp(-t*16))
for at in (27.88,33.78):
    t=time(2.3)
    for frequency in (1363,2311,3445,4961):
        add(at,.033*np.sin(2*np.pi*t*frequency)*np.exp(-t*3.3)*np.clip(t*55,0,1))
t=time(.35)
add(54.87,.063*np.sin(2*np.pi*(490*t+2290*t*t))*np.exp(-t*19))
mix*=np.clip(time(seconds),0,1)*np.clip((60-time(seconds))*.68,0,1)
wavfile.write(ROOT/'sound.wav',SR,(np.clip(mix,-.966,.966)*32767).astype(np.int16))
