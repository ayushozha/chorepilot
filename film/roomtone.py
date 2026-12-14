"""Window rain, room hum, paper rush and a weight settling. No recorded samples."""
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

rate=48000
rng=np.random.default_rng(4311)
out=np.zeros((84*rate,2))
def band(n,low,high):
    y=sosfilt(butter(3,[low,high],btype='bandpass',fs=rate,output='sos'),rng.normal(size=n))
    return y/np.std(y)
def put(x,at,pan):
    a=int(rate*at)
    out[a:a+len(x)] += x[:,None]*np.sqrt([(1-pan)/2,(1+pan)/2])
for start,duration in [(0,3.55),(48.20,2.9)]:
    t=np.arange(int(rate*duration))/rate
    e=np.interp(t,[0,.21,duration-.38,duration],[0,1,1,0])
    for side in [-1,1]:
        wash=band(len(t),680,6500)*.0033+band(len(t),110,493)*.004
        put(e*wash,start,side)
    for _ in range(650):
        phase=rng.uniform(0,duration-.1)
        u=t[:4300]
        f=rng.uniform(450,4200)
        intensity=rng.uniform(.003,.024)**1.1
        slap=np.sin(2*np.pi*f*u*(1+4*u))+.52*band(len(u),1900,8500)
        put(slap*np.exp(-u*rng.uniform(70,380))*intensity*e[int(rate*phase)],start+phase,rng.uniform(-1,1))
    put(e*np.sin(2*np.pi*t*119.9)*.004,start,.02)
for at in [51.08,51.156]:
    t=np.arange(36000)/rate
    clink=sum(np.sin(t*2*np.pi*f)*np.exp(-t*d) for f,d in [(123,32),(416,8),(987,14),(1892,22)])
    put(.024*clink,at,-.3)
for at in [59.05,61.15]:
    t=np.arange(47000)/rate
    put(.012*band(len(t),730,6150)*np.sin(3.18*t)**4*(.6+.4*np.cos(28*t)),at,.32)
wavfile.write(Path('private/cinema/room.wav'),rate,(out*32767).astype('int16'))
