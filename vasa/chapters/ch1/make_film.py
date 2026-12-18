#!/usr/bin/env python3
"""Chapter 1 pipeline.  python make_film.py --preview   (640x360, 4 samples, with sound)
                       python make_film.py             (final 1280x720 - only after stills are approved)
Shots render in parallel (one Blender process per shot, cached per shot by scene.py hash)."""
import argparse, hashlib, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable; FPS = 24
S = json.load(open(os.path.join(HERE, 'shots.json'))); SHOTS = S['shots']; END = S['end']
f = lambda t: int(round(t*FPS)) + 1
ap = argparse.ArgumentParser(); ap.add_argument('--preview', action='store_true'); ap.add_argument('--force', action='store_true')
ap.add_argument('--jobs', type=int, default=os.cpu_count()); a = ap.parse_args()
tag = 'preview' if a.preview else 'final'
frames = os.path.join(HERE, 'out', 'frames_' + tag); os.makedirs(frames, exist_ok=True)
env = dict(os.environ, FPS=str(FPS), SAMPLES='4' if a.preview else '6', RW='640' if a.preview else '1280', RH='360' if a.preview else '720')
cache_file = os.path.join(frames, 'cache.json'); cache = json.load(open(cache_file)) if os.path.exists(cache_file) else {}
h = hashlib.sha1(open(os.path.join(HERE, 'scene.py'), 'rb').read()).hexdigest()
def need(i):
    lo, hi = f(SHOTS[i][0]), f(SHOTS[i][1])
    return a.force or cache.get(str(i)) != h or not all(os.path.exists(os.path.join(frames, f'f_{n:04d}.png')) for n in range(lo, hi+1))
def run(i):
    lo, hi = f(SHOTS[i][0]), f(SHOTS[i][1]); print(f'shot {i+1}: frames {lo}-{hi}', flush=True)
    subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=dict(env, FRAMES=f'{lo}-{hi}'), check=True, stdout=subprocess.DEVNULL)
    return i
todo = [i for i in range(len(SHOTS)) if need(i)]
with ThreadPoolExecutor(a.jobs) as ex:
    for i in ex.map(run, todo): cache[str(i)] = h
json.dump(cache, open(cache_file, 'w'))
subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True, cwd=HERE)
out = os.path.join(HERE, 'out/ch1-preview.mp4' if a.preview else 'ch1.mp4')
vf = ("fade=t=in:d=0.5,fade=t=out:st=%.2f:d=1.2,"
      "drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=16:x=20:y=h-30,"
      "drawtext=text='VASA':fontcolor=0xff0502:fontsize=64:x=(w-text_w)/2:y=h*0.12:enable='between(t,32.72,35.5)',"
      "drawtext=text='Stockholm, 1626':fontcolor=white@0.8:fontsize=28:x=40:y=h*0.1:enable='between(t,34.0,38.8)',format=yuv420p") % (END-1.3)
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'), '-i', os.path.join(HERE, 'mix.wav'),
                '-vf', vf, '-t', str(END), '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k', '-shortest', out], check=True)
print('wrote', out)
