#!/usr/bin/env python3
"""Make the story readable on screen, in post (no re-render).

  python overlay.py <chapter_dir> <in.mp4> <out.mp4> [--title "4 | THE TEST"]

Reads <chapter_dir>/words.json (word timings from the voiceover) and <chapter_dir>/beats.json:
  {"title": "4 | THE TEST",
   "beats": [{"at": "thirty", "tag": "THE STABILITY TEST", "text": "30 MEN", "sub": "run across the deck", "accent": true, "dur": 2.8}]}
Each beat shows a big key-fact card on the word `at` (first unused match, in order).
Always adds word-timed captions at the bottom and a short chapter title card at the start.
"""
import json, os, re, subprocess, sys, argparse

ap = argparse.ArgumentParser(); ap.add_argument('chapter'); ap.add_argument('src'); ap.add_argument('dst'); ap.add_argument('--title'); ap.add_argument('--no-captions', action='store_true')
a = ap.parse_args()
words = [w for w in json.load(open(os.path.join(a.chapter, 'words.json'))) if not w['text'].startswith('[')]
cfg = json.load(open(os.path.join(a.chapter, 'beats.json'))) if os.path.exists(os.path.join(a.chapter, 'beats.json')) else {'beats': []}
title = a.title or cfg.get('title')
probe = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration', '-of', 'json', a.src], capture_output=True, text=True).stdout
info = json.loads(probe); W = info['streams'][0]['width']; H = info['streams'][0]['height']; DUR = float(info['format']['duration'])

def ts(t):
    t = max(t, 0); h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f'{h}:{m:02d}:{s:05.2f}'
def esc(s): return s.replace('\\', '').replace('{', '(').replace('}', ')').replace('\n', '\\N')

cap_sz, card_sz, tag_sz, sub_sz = int(H*0.052), int(H*0.115), int(H*0.04), int(H*0.058)
mx = int(W*0.05)
RED = '&H0B0BFF&'      # ASS is BGR: this is red
hdr = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter,{cap_sz},&H00FFFFFF,&H000000FF,&H99000000,&H66000000,0,0,0,0,100,100,0,0,3,{max(2,H//150)},0,2,{mx},{mx},{int(H*0.115)},1
Style: Card,Inter Display,{card_sz},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,1,0,1,{max(2,H//200)},{max(1,H//250)},7,{mx},{mx},{int(H*0.09)},1
Style: CardRed,Inter Display,{card_sz},{RED},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,1,0,1,{max(2,H//200)},{max(1,H//250)},7,{mx},{mx},{int(H*0.09)},1
Style: Tag,Inter,{tag_sz},&H00AAAAAA,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,4,0,1,{max(1,H//300)},0,7,{mx},{mx},{int(H*0.055)},1
Style: TagRed,Inter,{tag_sz},{RED},&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,4,0,1,{max(1,H//300)},0,7,{mx},{mx},{int(H*0.055)},1
Style: Sub,Inter,{sub_sz},&H00DDDDDD,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,{max(1,H//300)},0,7,{mx},{mx},{int(H*0.23)},1
Style: Title,Inter Display,{int(H*0.09)},&H00FFFFFF,&H000000FF,&H00000000,&H00000000,-1,0,0,0,100,100,6,0,1,{max(2,H//200)},0,5,{mx},{mx},0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
ev = []
fade = lambda a_, b_: f'{{\\fad({a_},{b_})}}'
if title:
    ev.append(f'Dialogue: 2,{ts(0.15)},{ts(2.3)},Title,,0,0,0,,{fade(300,500)}{esc(title)}')
if not a.no_captions:   # word-timed captions: chunks of up to 7 words, breaking at sentence ends / pauses
    chunk = []; chunks = []
    for i, w in enumerate(words):
        chunk.append(w)
        gap = (words[i+1]['start'] - w['end']) if i+1 < len(words) else 9
        if len(chunk) >= 7 or re.search(r'[.!?]$', w['text']) or gap > 0.45: chunks.append(chunk); chunk = []
    if chunk: chunks.append(chunk)
    for k, c in enumerate(chunks):
        s, e = c[0]['start'], c[-1]['end'] + 0.35
        if k+1 < len(chunks): e = min(e, chunks[k+1][0]['start'] - 0.02)   # never stack two caption lines
        ev.append(f'Dialogue: 0,{ts(s)},{ts(e)},Cap,,0,0,0,,{esc(" ".join(w["text"] for w in c))}')
# key-fact cards
norm = lambda t: re.sub(r'[^a-z0-9]', '', t.lower())
pos = 0
for b in cfg['beats']:
    hit = next((i for i in range(pos, len(words)) if norm(words[i]['text']) == norm(b['at'])), None)
    if hit is None: print('WARNING: word not found for beat', b['at']); continue
    pos = hit + 1
    s = words[hit]['start']; e = min(s + b.get('dur', 2.8), DUR)
    st = 'CardRed' if b.get('accent') else 'Card'
    if b.get('tag'): ev.append(f'Dialogue: 1,{ts(s)},{ts(e)},{"TagRed" if b.get("accent") else "Tag"},,0,0,0,,{fade(200,300)}{esc(b["tag"])}')
    ev.append(f'Dialogue: 1,{ts(s)},{ts(e)},{st},,0,0,0,,{fade(200,300)}{esc(b["text"])}')
    if b.get('sub'): ev.append(f'Dialogue: 1,{ts(s)},{ts(e)},Sub,,0,0,0,,{fade(200,300)}{esc(b["sub"])}')
ass = os.path.splitext(a.dst)[0] + '.ass'
open(ass, 'w').write(hdr + '\n'.join(ev) + '\n')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', a.src, '-vf', f"subtitles={ass.replace(':', '\\:')}", '-c:v', 'libx264', '-crf', '17', '-c:a', 'copy', a.dst], check=True)
print('wrote', a.dst, f'({len(ev)} events)')
