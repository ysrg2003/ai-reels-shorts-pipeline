"""Offline demo of the free-composition renderer with a hand-written scene (not model output). python3 tests/scene_demo.py -> /tmp/sc/demo.mp4"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skiar, scene2, sfx
W = lambda **k: dict(why='demo element', **k)
HERO = [W(k='shape', shape='rect', x=70, y=150, w=74, h=70, fill='dim', stroke='acc', t=1.0, fx='grow', beat=0),
        W(k='text', text='Training', x=70, y=150, size=12, c='white', t=1.5, fx='fade', beat=0),
        W(k='line', pts=[[115, 120], [150, 70], [200, 62]], curve=True, w=3, c='acc', t=2.0, fx='draw', arrow=True, beat=1),
        W(k='shape', shape='circle', x=235, y=62, w=44, h=44, fill='acc2', glow=True, t=3.0, fx='pop', beat=2, snd='hit'),
        W(k='icon', name='bolt', x=235, y=62, size=24, c='white', t=3.3, fx='pop', beat=2, loop='pulse'),
        W(k='shape', shape='pill', x=245, y=150, w=96, h=34, fill='acc', t=4.0, fx='slide_r', beat=3),
        W(k='text', text='Result', x=245, y=150, size=13, c='white', t=4.5, fx='fade', beat=3),
        W(k='shape', shape='diamond', x=160, y=180, w=22, h=22, fill='acc2', t=5.2, fx='pop', beat=4, loop='float')]
MIN = [[W(k='shape', shape='circle', x=15, y=22, w=10, h=10, fill='acc', t=0.1, fx='pop'), W(k='line', pts=[[22, 22], [52, 12]], w=2, c='acc2', t=.4, fx='draw', arrow=True), W(k='shape', shape='rect', x=54, y=28, w=14, h=10, fill='acc', t=.7, fx='grow')]] * 3
print(scene2.check(HERO, 'hero', lambda t: [], set()), [scene2.check(m, 'mini', None, set()) for m in MIN])
sp = dict(id='demo', look=skiar.make_look('#38d6ff', '#7c5cff', '#0b1020'), motif='scene', mp={}, scene=HERO, title='Demo scene', subtitle='Free primitives', closing='Primitives compose each picture.',
          cards=[dict(t=t, icon='bolt', scene=m) for t, m in zip(('First step happens', 'Then it changes', 'Result appears'), MIN)], source='Source: demo',
          sfx=dict(mood='crisp glassy', texture='glass', scale='major_pent', root_st=0, bright=8000, space=.25, density=.8, punch=.7))
os.makedirs('/tmp/sc', exist_ok=True); print(skiar.render(sp, '/tmp/sc/demo.mp4', keyframes=(60, 120, 200, 285)).get('sfx_events'))
