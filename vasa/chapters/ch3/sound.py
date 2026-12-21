"""Chapter 3 four-layer mix: voice, music, ambience per place, hits on every cut. Everything ducks under the voice."""
import numpy as np, subprocess, wave, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import bed
from shots_words import CUTS, WORDS, END
SR = 44100; DUR = END
n = int(SR*DUR)+1; t = np.arange(n)/SR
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
# music: story-matched score (piece B, tension), chapter 3 starts at film second 143.7; ducked under the voice below
music = bed(143.7, DUR, SR)[:n] * 0.40
music = np.pad(music, (0, n-len(music)))
# ambience: harbour water everywhere, creaking low wood tone swelling with the lean (34-40.7s, 49-53s)
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / (np.abs(water).max())
wind = lp(rng.standard_normal(n), 1500) - lp(rng.standard_normal(n), 200); wind *= (0.6 + 0.4*np.sin(2*np.pi*0.35*t)); wind *= 0.9 / np.abs(wind).max()
creak = np.sin(2*np.pi*(95 + 12*np.sin(2*np.pi*0.7*t))*t) * (0.5 + 0.5*np.sin(2*np.pi*1.3*t)); creak = lp(creak, 400)
amb = water*0.045*env(0, DUR, 1.5, 1.5) + wind*0.05*env(34.0, 40.8, 0.8, 0.6) + creak*0.02*(env(18, 19.2, .3, .3) + env(35, 40.7, .8, .5) + env(49, 53, .5, .5))
# hits: a thud on every cut; heavier on "two", the 64, the lean, "far too little"
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
big = {70: (1.0, 45, .7, .6), 164: (1.0, 40, 1.0, .5), 171: (.8, 38, 1.2, .3)}
for k, c in enumerate(CUTS[1:], start=1):
    from shots_words import SHOT_WORDS
    g, f_, d, nz = big.get(SHOT_WORDS[k], (.55, 60, .4, .1))
    i0, h = thud(c, g, f_, d, nz); hits[i0:] += h
for t0, g, f_, d, nz in ((7.84, .7, 50, .5, .3), (18.9, .6, 45, .6, .2)):   # the second row lands, the ship tips
    i0, h = thud(t0, g, f_, d, nz); hits[i0:] += h
# 64 tiny ticks as the cannon appear, then eight go dark
for i in range(64):
    i0 = int((WORDS[74]['start'] + i*0.026)*SR); m = int(0.02*SR); hits[i0:i0+m] += 0.05*rng.standard_normal(m)*np.exp(-np.arange(m)/(0.006*SR))
hits *= 0.45
# duck everything (not the voice) by ~9 dB while the voice speaks
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open('mix.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
