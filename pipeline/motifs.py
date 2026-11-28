"""Hand-drafted illustration motifs for the hero zone (box 316 x 120).
The model picks a motif and its parameters; code draws it. Every shape is computed inside the box, so containment holds by construction.
Stages 0..3 are mapped to the video's beats (3 beats: stages 2 and 3 share the last beat)."""
import random
W, H = 316, 120

def _c(v, lo, hi, d):
    try: v = int(v)
    except Exception: return d
    return max(lo, min(hi, v))

def _frac(v, d):
    try: v = float(v)
    except Exception: return d
    return max(0.05, min(1.0, v))

def _beat(s, nb): return min(s, nb - 1)

def filt(p, ic, nb, r):
    n = _c(p.get('n'), 6, 14, 10); keep = _c(p.get('keep'), 1, max(1, n // 2), 3); E = []
    for i in range(n):
        x = 14 + (i % 4) * 20 + r.uniform(-3, 3); y = 20 + (i // 4) * 24 + r.uniform(-3, 3)
        E.append((0, dict(type='circle', x=round(x, 1), y=round(y, 1), r=6, fill='acc_soft' if i >= keep else 'acc', beat=0, anim='pop', delay=round(i * .04, 2))))
    E.append((1, dict(type='line', pts=[[104, 18], [150, 50], [150, 70], [104, 102]], sw=3, color='sub', beat=1, anim='draw')))
    E.append((1, dict(type='line', pts=[[170, 18], [170, 102]], sw=2, color='sub', dash=True, beat=1, anim='draw')))
    E.append((1, dict(type='icon', name=ic, x=128, y=60, k=.9, color='acc', beat=1, anim='pop')))
    E.append((2, dict(type='line', pts=[[176, 60], [220, 60]], sw=3, color='acc', arrow=True, beat=2, anim='draw')))
    for i in range(keep):
        E.append((2, dict(type='circle', x=240 + (i % 3) * 22, y=44 + (i // 3) * 26, r=8, fill='acc', beat=2, anim='pop', delay=round(i * .1, 2))))
    E.append((3, dict(type='sparks', x=262, y=60, n=6, spread=18, beat=3)))
    return E

def curve(p, ic, nb, r):
    shape = p.get('shape') if p.get('shape') in ('descend', 'rise', 's', 'peak') else 'descend'
    ys = {'descend': [18, 40, 72, 94, 100, 102], 's': [100, 94, 70, 40, 24, 20], 'rise': [100, 90, 76, 58, 38, 18], 'peak': [96, 60, 22, 24, 62, 98]}[shape]
    xs = [30, 80, 130, 180, 230, 280]; pts = [[x, y + r.randint(-2, 2)] for x, y in zip(xs, ys)]
    E = [(0, dict(type='line', pts=[[16, 12], [16, 108], [302, 108]], sw=2, color='sub', beat=0, anim='draw')),
         (0, dict(type='bar', x=22, y=112 - 8, w=60, h=4, value=1, beat=0, anim='draw')),
         (1, dict(type='line', pts=pts, smooth=True, sw=4, color='acc', beat=1, anim='draw', dur=.9)),
         (2, dict(type='ball', pts=pts, at=sorted({0, _beat(1, nb), _beat(2, nb), _beat(3, nb)}) if nb > 3 else [0, 1, 2], r=8)),
         (2, dict(type='circle', x=pts[2][0], y=pts[2][1], r=5, fill='acc_soft', beat=2, anim='pop')),
         (3, dict(type='icon', name=ic, x=284, y=26 if shape != 'rise' else 96, k=.8, color='acc', beat=3, anim='pop')),
         (3, dict(type='sparks', x=pts[-1][0] - 20, y=pts[-1][1] if shape != 'descend' else 90, n=5, spread=12, beat=3))]
    return E

def layers(p, ic, nb, r):
    n = _c(p.get('n'), 3, 5, 4); hi = _c(p.get('highlight'), 0, n - 1, n - 1); E = []
    lw, lh = 130, 18; x0, y0 = 38, 8; pit = min(22, 96 // n)
    for i in range(n):
        y = y0 + i * pit; hl = i == hi
        E.append((0 if i < 2 else 1, dict(type='rect', x=x0 + (i % 2) * 8, y=y, w=lw, h=lh, r=6, fill='glow' if hl else 'panel', stroke='acc' if hl else 'acc_soft', beat=0 if i < 2 else 1, anim='rise', delay=round(i * .08, 2))))
    E.append((0, dict(type='line', pts=[[10, 60], [32, 60]], sw=3, color='acc', arrow=True, beat=0, anim='draw')))
    E.append((2, dict(type='line', pts=[[x0 + lw + 16, y0 + hi * pit + 9], [214, 60]], sw=2, color='acc', arrow=True, beat=2, anim='draw')))
    E.append((2, dict(type='ring', x=254, y=60, r=30, value=_frac(p.get('value'), .75), beat=2, anim='draw')))
    E.append((3, dict(type='icon', name=ic, x=254, y=60, k=.9, color='acc', beat=3, anim='pop')))
    return E

def split(p, ic, nb, r):
    n = _c(p.get('n'), 2, 4, 3); E = [(0, dict(type='circle', x=52, y=60, r=26, fill='panel', stroke='acc', beat=0, anim='pop')), (0, dict(type='icon', name=ic, x=52, y=60, k=.9, color='acc', beat=0, anim='pop'))]
    ys = [60] if n == 1 else [20 + i * (80 / (n - 1)) for i in range(n)]
    for i, y in enumerate(ys):
        y = round(y + r.uniform(-2, 2), 1)
        E.append((1, dict(type='line', pts=[[78, 60], [150, y]], smooth=True, sw=3, color='acc', arrow=True, beat=1, anim='draw', delay=round(i * .1, 2))))
        E.append((1, dict(type='circle', x=170, y=y, r=14, fill='acc_soft', stroke='acc', beat=1, anim='pop', delay=round(i * .1 + .3, 2))))
        E.append((2, dict(type='bar', x=196, y=round(y - 5, 1), w=100, h=10, value=round(.35 + .55 * ((i * 37 + 11) % 10) / 10, 2), beat=2, anim='draw', delay=round(i * .12, 2))))
    E.append((3, dict(type='sparks', x=272, y=60, n=5, spread=14, beat=3)))
    return E

def cycle(p, ic, nb, r):
    import math
    k = _c(p.get('n'), 3, 5, 4); cx, cy, rx, ry = 158, 60, 110, 40; E = []; pts = []
    for i in range(k):
        a = -math.pi / 2 + i * 2 * math.pi / k; pts.append([round(cx + rx * math.cos(a), 1), round(cy + ry * math.sin(a), 1)])
    for i, q in enumerate(pts):
        E.append((0 if i < 2 else 1, dict(type='circle', x=q[0], y=q[1], r=11, fill='panel', stroke='acc', beat=0 if i < 2 else 1, anim='pop', delay=round(i * .1, 2))))
        nx = pts[(i + 1) % k]
        E.append((1, dict(type='line', pts=[[q[0] + (nx[0] - q[0]) * .22, q[1] + (nx[1] - q[1]) * .22], [q[0] + (nx[0] - q[0]) * .78, q[1] + (nx[1] - q[1]) * .78]], sw=2.5, color='acc_soft', arrow=True, beat=1, anim='draw')))
    E.append((2, dict(type='icon', name=ic, x=cx, y=cy, k=1.0, color='acc', beat=2, anim='pop')))
    E.append((2, dict(type='ball', pts=pts + [pts[0]], at=[2, 3] if nb > 3 else [1, 2], r=7)))
    E.append((3, dict(type='sparks', x=cx, y=cy, n=6, spread=26, beat=3)))
    return E

def compare(p, ic, nb, r):
    def vals(key, d):
        v = p.get(key); ok = isinstance(v, list) and 3 <= len(v) <= 5
        return [_frac(x, .5) for x in v] if ok else d
    a = vals('before', [.7, .5, .8, .4]); n = len(a); b = vals('after', [.3, .2, .4, .15][:n]); b = (b + [.3] * n)[:n]; E = []; rh = 80 / n
    for i in range(n):
        y = round(20 + i * rh, 1)
        E.append((0, dict(type='bar', x=12, y=y, w=118, h=10, value=a[i], beat=0, anim='draw', delay=round(i * .1, 2))))
        E.append((2, dict(type='bar', x=186, y=y, w=118, h=10, value=b[i], beat=2, anim='draw', delay=round(i * .1, 2))))
    E.append((0, dict(type='rect', x=8, y=8, w=126, h=4, r=2, fill='sub', beat=0, anim='fade')))
    E.append((1, dict(type='line', pts=[[138, 60], [178, 60]], sw=3, color='acc', arrow=True, beat=1, anim='draw')))
    E.append((1, dict(type='icon', name=ic, x=158, y=36, k=.75, color='acc', beat=1, anim='pop')))
    E.append((3, dict(type='rect', x=182, y=108, w=122, h=4, r=2, fill='acc', beat=3, anim='fade')))
    return E

def network(p, ic, nb, r):
    sz = [_c(p.get('in'), 2, 5, 3), _c(p.get('hidden'), 2, 5, 4), _c(p.get('out'), 1, 3, 2)]; xs = [52, 158, 264]; N = []
    for c, k in enumerate(sz):
        for i in range(k):
            N.append((c, i, xs[c], round(60 + (i - (k - 1) / 2) * min(26, 90 / max(1, k)) + r.uniform(-1.5, 1.5), 1)))
    E = []
    for (c, i, x, y) in N:
        E.append((c if c < 2 else 2, dict(type='circle', x=x, y=y, r=8, fill='panel', stroke='acc' if c == 2 else 'acc_soft', beat=min(c, 1) if c < 2 else 2, anim='pop', delay=round(i * .05, 2))))
    for (c, i, x, y) in N:
        if c < 2:
            for (c2, j, x2, y2) in N:
                if c2 == c + 1 and (i + j) % 2 == 0: E.append((c + 1 if c == 0 else 2, dict(type='line', pts=[[x + 8, y], [x2 - 8, y2]], sw=1.5, color='sub', beat=1 if c == 0 else 2, anim='draw')))
    first = [q for q in N if q[0] == 0][0]; mid = [q for q in N if q[0] == 1][-1]; last = [q for q in N if q[0] == 2][0]
    E.append((3, dict(type='ball', pts=[[first[2], first[3]], [mid[2], mid[3]], [last[2], last[3]]], at=[2, 3] if nb > 3 else [1, 2], r=7)))
    E.append((3, dict(type='icon', name=ic, x=300, y=22, k=.6, color='acc', beat=3, anim='pop')))
    return E

def cluster(p, ic, nb, r):
    g = _c(p.get('groups'), 2, 3, 2); E = []; cols = ['acc', 'txt', 'acc_soft']; cs = [(70, 36), (96, 88), (62, 82)][:g]
    for gi, (cx, cy) in enumerate(cs):
        for i in range(5):
            E.append((0, dict(type='circle', x=round(cx + r.uniform(-30, 30), 1), y=round(cy + r.uniform(-16, 16), 1), r=5, fill=cols[gi], beat=0, anim='pop', delay=round((gi * 5 + i) * .03, 2))))
    E.append((1, dict(type='line', pts=[[34, 112], [96, 62], [150, 8]] if g == 2 else [[110, 8], [120, 60], [100, 112]], smooth=True, sw=3, color='acc', dash=True, beat=1, anim='draw')))
    E.append((2, dict(type='circle', x=232, y=60, r=34, fill='panel', stroke='acc', beat=2, anim='pop')))
    E.append((2, dict(type='icon', name=ic, x=232, y=60, k=1.0, color='acc', beat=2, anim='pop')))
    E.append((2, dict(type='line', pts=[[168, 60], [194, 60]], sw=3, color='acc', arrow=True, beat=2, anim='draw')))
    E.append((3, dict(type='circle', x=290, y=26, r=6, fill='txt', beat=3, anim='pop')))
    E.append((3, dict(type='sparks', x=232, y=60, n=6, spread=30, beat=3)))
    return E

def pipeline(p, ic, nb, r):
    n = _c(p.get('n'), 3, 4, 3); bw = 58 if n == 4 else 72; gap = (308 - n * bw) / (n - 1) if n > 1 else 0; E = []; mid = []
    for i in range(n):
        x = round(4 + i * (bw + gap), 1); cen = n // 2 if n == 3 else 2; hl = i == (1 if n == 3 else 2)
        E.append((0 if i < 2 else 1, dict(type='rect', x=x, y=38, w=bw, h=44, r=8, fill='glow' if hl else 'panel', stroke='acc' if hl else 'acc_soft', beat=0 if i < 2 else 1, anim='rise', delay=round(i * .1, 2))))
        mid.append([round(x + bw / 2, 1), 60])
        if hl: E.append((1, dict(type='icon', name=ic, x=round(x + bw / 2, 1), y=60, k=.95, color='acc', beat=1, anim='pop')))
        if i < n - 1: E.append((1, dict(type='line', pts=[[round(x + bw + 3, 1), 60], [round(x + bw + gap - 3, 1), 60]], sw=2.5, color='acc', arrow=True, beat=1, anim='draw')))
    E.append((0, dict(type='bar', x=8, y=14, w=40, h=6, value=1, beat=0, anim='draw')))
    E.append((2, dict(type='ball', pts=mid, at=[2, 3] if nb > 3 else [1, 2], r=8)))
    E.append((2, dict(type='bar', x=4, y=100, w=308, h=6, value=_frac(p.get('value'), .8), beat=2, anim='draw')))
    E.append((3, dict(type='sparks', x=mid[-1][0], y=38, n=5, spread=12, beat=3)))
    return E

def magnify(p, ic, nb, r):
    E = [(0, dict(type='stack', x=16, y=14, w=64, h=62, n=_c(p.get('n'), 3, 5, 4), fill='panel', stroke='acc_soft', beat=0, anim='rise')),
         (0, dict(type='rect', x=94, y=10, w=3, h=100, r=1, fill='sub', beat=0, anim='fade')),
         (1, dict(type='circle', x=150, y=60, r=26, stroke='acc', beat=1, anim='pop')),
         (1, dict(type='line', pts=[[169, 79], [186, 98]], sw=5, color='acc', beat=1, anim='draw')),
         (1, dict(type='icon', name=ic, x=150, y=60, k=.8, color='acc', beat=1, anim='pop')),
         (2, dict(type='line', pts=[[196, 50], [236, 40]], sw=2, color='acc_soft', arrow=True, beat=2, anim='draw'))]
    for i, (x, y, rr) in enumerate([(256, 34, 12), (286, 70, 8), (246, 90, 6)]): E.append((2, dict(type='circle', x=x, y=y, r=rr, fill='acc' if i == 0 else 'acc_soft', beat=2, anim='pop', delay=round(i * .1, 2))))
    E.append((3, dict(type='sparks', x=256, y=34, n=6, spread=18, beat=3)))
    return E

MOTIFS = {'filter': filt, 'curve': curve, 'layers': layers, 'split': split, 'cycle': cycle, 'compare': compare, 'network': network, 'cluster': cluster, 'pipeline': pipeline, 'magnify': magnify}
DOC = {
 'filter': 'many items go through a filter and only a few come out. p: n (6-14 items), keep (1..n/2 survivors). Use for: selection, cleaning, detection, search.',
 'curve': 'axes with a curve drawn and a ball travelling along it. p: shape = descend | rise | s | peak. Use for: learning, error falling, growth, training.',
 'layers': 'stacked layers with one highlighted, feeding a result ring. p: n (3-5 layers), highlight (layer index), value (0.1-1). Use for: stages, depth, models with parts.',
 'split': 'one source splits into branches each with a bar. p: n (2-4 branches). Use for: one thing becoming several, categories, distribution.',
 'cycle': 'nodes round a loop with a ball going round the icon. p: n (3-5 nodes). Use for: feedback, repeat, iterate, continuous improvement.',
 'compare': 'two groups of bars, before and after. p: before (3-5 values 0.1-1), after (same count, values 0.1-1). Use for: improvement, difference, cost, speed.',
 'network': 'three columns of connected nodes with a ball going through. p: in (2-5), hidden (2-5), out (1-3). Use for: neural nets, connections, inputs to outputs.',
 'cluster': 'scattered coloured points with a dashed boundary, then a result circle. p: groups (2-3). Use for: classifying, grouping, patterns in data.',
 'pipeline': 'boxes in a row, the middle one with the icon, a ball moves through, bar below. p: n (3-4 boxes), value (0.1-1). Use for: processing steps, conversion, production.',
 'magnify': 'a document stack, a magnifying lens, and found dots. p: n (3-5 documents). Use for: finding, understanding text, retrieval, reading.',
}

def make(name, p, ic, nb, seed):
    """Elements in box coordinates, with beats mapped from stages."""
    r = random.Random(seed); out = []
    for stage, el in MOTIFS[name](p if isinstance(p, dict) else {}, ic, nb, r):
        el = dict(el); el['beat'] = _beat(stage, nb) if 'beat' in el else el.get('beat', 0); out.append(el)
    for el in out:
        if el['type'] == 'ball': el['at'] = [min(a, nb - 1) for a in el['at']]
    return out
