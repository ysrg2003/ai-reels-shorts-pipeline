"""Layout smoke test: render the end frame of every template kind (no network, no source check). Writes tests/kinds.png."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from PIL import Image
from pipeline import render, looks, make
base = dict(hook=['Test hook', 'two lines'], title='Layout test', subtitle='every template kind', closing='Closing line goes here.', source_name='Example source')
IT = [dict(head='First point', detail='A short supporting detail that wraps onto two lines maybe.', icon='brain'), dict(head='Second point', detail='Another detail line.', icon='search'),
      dict(head='Third point', detail='Third detail here.', icon='lock'), dict(head='Fourth point', detail='Last detail.', icon='zap')]
specs = {
 'steps': dict(items=IT), 'cards': dict(items=IT[:3]), 'flow': dict(items=IT[:3]), 'loop': dict(items=IT, center='loop'),
 'bars': dict(items=[dict(head='Alpha', value=80, detail='80'), dict(head='Beta', value=45, detail='45'), dict(head='Gamma', value=20, detail='20')]),
 'chips': dict(items=[dict(head='AI', detail='x'), dict(head=' reads', detail='x'), dict(head=' tok', detail='x'), dict(head='ens', detail='Chips split text into pieces.')]),
 'compare': dict(items=[dict(head='Speed', left='Slow and careful', right='Fast and rough'), dict(head='Cost', left='Higher', right='Lower'), dict(head='Use', left='Hard tasks', right='Quick tasks')], columns=['Big model', 'Small model']),
 'bubbles': dict(items=[dict(side='user', detail='Summarize this contract.'), dict(side='ai', detail='Here is a short summary in three bullets.'), dict(side='user', detail='Add the deadlines too.')]),
 'curve': dict(items=IT, curve_label='loss'),
 'bignum': dict(items=[dict(head='75%', detail='of something measured'), dict(head='Point one', detail='detail'), dict(head='Point two', detail='detail')])}
ims = []
for i, (k, extra) in enumerate(specs.items()):
    s = dict(base, id=k, template=k, **extra); look = looks.pick(k + 'x', []); look['motif'] = render.MOTIFS[i % 4]
    tl = render.timeline(look['bpm'], s['hook'], len(s['items'])); v = render.Video(s, look, tl)
    ims.append(v.frame(tl['dur'] - .05).resize((270, 480)))
W = Image.new('RGB', (270 * 5, 480 * 2))
for i, im in enumerate(ims): W.paste(im, ((i % 5) * 270, (i // 5) * 480))
W.save(os.path.join(os.path.dirname(__file__), 'kinds.png')); print('ok', list(specs))
