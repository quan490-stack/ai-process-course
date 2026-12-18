#!/usr/bin/env python3
"""Chapter 3 pipeline (preview only until the stills are approved).

  python make_film.py --stills       # (run with the venv python that has bpy) one 640x360 frame per shot -> out/stills + out/sheet.png
  python make_film.py --preview      # 640x360 / 4 samples draft with sound -> out/ch3-preview.mp4
  python make_film.py --final        # 1280x720 (NOT run until approved)
  --shots 3,4  re-render only those shots; --mux-only rebuild sound + export
Shots are cached per shot by a hash of scene.py + words.json."""
import argparse, hashlib, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from shots_words import CUTS, ENDS, END
PY = sys.executable; FPS = 24
f = lambda t: int(round(t*FPS)) + 1
ap = argparse.ArgumentParser()
ap.add_argument('--stills', action='store_true'); ap.add_argument('--preview', action='store_true'); ap.add_argument('--final', action='store_true')
ap.add_argument('--sheet-only', action='store_true'); ap.add_argument('--shots'); ap.add_argument('--mux-only', action='store_true'); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
out = os.path.join(HERE, 'out'); os.makedirs(out, exist_ok=True)
if a.stills:
    d = os.path.join(out, 'stills'); os.makedirs(d, exist_ok=True)
    if not a.sheet_only: subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', d, 'stills'], check=True)
    n = len(CUTS)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-pattern_type', 'glob', '-i', os.path.join(d, 'still_*.png'), '-vf',
        f"drawtext=text='%{{n}}':x=8:y=6:fontcolor=white:fontsize=22:box=1:boxcolor=black@0.6,tile=3x{(n+2)//3}", '-frames:v', '1', os.path.join(out, 'sheet.png')], check=True)
    print('wrote out/sheet.png'); sys.exit(0)
tag = 'final' if a.final else 'preview'
frames = os.path.join(out, 'frames_' + tag); os.makedirs(frames, exist_ok=True)
env = dict(os.environ, FPS=str(FPS), SAMPLES='6' if a.final else '4', RW='1280' if a.final else '640', RH='720' if a.final else '360')
cache_file = os.path.join(frames, 'cache.json'); cache = json.load(open(cache_file)) if os.path.exists(cache_file) else {}
h = hashlib.sha1(open(os.path.join(HERE, 'scene.py'), 'rb').read() + open(os.path.join(HERE, 'words.json'), 'rb').read()).hexdigest()
def need(i):
    lo, hi = f(CUTS[i]), (f(ENDS[i]) - 1 if i < len(CUTS)-1 else f(END))
    return a.force or cache.get(str(i)) != h or not all(os.path.exists(os.path.join(frames, f'f_{n:04d}.png')) for n in range(lo, hi+1))
todo = [int(s)-1 for s in a.shots.split(',')] if a.shots else [i for i in range(len(CUTS)) if need(i)]
if not a.mux_only:
    for i in todo:
        lo, hi = f(CUTS[i]), f(ENDS[i]) - 1 if i < len(CUTS)-1 else f(END)
        print(f'shot {i+1}: frames {lo}-{hi}', flush=True)
        subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=dict(env, FRAMES=f'{lo}-{hi}'), check=True, stdout=subprocess.DEVNULL)
        cache[str(i)] = h; json.dump(cache, open(cache_file, 'w'))
subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True, cwd=HERE)
dst = os.path.join(out, 'ch3-preview.mp4') if not a.final else os.path.join(HERE, 'vasa-ch3.mp4')
vf = (f"fade=t=in:d=0.5,fade=t=out:st={END-0.8:.2f}:d=0.8,"
      "drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=18:x=20:y=h-34:enable='lt(t,3)+between(t,44.4,50)',format=yuv420p")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'), '-i', os.path.join(HERE, 'mix.wav'),
                '-vf', vf, '-t', f'{END:.2f}', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k', '-shortest', dst], check=True)
print('wrote', dst)
