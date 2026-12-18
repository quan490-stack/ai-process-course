"""Four-layer mix: voice, music, ambience per place, hits on every cut. Everything ducks under the voice."""
import numpy as np, subprocess, wave
import json, os
os.chdir(os.path.dirname(os.path.abspath(__file__)))
SR = 44100
_sj = json.load(open('shots.json')); SHOTS = _sj['shots']; DUR = _sj['end']
n = int(SR*DUR); t = np.arange(n)/SR
rng = np.random.default_rng(7)
from scipy.signal import lfilter
def lp(x, fc):   # one-pole low-pass, vectorised (was a Python loop)
    a = np.exp(-2*np.pi*fc/SR); return lfilter([1-a], [1, -a], x)
def env(t0, t1, fi=0.5, fo=0.5):
    e = np.zeros(n); i0, i1 = int(t0*SR), int(min(t1, DUR)*SR)
    e[i0:i1] = 1; k = int(fi*SR); e[i0:i0+k] *= np.linspace(0, 1, min(k, i1-i0)); k = int(fo*SR); e[i1-k:i1] *= np.linspace(1, 0, k); return e
# voice
raw = subprocess.run(['ffmpeg','-v','error','-i','voice.mp3','-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True).stdout
voice = np.zeros(n); v = np.frombuffer(raw, dtype=np.float32)[:n]; voice[:len(v)] = v
# music: slow minor drone pad
music = sum(np.sin(2*np.pi*f*t + p) * a for f, p, a in ((55,0,1),(82.4,1,.6),(110,2,.5),(130.8,0.5,.35)))
music *= 0.6 + 0.4*np.sin(2*np.pi*0.12*t); music = lp(music, 400) * env(0, DUR, 2.0, 1.5) * 0.10
# ambience: harbour water everywhere; wind over the open water for the red-route shot (2) and the fleet (3)
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / (np.abs(water).max())
wind = lp(rng.standard_normal(n), 1500) - lp(rng.standard_normal(n), 200); wind *= (0.6 + 0.4*np.sin(2*np.pi*0.35*t)); wind *= 0.9 / np.abs(wind).max()
amb = water*0.18*env(0, DUR, 1, 1) + wind*0.12*env(SHOTS[1][0], SHOTS[2][1], 0.4, 0.6)
# shipyard: soft knocks of wood while the keel is laid and the oak is carried in (shots 7-9)
for k in range(14):
    i0 = int((SHOTS[6][0]+0.3+k*0.55)*SR); m = int(0.12*SR)
    if i0+m < n: amb[i0:i0+m] += 0.05*lp(rng.standard_normal(m), 900)*np.exp(-np.arange(m)/(0.025*SR))
# hits: a thud on every cut (cut times from out/shots.json written by scene.py), bigger on the Vasa name and the last shot
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
for k, (t0, _) in enumerate(SHOTS[1:]):
    big = k+1 in (5, 10)
    i0, h = thud(t0, 0.9 if big else 0.5, 45 if big else 60, 0.8 if big else 0.4, 0.4 if big else 0.1); hits[i0:] += h
hits *= 0.45
# duck everything (not the voice) by ~9 dB while the voice speaks
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open('mix.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
