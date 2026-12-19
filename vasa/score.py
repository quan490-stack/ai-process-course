"""Story-matched score bed shared by every chapter.

  import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from score import bed
  m = bed(film_start_s, dur_s, SR)      # mono float array, `dur_s` long, for a chapter starting at film_start_s

Three generated pieces follow the story: A (setup, chapters 0-2), B (tension, 3-5), C (inquiry -> quiet hope, 6-8).
Section boundaries are in music/timeline.json (film seconds); the bed cross-fades over 4 s at each boundary
and fades in/out at the very start/end of the film. Gain is applied by the caller (sound.py) and ducked under the voice.
"""
import json, os, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
TL = json.load(open(os.path.join(HERE, 'music', 'timeline.json')))   # {"sections":[{"track":"a_setup.mp3","start":0,"end":143.6},...], "film_end": ...}
_cache = {}
def _load(name, SR):
    k = (name, SR)
    if k not in _cache:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(HERE, 'music', name), '-ac', '1', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True).stdout
        _cache[k] = np.frombuffer(raw, dtype=np.float32).copy()
    return _cache[k]
def bed(film_start, dur, SR=44100, xf=4.0):
    n = int(dur*SR); out = np.zeros(n); t = film_start + np.arange(n)/SR
    for s in TL['sections']:
        trk = _load(s['track'], SR); L = len(trk)
        pos = ((t - s['start']) * SR).astype(np.int64)
        valid = (t >= s['start'] - xf/2) & (t < s['end'] + xf/2)
        idx = np.clip(pos, 0, L-1)
        g = np.zeros(n)
        g[valid] = 1.0
        g *= np.clip((t - (s['start'] - xf/2)) / xf, 0, 1) if s['start'] > 0 else 1.0     # fade in at a boundary
        g *= np.clip(((s['end'] + xf/2) - t) / xf, 0, 1) if s['end'] < TL['film_end'] else 1.0   # fade out at a boundary
        g *= np.clip(t / 1.5, 0, 1) * np.clip((TL['film_end'] - t) / 3.0, 0, 1)                   # film-level fades
        out += trk[idx] * g
    return out
