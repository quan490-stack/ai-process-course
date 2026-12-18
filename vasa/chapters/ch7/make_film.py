#!/usr/bin/env python3
"""Chapter 7 build.  python make_film.py --stills | --preview (640x360, 4 samples) | --final (not run yet)"""
import argparse, os, subprocess, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable; FPS = 24
ap = argparse.ArgumentParser(); ap.add_argument('--stills', action='store_true'); ap.add_argument('--preview', action='store_true'); ap.add_argument('--final', action='store_true'); a = ap.parse_args()
out = os.path.join(HERE, 'out'); os.makedirs(out, exist_ok=True)
if a.stills:
    d = os.path.join(out, 'stills'); os.makedirs(d, exist_ok=True)
    subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', d, 'stills'], env=dict(os.environ, SAMPLES='6'), check=True)
    subprocess.run(['ffmpeg','-v','error','-y','-framerate','1','-i',os.path.join(d,'still_%02d.png'),'-vf','tile=5x2','-frames:v','1',os.path.join(HERE,'stills_sheet.png')], check=True)
    print('wrote stills_sheet.png')
else:
    tag = 'preview' if a.preview else 'final'
    frames = os.path.join(out, 'frames_' + tag); os.makedirs(frames, exist_ok=True)
    env = dict(os.environ, FPS=str(FPS), SAMPLES='4' if a.preview else '6', RW='640' if a.preview else '1280', RH='360' if a.preview else '720')
    subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', frames, 'anim'], env=env, check=True, stdout=subprocess.DEVNULL)
    subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True, cwd=HERE)
    cuts = json.load(open(os.path.join(frames, 'cuts.json')))
    vf = (f"fade=t=in:d=0.5,fade=t=out:st=41.6:d=0.8,drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=18:x=20:y=h-34:"
          f"enable='between(t,{cuts[2]},{cuts[5]})+gte(t,{cuts[8]})',format=yuv420p")
    dst = os.path.join(HERE, 'out/ch7-preview.mp4' if a.preview else 'ch7.mp4')
    subprocess.run(['ffmpeg','-v','error','-y','-framerate',str(FPS),'-i',os.path.join(frames,'f_%04d.png'),'-i',os.path.join(HERE,'mix.wav'),'-vf',vf,'-t','42.4','-c:v','libx264','-crf','20','-preset','medium','-c:a','aac','-b:a','192k','-shortest',dst], check=True)
    print('wrote', dst)
