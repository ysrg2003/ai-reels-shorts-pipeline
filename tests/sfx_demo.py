"""Offline SFX demos with HAND-SET palettes (not model output). python3 tests/sfx_demo.py"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skiar, sfx
ns = {'__name__': 'x', '__file__': os.path.abspath(__file__)}; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'skia_demo.py')).read().split('os.makedirs')[0], ns)
PAL = [dict(mood='crisp glassy', texture='glass', scale='major_pent', root_st=0, bright=8000, space=.25, density=.8, punch=.7),
       dict(mood='warm and soft', texture='soft', scale='minor_pent', root_st=-5, bright=4000, space=.35, density=.6, punch=.8),
       dict(mood='digital and sharp', texture='tech', scale='lydian', root_st=3, bright=7000, space=.1, density=1.0, punch=1.0)]
os.makedirs('/tmp/sfxd', exist_ok=True)
for sp, P in zip(ns['SP'], PAL):
    assert not sfx.check(P), sfx.check(P); sp = dict(sp, sfx=P, id='sfx-' + sp['id']); t0 = time.time()
    st = skiar.render(sp, f"/tmp/sfxd/{sp['id']}.mp4", keyframes=()); print(sp['id'], {k: v for k, v in st.items() if k != 'placed'}, round(time.time() - t0, 1), 's')
    json.dump(st.get('placed'), open(f"/tmp/sfxd/{sp['id']}.placed.json", 'w'))
# validator tests
good = PAL[0]
assert sfx.check(dict(good, texture='piano')), 'bad texture must be rejected'
assert sfx.check(dict(good, root_st=20)), 'range'
assert sfx.check(dict(good, density=2)), 'range'
assert sfx.check(good, [good]), 'too close to recent must be rejected'
assert not sfx.check(PAL[1], [good]), 'different palette passes'
print('sfx validator tests passed')
