"""Chapter 8 mix: voice, music drone, ambience, hits on every cut, everything ducks under the voice."""
import numpy as np, subprocess, wave, json, os
from scipy.signal import lfilter
HERE = os.path.dirname(os.path.abspath(__file__)); os.chdir(HERE)
SR = 44100; OFF = 2.0
W = json.load(open('words.json'))
DUR = OFF + W[-1]['end'] + 8.0
n = int(SR*DUR); t = np.arange(n)/SR
rng = np.random.default_rng(7)
def lp(x, fc):
    a = np.exp(-2*np.pi*fc/SR); return lfilter([1-a], [1, -a], x)
def env(t0, t1, fi=0.5, fo=0.5):
    e = np.zeros(n); i0, i1 = int(t0*SR), int(min(t1, DUR)*SR)
    e[i0:i1] = 1; k = int(fi*SR); e[i0:i0+k] *= np.linspace(0, 1, min(k, i1-i0)); k = int(fo*SR); e[i1-k:i1] *= np.linspace(1, 0, k); return e
def wt(text, nth=0):
    return OFF + [w for w in W if w['text'].lower().strip('.,?') == text][nth]['start']
cuts = [wt('more'), wt('so'), wt('treatment'), wt('on'), wt('ship'), wt('so', 1), wt('now', 1)]
# voice (starts OFF s in)
raw = subprocess.run(['ffmpeg','-v','error','-i','voice.mp3','-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True).stdout
voice = np.zeros(n); v = np.frombuffer(raw, dtype=np.float32); i0 = int(OFF*SR); m = min(len(v), n-i0); voice[i0:i0+m] = v[:m]
# music: slow minor drone, a little warmer (major third) once the museum opens
music = sum(np.sin(2*np.pi*f*t + p) * a for f, p, a in ((55,0,1),(82.4,1,.6),(110,2,.5),(130.8,0.5,.35)))
music += 0.35*np.sin(2*np.pi*164.8*t) * env(cuts[3], DUR, 3.0, 4.0)
music *= 0.6 + 0.4*np.sin(2*np.pi*0.12*t); music = lp(music, 400) * env(0, DUR, 2.0, 4.0) * 0.10
# ambience: harbour water throughout; a soft hall room-tone from the museum opening
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9/np.abs(water).max()
hall = lp(rng.standard_normal(n), 700) - lp(rng.standard_normal(n), 120); hall *= 0.9/np.abs(hall).max()
amb = water*0.18*env(0, DUR, 1, 3) + hall*0.07*env(cuts[3], DUR, 1.5, 4.0)
# hits: a thud on every cut; heavier on the museum opening and on the red line
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
for t0, g, f, d, nz in [(c, .5, 60, .4, .1) for c in cuts] + [(cuts[3], .9, 48, .8, .3), (cuts[6]+0.05, 1.0, 38, 1.4, .4)]:
    i0, h = thud(t0, g, f, d, nz); hits[i0:] += h
# PEG drops: soft ticks while the bucket fills (shot 3)
for tt0 in np.arange(cuts[1]+0.3, cuts[2]-0.3, 0.45):
    i0 = int(tt0*SR); m = int(0.05*SR); hits[i0:i0+m] += 0.07*lp(rng.standard_normal(m), 2500)*np.exp(-np.arange(m)/(0.012*SR))
hits *= 0.45
# duck everything but the voice while it speaks
vv = np.abs(voice); k = int(0.15*SR); sm = np.convolve(vv, np.ones(k)/k, 'same'); duck = lp(1 - 0.65*np.clip(sm/0.04, 0, 1), 6)
mix = voice + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open('mix.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', round(DUR, 2))
