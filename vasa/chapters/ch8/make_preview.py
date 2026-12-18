#!/usr/bin/env python3
"""Chapter 8 draft: 640x360, 4 samples, with sound -> out/ch8-preview.mp4  (final render NOT done here)."""
import os, subprocess, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable; FPS = 24
W = json.load(open(os.path.join(HERE, 'words.json'))); END = 2.0 + W[-1]['end'] + 8.0
fr = os.path.join(HERE, 'out', 'frames_preview'); os.makedirs(fr, exist_ok=True)
env = dict(os.environ, FPS=str(FPS), SAMPLES='4', RW='640', RH='360')
n = int(round(END*FPS)) + 1
subprocess.run([PY, '-I', os.path.join(HERE, 'scene.py'), '--', fr, 'anim'], env=env, check=True, stdout=subprocess.DEVNULL)
subprocess.run([PY, '-I', os.path.join(HERE, 'sound.py')], check=True)
vf = f"fade=t=in:d=0.5,fade=t=out:st={END-1.6:.2f}:d=1.4,drawtext=text='Stand-in ship - Poly Haven models (CC0)':fontcolor=white@0.55:fontsize=14:x=14:y=h-26:enable='lt(t,4)',format=yuv420p"
subprocess.run(['ffmpeg','-v','error','-y','-framerate',str(FPS),'-i',os.path.join(fr,'f_%04d.png'),'-i',os.path.join(HERE,'mix.wav'),
  '-vf',vf,'-t',f'{END:.2f}','-c:v','libx264','-crf','20','-preset','fast','-c:a','aac','-b:a','160k','-shortest',os.path.join(HERE,'out','ch8-preview.mp4')], check=True)
print('wrote out/ch8-preview.mp4')
