#!/usr/bin/env python3
"""Chapter 5 pipeline (preview only for now).
  python make_film.py --preview     # 640x360 / 4 samples draft with sound -> out/ch5-preview.mp4
  python make_film.py --stills      # contact sheet of one frame per shot -> out/stills/sheet.png
Shots come from scene.py (cuts keyed to words.json); frames are rendered per shot in parallel processes."""
import argparse, json, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable; FPS = 24; T_END = 52.0
ap = argparse.ArgumentParser(); ap.add_argument('--preview', action='store_true'); ap.add_argument('--stills', action='store_true'); a = ap.parse_args()
out = os.path.join(HERE, 'out'); os.makedirs(os.path.join(out, 'stills'), exist_ok=True)
f = lambda t: int(round(t*FPS)) + 1
if a.stills or not os.path.exists(os.path.join(out, 'stills', 'shots.json')):
    subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', os.path.join(out, 'stills'), 'stills'], check=True, stdout=subprocess.DEVNULL)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-pattern_type', 'glob', '-i', os.path.join(out, 'stills', 'still_*.png'), '-vf', 'scale=640:360,tile=3x4:padding=4:color=black', '-frames:v', '1', os.path.join(out, 'stills', 'sheet.png')], check=True)
if a.preview:
    frames = os.path.join(out, 'frames_preview'); os.makedirs(frames, exist_ok=True)
    env = dict(os.environ, FPS=str(FPS), SAMPLES='4', RW='640', RH='360')
    total = f(T_END); chunks = [(i, min(i+149, total)) for i in range(1, total+1, 150)]
    def run(c):
        subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=dict(env, FRAMES=f'{c[0]}-{c[1]}'), check=True, stdout=subprocess.DEVNULL)
    with ThreadPoolExecutor(4) as ex: list(ex.map(run, chunks))
    subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True)
    vf = ("fade=t=in:d=0.5,fade=t=out:st=51.2:d=0.8,"
          "drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=14:x=16:y=h-28:enable='lt(t,5)',"
          "drawtext=text='Less than a mile - about 1,300 m':fontcolor=white@0.7:fontsize=18:x=(w-text_w)/2:y=h-40:enable='between(t,38.5,43.4)',format=yuv420p")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-framerate', str(FPS), '-i', os.path.join(frames, 'f_%04d.png'), '-i', os.path.join(HERE, 'mix.wav'),
                    '-vf', vf, '-t', str(T_END), '-c:v', 'libx264', '-crf', '20', '-preset', 'fast', '-c:a', 'aac', '-b:a', '160k', '-shortest', os.path.join(out, 'ch5-preview.mp4')], check=True)
    print('wrote out/ch5-preview.mp4')
