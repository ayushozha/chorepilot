# /// script
# requires-python = ">=3.12"
# dependencies = ["numpy", "scipy"]
# ///
"""The Relay — an original miniature for prepared piano, strings and a mechanical clock.
Run with uv run --offline --script film/score.py. No recordings, sample libraries or MIDI.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000
DURATION = 84
OUT = Path(__file__).resolve().parents[1] / "private/cinema"
OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(6428)
music = np.zeros((SR * DURATION, 2))
fx = np.zeros_like(music)
TAU = 2 * np.pi


def hz(note):
    return 440 * 2 ** ((note - 69) / 12)


def clock(d):
    return np.arange(round(SR * d)) / SR


def ramp(t, d):
    return np.sin(np.clip(t / d, 0, 1) * np.pi / 2) ** 2


def filt(x, freq, mode="lowpass"):
    return signal.sosfilt(signal.butter(2, freq, mode, fs=SR, output="sos"), x, axis=0)


def noise(t, lo, hi):
    x = filt(rng.standard_normal(len(t)), [lo, hi], "bandpass")
    return x / max(.001, x.std())


def place(bus, at, x, level, pan=0):
    i = round(at * SR)
    remaining = min(len(x), len(bus) - i)
    if remaining <= 0:
        return
    x = x[:remaining] * level
    bus[i:i+remaining, 0] += x * np.sqrt(.5 - .5 * pan)
    bus[i:i+remaining, 1] += x * np.sqrt(.5 + .5 * pan)


@lru_cache(None)
def felt(note):
    # Two unison wires, with increasingly sharp, short-lived upper partials.
    t = clock(4.6)
    f = hz(note)
    tone = np.zeros_like(t)
    for n, weight in enumerate((1, .56, .29, .22, .085, .052, .032, .021, .008), 1):
        phase = TAU * f * n * np.sqrt(1 + .00013 * n*n) * t
        wire = np.sin(phase) + .62 * np.sin(phase * 1.0015 + .22)
        decay = .62 + .19 * n + f / 1100
        tone += weight * wire * (.54 * np.exp(-t*decay) + .46 * np.exp(-t*decay*5))
    hammer = noise(t, 600, 3800) * .17 * np.exp(-t*83)
    return (tone + hammer) * ramp(t, .004) * ramp(t[-1]-t, .32)


def key(at, note, amp=.26, pan=None):
    place(music, at, felt(note), amp, np.clip((note-62)/39, -.6, .6) if pan is None else pan)


def keys(at, notes, gain=1):
    for offset, pitch, dynamic in notes:
        key(at + offset, pitch, gain * dynamic)


def bow(at, note, duration, amp, pan, short=False):
    # Vibrato settles in after the hair meets the string. Broad body resonances.
    t = clock(duration)
    f = hz(note) * rng.uniform(.998, 1.002)
    phase = TAU*f*t + f*.0009*ramp(t, .27)*np.sin(TAU*rng.uniform(4.25, 5.2)*t)
    phase += .026 * np.sin(TAU*1.9*t + rng.uniform(0, TAU))
    tone = np.zeros_like(t)
    for n in range(1, 12 if short else 8):
        weight = (1 + .46*np.exp(-((f*n-325)/105)**2)) / n**1.38
        tone += weight*np.sin(n*phase + .22*n) * (np.exp(-t*n*.94) if short else 1)
    friction = noise(t, 320, 2300) * (.018 + .13*np.exp(-34*t))
    if short:
        shape = ramp(t, .017) * ramp(duration-t, .10) * np.exp(-t*1.6)
    else:
        shape = ramp(t, min(.69, duration*.33)) * ramp(duration-t, min(.89, duration*.38))
        shape *= .8 + .2*np.sin(t * TAU / duration - .9)
    place(music, at, (tone+friction)*shape, amp, pan)


def hum(at, note, length, level):
    t = clock(length)
    phase = TAU * hz(note) * t
    x = np.sin(phase) + .16 * np.sin(phase*2)
    place(music, at, x*ramp(t,.045)*ramp(length-t,.43)*np.exp(-t*.39), level)


def cloud(at, length, pitches, gain):
    for i, n in enumerate(pitches):
        p = (-.57, .52, -.32, .68)[i]
        bow(at + i*.045, n, length, gain / (1 + .22*i), p)
        bow(at + .086 + i*.038, n+.08, length, gain*.52 / (1 + .22*i), -p)


def pulse(at, note, strength):
    bow(at, note, .51, strength, -.16, True)
    bow(at+.019, note+12.03, .29, strength*.34, .39, True)
    t = clock(.44)
    thud = np.sin(TAU*(hz(note)/2*t + 2.15*(1-np.exp(-t*58))))
    place(music, at, thud*ramp(t,.005)*np.exp(-t*10)*ramp(.44-t,.1), strength*.75)


def arc(at, d, level, start, end, bus=fx):
    t = clock(d)
    pan = np.linspace(start, end, len(t))
    shape = ramp(t, d*.77)*ramp(d-t, d*.23)
    air = noise(t, 180, 950)*.42 + noise(t, 1100, 4600)*.12
    x = air * shape * level
    place(bus, at, x*(1-pan)/2, 1, -1)
    place(bus, at, x*(1+pan)/2, 1, 1)


def impact(at, strength, base=48, decay=.75):
    t = clock(decay)
    body = np.sin(TAU*(base*t + 2.5*(1-np.exp(-t*50))))
    body += .24*np.sin(TAU*base*2.07*t) + .24*noise(t,85,330)*np.exp(-t*16)
    place(fx, at, body*ramp(t,.002)*np.exp(-4*t/decay)*ramp(decay-t,.06), strength)


def metal(at, f, strength, pan, length=.17):
    t = clock(length)
    tone = sum(a*np.sin(TAU*f*n*t)*np.exp(-k*t/length)
               for n,a,k in [(1,.76,4), (1.47,.4,6), (2.71,.23,8), (4.12,.12,11)])
    x = tone + noise(t,1300,6100)*.65*np.exp(-120*t)
    place(fx, at, x*ramp(t,.0008)*ramp(length-t,.017), strength, pan)


def latch(at, strength, pan=0):
    metal(at, 680, strength*.62, pan, .078)
    metal(at+.021, 1430, strength*.24, -pan, .134)
    metal(at+.053, 274, strength*.94, pan, .19)
    impact(at+.053, strength*.75, 86, .21)


def chime(at, note, strength, pan=0, length=1.4):
    t = clock(length)
    z = np.zeros_like(t)
    for detune, amp in [(1,1), (1.003,.42), (2.012,.34), (3.99,.085)]:
        z += np.sin(TAU*hz(note)*t*detune)*amp*np.exp(-(3+detune)*t/length)
    place(fx, at, z*ramp(t,.006)*ramp(length-t,.20), strength, pan)


def ratchet(at, duration, count, strength, direction):
    for i, fraction in enumerate(np.linspace(.01, 1, count)**.77):
        metal(at + fraction*duration, 340 + 38*i, strength*(1-.55*fraction),
              direction*(fraction-.5), .055)


# D minor. The repeating A–D–E figure is withheld at the fault, then passes between lanes.
keys(.24, [(0,57,.28),(.83,64,.20),(1.32,65,.15),(2.82,69,.19),(4.10,62,.18)])
hum(.17,26,4.4,.28)
cloud(.55,5.62,[50,53,64],.124)
bow(3.72,43,2.15,.27,-.23)
for t, n, a in [(5,38,.28),(5.77,45,.21),(6,34,.35),(6.74,41,.19),
                (7.47,46,.24),(8,33,.42),(8.76,40,.28),(9,45,.33),(9.51,40,.27)]:
    pulse(t,n,a)
cloud(5.8,2.46,[50,53,57],.14)
cloud(7.8,2.62,[49,55,58,64],.18)
keys(6.4, [(0,69,.2),(.64,74,.18),(1.14,76,.13),(2.08,73,.25),(2.8,70,.18)])
arc(8.91,1.09,.36,-.7,.7,music)

# A reverse track through the fault. Each key swells back to its hammer.
for at, note, p in [(12,73,.5),(12.62,69,-.45),(13.4,64,.18),(14.2,62,-.29)]:
    t = clock(1.23)
    place(music, at, felt(note)[:len(t)][::-1]*ramp(t,.41), .105, p)
keys(14.94, [(0,57,.23),(.65,62,.2),(1.08,64,.18),(2.50,65,.16),(3.43,61,.19)])
cloud(13.8,3.1,[43,53,58],.125)
cloud(16.4,3.95,[45,55,62,64],.146)
for t,n in [(14,38),(15.5,45),(16,34),(17,41),(17.75,43),(18,33),(18.75,40),(19.5,45)]:
    pulse(t,n,.20+.021*(t-14))

# Staggered 3+3+2 bowing and its answer. As the latch opens the bass starts to sing.
bars = [
    (20,38,[50,53,64],.36),(22,34,[46,53,62],.34),(24,31,[46,53,57],.40),
    (26,33,[45,52,62],.35),(28,34,[50,53,57],.25),(30,33,[49,55,58],.27),
    (32,38,[50,53,64],.37),(34,36,[48,55,62],.34),(36,38,[50,57,64],.25),
    (38,36,[48,55,64],.26),(40,34,[50,53,57],.32),(42,33,[49,52,62],.33),
    (44,38,[50,53,64],.27),(46,31,[46,53,57],.23),
]
for i, (at, root, chord, power) in enumerate(bars):
    cloud(at-.16,2.55,chord,power*.375)
    hum(at,root-12 if root>=34 else root,1.73,power*.69)
    for beat, step, weight in [(0,0,1),(.75,7,.66),(1.5,12,.68)]:
        if i in (4,5,8,12,13) and beat>0:
            continue
        pulse(at+beat+rng.uniform(-.008,.008),root+step,power*weight)
    if i in (0,1,2,3,6,7,10,11):
        for j, n in enumerate((chord[1],chord[2],chord[0]+12)):
            key(at+.24+.5*j, n, power*(.41-.06*j), (-.63,.09,.61)[j])
keys(20,[(0,69,.19),(.94,74,.18),(1.66,76,.17),(3,77,.13),(4.25,76,.15),(5.43,74,.17)])
keys(31.2,[(0,64,.16),(.78,65,.22),(1.26,69,.14),(2.77,67,.18),(3.53,64,.16)])
keys(36.43,[(0,57,.27),(.81,62,.23),(1.39,64,.19),(3.05,67,.15),(4.7,65,.19),
            (6.11,64,.19),(7.27,61,.21),(8.08,62,.2),(9.65,58,.2)])

# Resolution in the relative major. Omit the upper voice under the spoken refusals.
for i,(at,end,root,chord,vol) in enumerate([
    (47.5,49.5,41,[48,57,64],.17),(49.5,51,36,[48,55,62],.14),
    (51,53,38,[50,57,65],.11),(53,54.4,34,[50,53,57],.10),(54.4,56.5,33,[49,55,64],.105),
    (56.5,59,34,[46,53,62],.16),(59,61,31,[46,53,57],.12),(61,62,33,[49,55,58],.12),
    (62,64,38,[50,53,64],.15),(64,66,36,[52,55,62],.16),
    (66,68,34,[50,53,57,65],.19),(68,70,36,[48,55,62,64],.19),(70,71,33,[49,55,64,69],.2),
    (71,73,38,[50,57,65,69],.23),(73,75,34,[50,53,57,69],.24),
    (75,77,31,[46,53,62,67],.25),(77,78.9,41,[48,57,64,67],.26)]):
    d=end-at
    cloud(at-.11,d+.42,chord,vol)
    hum(at,root-12 if root>=34 else root,d+.31,vol*1.5)
    if i in (0,1,5,8,9,10,11,12) or i>=13:
        pulse(at,root,vol*1.57)
        if d>=1.5:
            pulse(at+.77,root+7,vol*.9)
    if i>=10:
        for j in range(int(4*d)):
            key(at + j*.25 + rng.uniform(-.014,.014), chord[(j if j<4 else 7-j)%4],
                vol*(.62 if j%3==0 else .35), .37 if j%2 else -.42)
    if i>=13:
        bow(at+.14,chord[-1]+(.02 if i%2 else -.05),d+.17,.15,-.16)
        for j in (1,1.53):
            pulse(at+j,root if j==1 else root+12,.27)

keys(47.68,[(0,65,.21),(.65,69,.18),(1.5,72,.16),(2.48,67,.14),(3.98,65,.18)])
keys(56.72,[(0,62,.19),(.43,65,.15),(1.25,69,.15),(2.72,67,.13),(3.93,64,.16)])
keys(62.23,[(0,57,.24),(.72,62,.19),(1.27,64,.16),(2.81,67,.15),(3.72,65,.26),
            (4.76,69,.17),(5.5,74,.13),(6.45,72,.19),(7.7,73,.19)])
keys(71,[(0,69,.27),(.75,74,.25),(1.48,76,.2),(2.05,77,.26),(2.77,76,.16),
         (3.49,74,.24),(4.1,70,.21),(4.81,69,.24),(5.33,67,.18),(6,65,.28),(6.48,69,.18)])
# Logo. The figure gets its final note.
keys(80,[(0,57,.23),(.42,62,.21),(.74,64,.135),(2.03,65,.24),(2.06,69,.14)])
bow(81.69,41,1.87,.18,-.1)

# Copper, relay, barrier. Mechanical effects stay independent of the score mix.
arc(.04,1.27,.085,-.84,.32)
metal(.26,760,.23,-.48)
chime(1.04,81,.13,.32)
ratchet(3.31,.45,5,.115,1)
latch(5.94,.32,-.18)
metal(7.66,1310,.21,.23)
arc(9.22,.78,.25,.65,-.12)
impact(10,1.05,53,.32)
latch(10,.88)
metal(10.064,184,.62,-.23,.24)
arc(12,.98,.17,.68,-.36)
for i in range(8):
    metal(13.02 + .032*i*i, 1250-78*i, .09, .64-.17*i, .08)
metal(16,530,.27,-.42)
metal(17.53,660,.25,.37)
arc(18.72,1.29,.27,.04,-.24)
for i,p in enumerate((-.77,.03,.77)):
    latch(20+i*.098,.43,p)
    arc(20+i*.098,.84,.11,0,p)
impact(20,.61,52)
ratchet(22.78,.98,7,.09,1)
impact(24,.55,63)
for i,p in enumerate((-.67,.02,.67)):
    metal(24+.035*i,1010+90*i,.25,p)
for at,p,n in [(28,-.46,None),(29,.12,81),(30,.54,86)]:
    metal(at,1050,.27,p)
    if n:
        chime(at+.014,n,.255,p,.88)
    else:
        metal(at+.036,211,.43,p,.17)
        metal(at+.1,177,.28,p,.14)
arc(31.27,1.67,.15,.78,.06)
ratchet(34.76,1.21,9,.15,-1)
latch(36,.76)
impact(36.058,.5,56)
for at,p in [(37.54,-.31),(39.32,.23),(41.1,-.1),(43,.28),(45.5,-.31)]:
    latch(at,.25,p)
arc(46.55,.94,.155,-.6,.33)
for at in (47.5,56.5):
    latch(at,.42)
    chime(at+.025,77,.18,-.21)
    chime(at+.142,81,.139,.27)
    impact(at,.35,65)
metal(50.16,870,.19,.25)
for at,p in [(53,-.28),(54.4,.28)]:
    metal(at,378,.41,p,.10)
    metal(at+.071,227,.48,p,.19)
    impact(at+.075,.32,79,.15)
arc(58.22,.8,.105,.55,-.33)
ratchet(61.56,.4,4,.13,1)
latch(62,.57,-.12)
chime(62.1,74,.12,.22,.7)
arc(64.59,1.39,.185,-.5,.55)
impact(66,.68,46)
metal(66,540,.32,.2)
chime(66.037,81,.12,.25)
arc(69.77,1.23,.24,0,-.68)
impact(71,.65,52)
for i in range(5):
    metal(72+i*.94,790+i*57,.14,-.53+.265*i)
arc(77.12,1.61,.17,-.72,.7)
latch(79.87,.30,-.22)
chime(80.06,81,.095,-.23)
chime(80.43,86,.10,.25)
latch(82,.46)
chime(82.055,77,.145,0,1.72)


def room(x, seconds, blend):
    # Diffuse tail, with discrete reflection taps and faster treble decay.
    t = clock(seconds)
    out = x.copy()
    for side in range(2):
        ir = noise(t,100,3750) * np.exp(-7*t/seconds) * ramp(t,.081)
        ir += .35 * noise(t,1800,8000) * np.exp(-14*t/seconds) * ramp(t,.043)
        ir /= np.linalg.norm(ir)
        for delay, amp in [(.024,.24),(.047,-.22),(.073,.17),(.118,.16)]:
            ir[int((delay+side*.0041)*SR)] += amp
        field = .68*x[:,side] + .32*x[:,1-side]
        wet = signal.oaconvolve(field, ir)[:len(x)]
        out[:,side] += filt(wet, 135, 'highpass') * blend
    return out


timeline = clock(DURATION)


def write(name, stereo, envelope, peak):
    stereo = filt(stereo, 29, "highpass")
    stereo *= np.interp(timeline, *zip(*envelope))[:,None]
    stereo *= 10 ** (peak/20) / np.max(np.abs(stereo))
    wavfile.write(OUT / f"{name}.wav", SR, np.round(32767 * stereo).astype(np.int16))


score = room(music, 3.15, .25)
write("score", score, [(0,0),(.16,1),(9.983,1),(10,0),(12,0),(12.36,1),
                       (78.62,1),(79.64,0),(79.98,0),(80.04,1),(82.72,1),(83.98,0)], -5)
write("fx", room(fx,.84,.14), [(0,1),(10.19,1),(10.34,0),(12,0),(12.08,1),
                               (83.36,1),(83.98,0)], -6)
