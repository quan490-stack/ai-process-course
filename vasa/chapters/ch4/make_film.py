#!/usr/bin/env python3
"""Chapter 4 pipeline.  python make_film.py --preview   (640x360, 4 samples, parallel chunks)
                         python make_film.py             (final 1280x720; NOT run until stills are approved)"""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); FPS = 24
ap = argparse.ArgumentParser(); ap.add_argument('--preview', action='store_true'); ap.add_argument('--jobs', type=int, default=4); a = ap.parse_args()
words = json.load(open(os.path.join(HERE, 'words.json'))); END = words[-1]['start'] + 1.0; NF = int(round(END*FPS)) + 1
tag = 'preview' if a.preview else 'final'; frames = os.path.join(HERE, 'out', 'frames_' + tag); os.makedirs(frames, exist_ok=True)
env = dict(os.environ, FPS=str(FPS), SAMPLES='4' if a.preview else '6', RW='640' if a.preview else '1280', RH='360' if a.preview else '720', OMP_NUM_THREADS='1')
step = -(-NF // a.jobs); chunks = [(i, min(i+step-1, NF)) for i in range(1, NF+1, step)]
def run(c):
    return subprocess.run([sys.executable, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=dict(env, FRAMES=f'{c[0]}-{c[1]}'), stdout=subprocess.DEVNULL).returncode
with ThreadPoolExecutor(a.jobs) as ex: assert all(r == 0 for r in ex.map(run, chunks))
subprocess.run([sys.executable, '-I', os.path.join(HERE, 'sound.py')], check=True, cwd=HERE)
out = os.path.join(HERE, 'out/vasa-ch4-preview.mp4' if a.preview else 'vasa-ch4.mp4')
vf = (f"fade=t=in:d=0.5,fade=t=out:st={END-0.8:.2f}:d=0.8,"
      "drawtext=text='Stand-in ship and stand-in men (lanterns) - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=16:x=16:y=h-30:enable='lt(t,12)',format=yuv420p")
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'), '-i', os.path.join(HERE, 'mix.wav'),
                '-vf', vf, '-t', f'{END:.2f}', '-c:v', 'libx264', '-crf', '20', '-preset', 'medium', '-c:a', 'aac', '-b:a', '192k', '-shortest', out], check=True)
print('wrote', out)
