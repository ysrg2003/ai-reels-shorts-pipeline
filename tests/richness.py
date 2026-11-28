import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import richness, render, looks
paths = sys.argv[1:] or ['topics/scene_examples.json']
for p in paths:
    for e in json.load(open(p)):
        if e.get('template') != 'scene': continue
        lk = looks.pick(e['id'], []); tl = render.timeline(lk['bpm'], e['hook'], e['beats'])
        m = richness.measure(e, lk, tl); print('%-34s %4.1f %s' % (e['id'], richness.score(m), json.dumps(m)))
