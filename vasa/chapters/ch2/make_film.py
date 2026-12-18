#!/usr/bin/env python3
"""Chapter 2 build.   python make_film.py --preview   (640x360, 4 samples, draft with sound)
                      python make_film.py --stills    (one 640x360 frame per shot + contact sheet)
The final 1280x720 render is intentionally NOT run until stills are approved (python make_film.py)."""
import argparse, hashlib, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable; FPS = 24; DUR = 61.6
W = json.load(open(os.path.join(HERE, 'words.json')))['words']
def ws(text, nth=0): return [w['start'] for w in W if w['text'].strip('.,') == text][nth]
CUTS = [0.0, ws('For'), ws('Nobody'), ws('He'), ws('The'), ws('His'), ws('Hybertsson', 2), ws('As'), ws('One'), ws('builder', 1) - 0.12, ws('unlike') - 0.3, DUR]
f = lambda t: int(round(t*FPS)) + 1
ap = argparse.ArgumentParser(); ap.add_argument('--preview', action='store_true'); ap.add_argument('--stills', action='store_true')
ap.add_argument('--mux-only', action='store_true'); ap.add_argument('--force', action='store_true'); a = ap.parse_args()
env = dict(os.environ, FPS=str(FPS))
if a.stills:
    out = os.path.join(HERE, 'out', 'stills'); os.makedirs(out, exist_ok=True)
    subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', out, 'stills'], env=env, check=True)
    subprocess.run([PY, os.path.join(HERE, 'sheet.py'), out, os.path.join(HERE, 'out', 'stills_sheet.png')], check=True); sys.exit()
tag = 'preview' if a.preview else 'final'
frames = os.path.join(HERE, 'out', 'frames_' + tag); os.makedirs(frames, exist_ok=True)
env.update(SAMPLES='4' if a.preview else '6', RW='640' if a.preview else '1280', RH='360' if a.preview else '720')
cache_file = os.path.join(frames, 'cache.json'); cache = json.load(open(cache_file)) if os.path.exists(cache_file) else {}
h = hashlib.sha1(open(os.path.join(HERE, 'scene.py'), 'rb').read()).hexdigest()
def need(i):
    lo, hi = f(CUTS[i]), f(CUTS[i+1]) - 1
    return a.force or cache.get(str(i)) != h or not all(os.path.exists(os.path.join(frames, f'f_{n:04d}.png')) for n in range(lo, hi+1))
if not a.mux_only:
    for i in [i for i in range(len(CUTS)-1) if need(i)]:
        lo, hi = f(CUTS[i]), f(CUTS[i+1]) - 1
        print(f'shot {i+1}: frames {lo}-{hi}', flush=True)
        subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=dict(env, FRAMES=f'{lo}-{hi}'), check=True, stdout=subprocess.DEVNULL)
        cache[str(i)] = h; json.dump(cache, open(cache_file, 'w'))
subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True, cwd=HERE)
out = os.path.join(HERE, 'out', 'vasa-ch2-preview.mp4' if a.preview else 'vasa-ch2.mp4')
vf = (f"fade=t=in:d=0.6,fade=t=out:st={DUR-1.4}:d=1.3,drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=18:x=20:y=h-34:enable='lt(t,4)',format=yuv420p")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'), '-i', os.path.join(HERE, 'mix.wav'),
                '-vf', vf, '-t', str(DUR), '-c:v', 'libx264', '-crf', '20' if a.preview else '17', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k', '-shortest', out], check=True)
print('wrote', out)
