"""Four-layer mix: voice, music, ambience per place, hits on every cut. Everything ducks under the voice."""
import numpy as np, subprocess, wave
SR = 44100; DUR = 22.4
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
import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import bed
music = bed(0.0, DUR, SR) * 0.40   # story-matched score (piece A for the opening), ducked under the voice below
# ambience: harbour water (everywhere) + wind over the lantern field (11.5-15.2s)
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / (np.abs(water).max())
wind = lp(rng.standard_normal(n), 1500) - lp(rng.standard_normal(n), 200); wind *= (0.6 + 0.4*np.sin(2*np.pi*0.35*t)); wind *= 0.9 / np.abs(wind).max()
amb = water*0.045*env(0, DUR, 1.5, 1.5) + wind*0.05*env(11.4, 15.3, 0.4, 0.6)   # kept well under the voice and music
# hits: a thud on every cut; bigger on the cannon cut, the roll, and the sink
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
for t0, g, f, d, nz in ((2.64,.5,60,.4,.1),(4.16,.5,60,.4,.1),(9.36,.6,50,.5,.1),(11.52,.5,60,.4,.1),(15.20,1.0,45,.7,.9),(17.60,.7,55,.6,.2),(19.9,.8,40,.9,.3),(20.48,.5,60,.5,.1),(21.0,1.0,35,1.2,.6)):
    i0, h = thud(t0, g, f, d, nz); hits[i0:] += h
# lanterns going out: tiny ticks 13.0-14.5
for i in range(30):
    i0 = int((13.0+i*0.05)*SR); m = int(0.03*SR); hits[i0:i0+m] += 0.08*rng.standard_normal(m)*np.exp(-np.arange(m)/(0.008*SR))
hits *= 0.45
# duck everything (not the voice) by ~9 dB while the voice speaks
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open('mix.wav','wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
