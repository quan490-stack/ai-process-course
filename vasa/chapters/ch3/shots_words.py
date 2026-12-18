"""Single source of truth for cut timing: the word index (in words.json) where each shot starts.
scene.py has the camera moves; make_film.py and sound.py import this for cuts."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
SHOT_WORDS = [0, 10, 22, 35, 43, 63, 70, 87, 95, 112, 125, 134, 149, 164, 171]
WORDS = json.load(open(os.path.join(HERE, 'words.json')))
CUTS = [0.0] + [WORDS[i]['start'] for i in SHOT_WORDS[1:]]
END = WORDS[-1]['end'] + 0.8
ENDS = CUTS[1:] + [END]
