"""Render the end frame of each hand-written example scene (also the few-shot examples for the drafter) to tests/scenes.png."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from PIL import Image
from pipeline import render, looks, make, scene
ex = json.load(open('topics/scene_examples.json')); out = []
for i, s in enumerate(ex):
    look = looks.pick(s['id'], []); scene.validate(s['scene'], look['font'], s['beats'])
    tl = render.timeline(look['bpm'], s['hook'], s['beats']); v = render.Video(s, look, tl)
    make.overflow_check(v)
    out += [v.frame(tl['items'][1] + .9).resize((360, 640)), v.frame(tl['dur'] - .05).resize((360, 640))]
sheet = Image.new('RGB', (len(out) * 366, 646), 'white')
for k, im in enumerate(out): sheet.paste(im, (3 + k * 366, 3))
sheet.save('tests/scenes.png'); print('ok', len(ex))
