"""Chapter 7 mix: voice, music drone, ambience, a hit on every cut, ducking under the voice."""
import numpy as np, subprocess, wave, json, os
from scipy.signal import lfilter
HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100; DUR = 42.4
n = int(SR*DUR); t = np.arange(n)/SR
rng = np.random.default_rng(7)
WORDS = json.load(open(os.path.join(HERE, 'words.json')))
def wi(text, nth=0): return [w['start'] for w in WORDS if w['text'] == text][nth]
CUTS = [0.0, wi('In', 0), wi('The', 1), wi('For'), wi('Until'), wi('Anders'), wi('In', 1), wi('A'), wi('And'), wi('as')]
def lp(x, fc):
    a = np.exp(-2*np.pi*fc/SR); return lfilter([1-a], [1, -a], x)
def env(t0, t1, fi=0.5, fo=0.5):
    e = np.zeros(n); i0, i1 = int(t0*SR), int(min(t1, DUR)*SR)
    e[i0:i1] = 1; k = int(fi*SR); e[i0:i0+k] *= np.linspace(0, 1, min(k, i1-i0)); k = int(fo*SR); e[i1-k:i1] *= np.linspace(1, 0, k); return e
raw = subprocess.run(['ffmpeg','-v','error','-i',os.path.join(HERE,'voice.mp3'),'-ac','1','-ar',str(SR),'-f','f32le','-'], capture_output=True).stdout
voice = np.zeros(n); v = np.frombuffer(raw, dtype=np.float32)[:n]; voice[:len(v)] = v
# music: slow minor drone pad, brightening as the hull is lifted
music = sum(np.sin(2*np.pi*f*t + p) * a for f, p, a in ((55,0,1),(82.4,1,.6),(110,2,.5),(130.8,0.5,.35)))
music *= 0.6 + 0.4*np.sin(2*np.pi*0.12*t)
lift = sum(np.sin(2*np.pi*f*t) * a for f, a in ((164.8,.3),(220,.25),(329.6,.15))) * env(wi('And'), DUR, 5.0, 1.5)
music = (lp(music, 400) + lp(lift, 900)) * env(0, DUR, 2.0, 1.5) * 0.10
# ambience: harbour water everywhere; deep underwater rumble while it lies in the mud (10.9-14.7 and 29.5-33.1)
water = lp(rng.standard_normal(n), 300) * (0.7 + 0.3*np.sin(2*np.pi*0.2*t)); water *= 0.9 / np.abs(water).max()
rumble = lp(rng.standard_normal(n), 90); rumble *= 0.9 / np.abs(rumble).max()
creak = lp(rng.standard_normal(n), 1200) - lp(rng.standard_normal(n), 300); creak *= (0.5 + 0.5*np.sin(2*np.pi*0.9*t)**2); creak *= 0.9/np.abs(creak).max()
amb = (water*0.16*env(0, DUR, 1, 1) + rumble*0.35*(env(CUTS[3], CUTS[4], .5, .5) + env(CUTS[7], CUTS[8], .5, .5))
       + creak*0.10*env(CUTS[8], CUTS[9], 1.5, 0.6))
# hits: a thud on every cut; a bright ping + big thud when the red line reaches the wreck on "confirmed"
def thud(t0, g=1.0, f=55, d=0.5, noise=0.0):
    i0 = int(t0*SR); m = n - i0; tt = np.arange(m)/SR; e = np.exp(-tt/d*4)
    return i0, g*(np.sin(2*np.pi*f*tt*(1-0.3*tt/d))*e + noise*lp(rng.standard_normal(m), 3000)*np.exp(-tt/0.08))
hits = np.zeros(n)
for t0, g, f, d, nz in ((CUTS[1],.5,60,.4,.1),(CUTS[2],.7,48,.6,.2),(CUTS[3],.6,50,.5,.1),(CUTS[4],.5,60,.4,.1),(CUTS[5],.5,60,.4,.1),
                        (CUTS[6],.5,60,.4,.1),(CUTS[7],.5,55,.4,.1),(CUTS[8],.8,45,.7,.3),(CUTS[9],.5,60,.4,.1),(wi('confirmed'),1.0,40,.9,.5)):
    i0, h = thud(t0, g, f, d, nz); hits[i0:] += h
i0 = int(wi('confirmed')*SR); m = n - i0; tt = np.arange(m)/SR
hits[i0:] += 0.35*np.sin(2*np.pi*1320*tt)*np.exp(-tt/0.35)
hits *= 0.45
vv = np.abs(voice); k = int(0.15*SR); smooth = np.convolve(vv, np.ones(k)/k, 'same'); duck = 1 - 0.65*np.clip(smooth/0.04, 0, 1)
duck = lp(duck, 6)
mix = voice*1.0 + (music + amb + hits)*duck
mix *= 0.9/np.abs(mix).max()
with wave.open(os.path.join(HERE, 'mix.wav'),'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((mix*32767).astype(np.int16).tobytes())
print('mix ok', DUR)
