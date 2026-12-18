"""Chapter 5 four-layer mix: voice, music, ambience per place, hits on every cut. Everything ducks under the voice."""
import numpy as np, subprocess, wave, json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
CUTS = [t for _, t, _ in json.load(open('out/stills/shots.json'))][:0] or [s for _, s, _ in json.load(open('out/stills/shots.json'))][1:]
SR = 44100; DUR = 52.0
n = int(SR*DUR); t = np.arange(n)/SR
rng = np.random.default_rng(7)
from scipy.signal import lfilter
def lp(x, fc):   # one-pole low-pass, vectorised (was a Python loop)
    a = np.exp(-2*np.pi*fc/SR); return lfilter([1-a], [1, -a], x)
def env(t0, t1, fi=0.5, fo=0.5):
    e = np.zeros(n); i0, i1 = int(t0*SR), int(min(t1, DUR)*SR)
    e[i0:i1] = 1; k = int(fi*SR); e[i0:i0+k] *= np.linspace(0, 1, min(k, i1-i0)); k = int(fo*SR); e[i1-k:i1] *= np.linspace(1, 0, k); return e
# voice
raw = subprocess.run(['ffmpeg','-v','error','-i',os.path.join(os.path.dirname(os.path.abspath(__file__)),'voice.mp3'),'-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True).stdout
voice = np.zeros(n); v = np.frombuffer(raw, dtype=np.float32)[:n]; voice[:len(v)] = v
# music: slow minor drone pad, darker and lower after the gust
music = sum(np.sin(2*np.pi*f*t + p) * a for f, p, a in ((55,0,1),(82.4,1,.6),(110,2,.5),(130.8,0.5,.35)))
music *= 0.6 + 0.4*np.sin(2*np.pi*0.12*t); music = lp(music, 400) * env(0, DUR, 2.0, 2.5) * 0.10
swell = lp(sum(np.sin(2*np.pi*f*t) for f in (41.2, 61.7, 73.4)), 300) * env(24.2, 44, 2.0, 3.0) * 0.07
music = music + swell
# ambience: harbour water everywhere, wind building from the gust to the heel, creak while she leans
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / np.abs(water).max()
wind = lp(rng.standard_normal(n), 1500) - lp(rng.standard_normal(n), 200); wind *= (0.6 + 0.4*np.sin(2*np.pi*0.35*t)); wind *= 0.9 / np.abs(wind).max()
creak = lp(rng.standard_normal(n), 900) * (0.5 + 0.5*np.sin(2*np.pi*3.1*t)) ; creak *= 0.9/np.abs(creak).max()
rush = lp(rng.standard_normal(n), 2500) * 0.9; rush *= 0.9/np.abs(rush).max()
amb = (water*0.18*env(0, DUR, 1, 2) + wind*0.14*env(23.6, 30, 1.2, 1.5) + creak*0.05*env(26.4, 36.6, 0.8, 1.0)
       + rush*0.16*env(29.2, 36.0, 1.0, 2.0))
# hits: a thud on every cut; bigger on the heel, the flooding and the sinking
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
BIG = {26.44: (1.0, 45, .7, .8), 29.23: (0.8, 50, .6, .5), 34.72: (1.0, 38, 1.0, .6), 36.64: (0.9, 35, 1.2, .5)}
hits = np.zeros(n)
for c in CUTS:
    g, f, d, nz = BIG.get(round(c, 2), (0.5, 60, .4, .1))
    i0, h = thud(c, g, f, d, nz); hits[i0:] += h
# lanterns going out: tiny ticks
for i in range(30):
    i0 = int((48.9+i*0.1)*SR); m = int(0.03*SR); hits[i0:i0+m] += 0.08*rng.standard_normal(m)*np.exp(-np.arange(m)/(0.008*SR))
hits *= 0.45
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open('mix.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
