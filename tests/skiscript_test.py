"""Offline test of stage 2 (compose) + build2 + render with a fake router and hand-written script/answer. python3 tests/skiscript_test.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skiscript as ss, skiar
sents = ['Overfitting is undesirable machine learning behavior that occurs when the model gives accurate predictions for training data but not for new data.', 'Data scientists use the training data to build the model.', 'The model captures noise in the dataset.']
scr = dict(quote_ids=[0, 1, 2], idea='A model memorises noise on a training wall, then fails when new data arrives', texts=[dict(t='Model fits training data', quote_id=0, beat=0), dict(t='Model captures dataset noise', quote_id=2, beat=1), dict(t='New data predictions fail', quote_id=0, beat=2)],
           storyboard=dict(hero=[dict(t=1.0, show='A box of training data appears on the left', sound='soft pop'), dict(t=2.0, show='A tight wiggly line draws through the box dots', sound='slide'), dict(t=3.2, show='A new data dot arrives from the right', sound='tick'), dict(t=4.2, show='The line misses the dot, an arrow points to the gap', sound='hit'), dict(t=5.2, show='A model label glows at the top', sound='ping')], cards=[dict(show='dots in a box', sound='tick'), dict(show='a wiggly line', sound='slide'), dict(show='a missed dot', sound='hit')], mood='dark blue and amber, glassy'))
W = lambda **k: dict(why='demo element', **k)
hero = [W(k='shape', shape='diamond', x=200, y=180, w=14, h=14, fill='acc2', t=5.4, fx='pop', beat=4), W(k='shape', shape='ring', x=270, y=170, w=24, h=24, stroke='acc', t=5.6, fx='pop', beat=4), W(k='shape', shape='rect', x=70, y=120, w=90, h=100, fill='dim', stroke='acc', t=1.0, fx='pop', beat=0), W(k='text', text='Training data', x=70, y=60, size=11, c='white', t=1.3, fx='fade', beat=0),
        W(k='line', pts=[[40, 130], [55, 100], [70, 140], [85, 100], [100, 130]], curve=True, w=3, c='acc', t=2.0, fx='draw', beat=1), W(k='shape', shape='circle', x=250, y=90, w=18, h=18, fill='acc2', t=3.2, fx='slide_r', beat=2, glow=True),
        W(k='line', pts=[[110, 130], [180, 150], [236, 100]], w=2.5, c='sub', dash=True, arrow=True, t=4.2, fx='draw', beat=3), W(k='icon', name='target', x=158, y=60, size=26, c='acc', t=5.2, fx='pop', beat=4, loop='pulse'),
        W(k='text', text='New data', x=250, y=60, size=11, c='white', t=3.6, fx='fade', beat=2)]
mini = [[W(k='shape', shape='circle', x=20, y=20, w=8, h=8, fill='acc', t=.1, fx='pop'), W(k='shape', shape='circle', x=35, y=14, w=8, h=8, fill='acc', t=.3, fx='pop'), W(k='line', pts=[[12, 28], [30, 8], [55, 24]], w=2, c='acc2', t=.5, fx='draw')]] * 3
c = dict(scene=hero, mini_scenes=mini, icons=['database', 'bug', 'target'], design=dict(acc='#ffb347', acc2='#38d6ff', bg='#0a0f1d'), sfx=dict(mood='crisp glassy', texture='glass', scale='major_pent', root_st=0, bright=8000, space=.25, density=.8, punch=.7))
errs = ss.check2(c, scr, sents); print('check2:', errs)
if not errs:
    topic = dict(id='t', topic='Overfitting', source_name='Test', source_url='http://x'); d = dict(scr, **c, motif='scene', title='Overfitting', subtitle='Memorising the noise', closing='Models fail on new data.', hook=['a', 'b'])
    sp = ss.build2(topic, d, sents); os.makedirs('/tmp/sc', exist_ok=True); print(skiar.render(sp, '/tmp/sc/t.mp4', keyframes=(285,)).get('sfx_events'))
