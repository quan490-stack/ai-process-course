"""Four-layer mix: voice, music, ambience per place, hits on every cut. Everything ducks under the voice."""
import numpy as np, subprocess, wave
SR = 44100; DUR = 30.9
import json
W = json.load(open("words.json")); CUTS = [W[i]["start"] for i in (6,14,29,33,40,54,66)]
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
# ambience: harbour water throughout, creak of the hull while the ship rolls, footfall thuds while men run
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / (np.abs(water).max())
creak = lp(rng.standard_normal(n), 220) * (0.5 + 0.5*np.sin(2*np.pi*0.9*t)); creak *= 0.9/np.abs(creak).max()
T_RUN, T_ROLL, T_STOP = W[14]["start"], W[29]["start"], W[37]["start"]
amb = water*0.18*env(0, DUR, 1, 1) + creak*0.16*env(T_ROLL-0.5, T_STOP+3.0, 0.6, 1.5)
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
for t0 in CUTS:                      # a thud on every cut
    i0, h = thud(t0, 0.6, 55, 0.45, 0.15); hits[i0:] += h
for k in range(8):                   # rolling: heavy hits at each swing peak
    i0, h = thud(T_ROLL + 0.3 + k*0.95, 0.5 + 0.1*k, 45, 0.7, 0.4); hits[i0:] += h
i0, h = thud(T_STOP, 1.0, 38, 1.2, 0.6); hits[i0:] += h     # the test is stopped
for i in range(int((T_STOP-T_RUN)/0.28)):   # footfalls
    i0 = int((T_RUN + i*0.28)*SR); m = int(0.05*SR); hits[i0:i0+m] += 0.12*rng.standard_normal(m)*np.exp(-np.arange(m)/(0.012*SR))
hits *= 0.45
# duck everything (not the voice) by ~9 dB while the voice speaks
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open('mix.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
