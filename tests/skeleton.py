import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from PIL import Image
from pipeline import skeleton, brief, render, looks, make, richness
T = ["Derive meaningful information from visual inputs", "Algorithms identify common patterns in images", "Accurately detect elements in new images", "Mimic the human brain's ability", "Extends capabilities to specific domains"]
ICONS = ['brain', 'database', 'target']
ICONS = [i for i in ICONS if i in make.ICONSET()] or ['sparkles']
from pipeline import motifs
MN = list(motifs.MOTIFS)
PS = {'filter': {'n': 12, 'keep': 3}, 'curve': {'shape': 'descend'}, 'layers': {'n': 4, 'highlight': 2}, 'split': {'n': 3}, 'cycle': {'n': 4}, 'compare': {'before': [.8, .6, .7], 'after': [.3, .2, .25]}, 'network': {}, 'cluster': {'groups': 2}, 'pipeline': {'n': 3}, 'magnify': {'n': 4}}
rows = []; bad = 0
for layout in brief.LAYOUTS:
    for n, nb in ((3, 3), (4, 4), (4, 3)):
        if layout == 'curve-with-ball' and n < 4: continue
        bt = [0, 1, 2, 3, 3][:n] if nb == 4 else [0, 1, 2, 2][:n]
        b = dict(id='t-%s-%d' % (layout, n), layout=layout, beats=nb, icons=ICONS, texts=[dict(t=T[i], quote_id=0, beat=bt[i]) for i in range(n)])
        st = dict(card_icons=[ICONS[i % len(ICONS)] for i in range(n)], card_motifs=[['bars','dots','wave','nodes','ring'][i%5] for i in range(n)], card_fill='panel', card_stroke='acc', anim='rise', connector='arrow', loop='pulse', accent='sparks', ball='acc', camera=.04)
        mm = MN[len(rows) % len(MN)]; st['hero'] = {'motif': mm, 'icon': ICONS[0], 'p': PS[mm]}
        errs = skeleton.check_style(st, b)
        assert not errs, errs
        spec = dict(id='t-%s-%d' % (layout, n), template='scene', beats=nb, hook=['A question?', 'An answer.'], title='Title', subtitle='Sub', closing='Closing line.', source_name='s', source_url='https://x.y', must_contain=[], yt_title='x', description='x', hashtags=['#a', '#b', '#c'], items=[])
        spec['scene'] = skeleton.build(b, st, 7)
        try:
            from pipeline import scene
            lk = looks.pick(spec['id'], []); scene.validate(spec['scene'], lk['font'], nb)
            tl = render.timeline(lk['bpm'], spec['hook'], nb); v = render.Video(spec, lk, tl)
            try: make.overflow_check(v); ov = 'ok'
            except SystemExit as e: ov = 'FAIL ' + str(e)[:90]
            m = richness.measure(spec, lk, tl); print('%-28s n=%d rich %4.1f %s | %s' % (layout, n, richness.score(m), {k: m[k] for k in ('shapes', 'kinds', 'coverage', 'empty_rows')}, ov))
            rows.append(v.frame(tl['dur'] - .05).convert('RGB').resize((180, 320)))
        except AssertionError as e: bad += 1; print('%-28s n=%d VALIDATE FAIL %s' % (layout, n, str(e)[:160]))
if rows:
    sheet = Image.new('RGB', (180 * 9, 320 * 2))
    for i, im in enumerate(rows[:18]): sheet.paste(im, ((i % 9) * 180, (i // 9) * 320))
    sheet.save('/downloads/skeleton-sheet.png')
print('validate failures', bad)
