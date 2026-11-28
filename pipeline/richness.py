"""Deterministic richness score for scene specs (no model involved): counts what is actually in the scene and measures the rendered final frame.
Calibrated against the hand-built approved-style examples and a deliberately weak scene (see tests/richness.py)."""
import numpy as np
from . import render

SHAPES = ('rect', 'circle', 'line', 'stack', 'bar', 'ring', 'ball', 'sparks', 'icon', 'chip')

def measure(spec, look, tl):
    els = spec['scene']['elements']; n_beats = spec['beats']
    types = {e['type'] for e in els}
    shapes = [e for e in els if e['type'] in SHAPES]
    texts = [e for e in els if e['type'] == 'text']
    per_beat = [sum(1 for e in els if e.get('beat', 0) == b) for b in range(n_beats)]
    v = render.Video(spec, look, tl); S = render.S
    bg = np.asarray(v.bg(), dtype=np.int16)
    im = np.asarray(v.frame(tl['dur'] - .05).convert('RGB'), dtype=np.int16)
    ink = (np.abs(im - bg).sum(2) > 40)[160 * S:520 * S, 14 * S:346 * S]
    H, W = ink.shape; cov = ink.mean()
    rows = ink.reshape(36, H // 36, W).mean((1, 2)) if H % 36 == 0 else np.array_split(ink.mean(1), 36)
    rows = np.array([r.mean() if hasattr(r, 'mean') else r for r in rows])
    cols = np.array([c.mean() for c in np.array_split(ink.mean(0), 12)])
    return dict(shapes=len(shapes), kinds=len(types & set(SHAPES)), icons=sum(1 for e in els if e['type'] == 'icon'),
                motion=int(any(e['type'] == 'ball' for e in els)) + int(any(e.get('anim') == 'draw' for e in els)) + int(any(e.get('loop') for e in els)) + int('camera' in spec['scene']),
                texts=len(texts), min_beat=min(per_beat), coverage=round(float(cov), 3),
                empty_rows=int((rows < 0.004).sum()), empty_cols=int((cols < 0.004).sum()))

def score(m):
    s = 3.0
    s += min(m['shapes'], 10) * 0.3 + min(m['kinds'], 6) * 0.35        # how much is drawn, how varied
    s += min(m['icons'], 3) * 0.25 + min(m['motion'], 3) * 0.5         # named things, things that move
    s += 1.0 if m['min_beat'] >= 2 else 0.0                              # every beat adds something
    s += min(m['coverage'], 0.18) / 0.18 * 1.5                           # ink in the content area
    s -= m['empty_rows'] * 0.25 + m['empty_cols'] * 0.25                 # voids
    if m['texts'] > 6: s -= (m['texts'] - 6) * 0.4                       # text wall
    return max(0.0, min(10.0, round(s, 1)))
