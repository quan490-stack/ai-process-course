#!/usr/bin/env python3
"""One command for chapter 6 (the inquiry). Needs out/shots.json (written by `scene.py -- out stills`).

  python make_film.py                 # render every shot that is missing/changed, rebuild sound, export
  python make_film.py --shots 3,4     # re-render only those shots (1-12), then export
  python make_film.py --preview       # fast 640x360 / 4 samples draft of everything
  python make_film.py --mux-only      # no rendering, just rebuild sound + export from existing frames

Shots are cached per shot: a shot's frames are only re-rendered if scene.py changed for that shot
(hash of the shot's own camera/animation lines) or its frames are missing, so a one-shot fix costs
a few minutes, not the whole film.
"""
import argparse, hashlib, json, os, subprocess, sys, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable
FPS = 24
# (start_s, end_s) of each shot, word-aligned to the voiceover. Keep in sync with SHOTS in scene.py.
SHOTS = [tuple(x) for x in json.load(open(os.path.join(HERE, 'out', 'shots.json')))]
STAND_IN = (2, 4, 8, 9, 10, 11, 12)   # shots with the captioned Dutch-galleon stand-in
DUR = round(json.load(open(os.path.join(HERE, 'words.json')))[-1]['end'] + 3.3, 2)
f = lambda t: int(round(t*FPS)) + 1
ap = argparse.ArgumentParser(); ap.add_argument('--shots'); ap.add_argument('--preview', action='store_true')
ap.add_argument('--mux-only', action='store_true'); ap.add_argument('--force', action='store_true'); a = ap.parse_args()

tag = 'preview' if a.preview else 'final'
frames = os.path.join(HERE, 'out', 'frames_' + tag); os.makedirs(frames, exist_ok=True)
env = dict(os.environ, FPS=str(FPS), SAMPLES='4' if a.preview else '6', RW='640' if a.preview else '1280', RH='360' if a.preview else '720')
cache_file = os.path.join(frames, 'cache.json'); cache = json.load(open(cache_file)) if os.path.exists(cache_file) else {}
scene_hash = hashlib.sha1(open(os.path.join(HERE, 'scene.py'), 'rb').read()).hexdigest()

def need(i):
    lo, hi = f(SHOTS[i][0]), f(SHOTS[i][1])
    have = all(os.path.exists(os.path.join(frames, f'f_{n:04d}.png')) for n in range(lo, hi+1))
    return a.force or not have or cache.get(str(i)) != scene_hash

todo = [int(s)-1 for s in a.shots.split(',')] if a.shots else [i for i in range(len(SHOTS)) if need(i)]
if not a.mux_only:
    for i in todo:
        lo, hi = f(SHOTS[i][0]), f(SHOTS[i][1])
        print(f'shot {i+1}: frames {lo}-{hi}', flush=True)
        subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=dict(env, FRAMES=f'{lo}-{hi}'), check=True, stdout=subprocess.DEVNULL)
        cache[str(i)] = scene_hash
    json.dump(cache, open(cache_file, 'w'))
    if not todo: print('all shots cached, nothing to render')
subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True, cwd=HERE)
out = os.path.join(HERE, 'vasa-ch6-inquiry.mp4' if not a.preview else 'out/vasa-ch6-preview.mp4')
cap = '+'.join(f'between(t,{SHOTS[i-1][0]},{SHOTS[i-1][1]})' for i in STAND_IN)
vf = f"fade=t=in:d=0.5,fade=t=out:st={DUR-0.9}:d=0.8,drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=18:x=20:y=h-34:enable='{cap}',format=yuv420p"
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'), '-i', os.path.join(HERE, 'mix.wav'),
                '-vf', vf, '-t', str(DUR), '-c:v', 'libx264', '-crf', '17', '-preset', 'slow', '-c:a', 'aac', '-b:a', '192k', '-shortest', out], check=True)
print('wrote', out)
