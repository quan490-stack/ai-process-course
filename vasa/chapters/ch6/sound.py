"""Chapter 6 four-layer mix: voice, music, ambience per place, hits on every cut. Everything ducks under the voice."""
import numpy as np, subprocess, wave, json, os
HERE = os.path.dirname(os.path.abspath(__file__))
WORDS = json.load(open(os.path.join(HERE, 'words.json'))); SH = json.load(open(os.path.join(HERE, 'out', 'shots.json')))
CUTS = [a for a, b in SH]; ROOM = {1, 3, 5, 6, 7}  # shot numbers set in the council room
SR = 44100; DUR = round(WORDS[-1]['end'] + 3.3, 2)
n = int(SR*DUR); t = np.arange(n)/SR
rng = np.random.default_rng(7)
from scipy.signal import lfilter
def lp(x, fc):   # one-pole low-pass, vectorised (was a Python loop)
    a = np.exp(-2*np.pi*fc/SR); return lfilter([1-a], [1, -a], x)
def env(t0, t1, fi=0.5, fo=0.5):
    e = np.zeros(n); i0, i1 = int(t0*SR), int(min(t1, DUR)*SR)
    e[i0:i1] = 1; k = int(fi*SR); e[i0:i0+k] *= np.linspace(0, 1, min(k, i1-i0)); k = int(fo*SR); e[i1-k:i1] *= np.linspace(1, 0, k); return e
# voice
raw = subprocess.run(['ffmpeg','-v','error','-i',os.path.join(HERE, 'voice.mp3'),'-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True).stdout
voice = np.zeros(n); v = np.frombuffer(raw, dtype=np.float32)[:n]; voice[:len(v)] = v
# music: slow minor drone pad
music = sum(np.sin(2*np.pi*f*t + p) * a for f, p, a in ((55,0,1),(82.4,1,.6),(110,2,.5),(130.8,0.5,.35)))
music *= 0.6 + 0.4*np.sin(2*np.pi*0.12*t); music = lp(music, 400) * env(0, DUR, 2.0, 1.5) * 0.10
# ambience: harbour water in the ship shots, a low room tone + faint wind in the council room
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / (np.abs(water).max())
room = lp(rng.standard_normal(n), 120) * (0.8 + 0.2*np.sin(2*np.pi*0.1*t)); room *= 0.9 / np.abs(room).max()
amb = np.zeros(n)
for i, (a, b) in enumerate(SH):
    amb += (room*0.20 if (i+1) in ROOM else water*0.18) * env(a, b+0.04, 0.3, 0.3)
# hits: a thud on every cut; heavier at the blame line, the "nobody punished" beat and the ignored warning
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
t_h = next(w['start'] for w in WORDS if w['text'].startswith('Hybertsson')); t_p = next(w['start'] for w in WORDS if w['text'].startswith('punished'))
ev = [(c, .5, 60, .4, .1) for c in CUTS[1:]] + [(t_h, .9, 45, .8, .3), (t_p, .8, 38, 1.0, .4), (WORDS[-5]['start'], 1.0, 35, 1.2, .5)]
for t0, g, f, d, nz in ev:
    i0, h = thud(t0, g, f, d, nz); hits[i0:] += h
hits *= 0.45
# duck everything (not the voice) by ~9 dB while the voice speaks
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open(os.path.join(HERE, 'mix.wav'),'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
