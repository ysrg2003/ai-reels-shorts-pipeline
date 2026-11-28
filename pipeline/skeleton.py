"""Layout skeletons: CODE places every card, connector, marker and ball so the 370 px content area is always filled and nothing overlaps.
The model (stage 2) chooses only the per-video style inside the skeleton: which icon sits on which card, colours, entrance animation, connector style, loop motion, accent, camera.
Geometry is jittered from a seed (card widths, side, row heights), so skeletons differ per video and per attempt. Brief texts are placed verbatim."""
import json, random, math

Y0, Y1 = 164, 504            # usable band inside the safe area y158..528
FILLS = ('panel', 'glow'); STROKES = ('acc', 'acc_soft', 'glow', 'sub')
ANIMS = ('rise', 'pop', 'slide-left', 'fade'); CONNS = ('arrow', 'dash', 'curve'); LOOPS = ('pulse', 'float', 'none')
MOTIFS = ('bars', 'dots', 'wave', 'nodes', 'ring', 'none')
ACCENTS = ('sparks', 'none'); BALLS = ('acc', 'txt')

STYLE_SYSTEM = """STAGE 2 of 2: choose the STYLE of a scene whose geometry is already fixed by code. You do not place anything; you only choose from these closed lists. Return ONE JSON object, nothing else.
Keys (all validated by code):
- "card_icons": a list with exactly N icon names, one per card in order, each chosen from the brief icons, picking the icon that best matches that card's text.
- "card_motifs": a list with exactly N small drawn diagrams, one per card, each one of %s (bars = comparison or growth, dots = data points or a grid, wave = a signal or sequence, nodes = a network or connections, ring = a share or progress, none). Pick what illustrates that card's text; wide cards show it, narrow cards ignore it.
- "card_fill": one of %s. "card_stroke": one of %s.
- "anim": entrance animation, one of %s.
- "connector": one of %s. "loop": motion on the icons, one of %s.
- "accent": one of %s (sparks on the last card). "ball": ball colour, one of %s.
- "camera": slow zoom, a number from 0 to 0.04.
Choose a coherent look that fits the topic and differs from a plain default; every value must come from the lists. Nothing else is allowed in the JSON.""" % (MOTIFS, FILLS, STROKES, ANIMS, CONNS, LOOPS, ACCENTS, BALLS)

def style_prompt(b):
    n = len(b['texts'])
    cards = [o['t'] for o in sorted(b['texts'], key=lambda o: o['beat'])]
    return 'Layout (fixed by code): %s. N = %d cards in order: %s. Brief icons: %s.\n' % (b['layout'], n, json.dumps(cards), json.dumps(b['icons']))

def check_style(s, b):
    e = []; n = len(b['texts'])
    if not isinstance(s, dict): return ['style must be a JSON object']
    ci = s.get('card_icons')
    if not (isinstance(ci, list) and len(ci) == n and all(i in b['icons'] for i in ci)): e.append('card_icons must be a list of exactly %d names from %s; you gave %s' % (n, b['icons'], json.dumps(ci)[:80]))
    cm = s.get('card_motifs')
    if not (isinstance(cm, list) and len(cm) == n and all(m in MOTIFS for m in cm)): e.append('card_motifs must be a list of exactly %d values from %s; you gave %s' % (n, MOTIFS, json.dumps(cm)[:80]))
    for k, allowed in (('card_fill', FILLS), ('card_stroke', STROKES), ('anim', ANIMS), ('connector', CONNS), ('loop', LOOPS), ('accent', ACCENTS), ('ball', BALLS)):
        if s.get(k) not in allowed: e.append('%s must be one of %s; you gave %s' % (k, allowed, json.dumps(s.get(k))[:30]))
    c = s.get('camera')
    if not (isinstance(c, (int, float)) and not isinstance(c, bool) and 0 <= c <= .04): e.append('camera must be a number 0..0.04')
    return e

def motif(kind, x, y, w, h, bt, rng):
    """Small diagram in the box (x,y,w,h). Pure geometry, every element inside the box."""
    E = []
    if kind == 'bars':
        k = 4; bw = (w - 6 * (k - 1)) / k; hs = sorted(rng.sample((.3, .45, .6, .8, 1.0), k))
        for i in range(k):
            bh = (h - 4) * hs[i]; E.append(dict(type='rect', x=round(x + i * (bw + 6)), y=round(y + h - bh), w=round(bw), h=round(bh), r=3, fill='acc' if i == k - 1 else 'acc_soft', beat=bt, anim='rise', delay=.08 * i))
    elif kind == 'dots':
        for r_ in range(3):
            for c_ in range(3):
                hi = (r_ + c_) % 3 == 0
                E.append(dict(type='circle', x=round(x + w * (c_ + .5) / 3), y=round(y + h * (r_ + .5) / 3), r=4 if hi else 3, fill='acc' if hi else 'acc_soft', beat=bt, anim='pop', delay=.05 * (r_ * 3 + c_)))
    elif kind == 'wave':
        pts = [[round(x + w * i / 5), round(y + h / 2 + (h * .32) * math.sin(i * 1.25 + rng.random()))] for i in range(6)]
        E.append(dict(type='line', pts=pts, smooth=True, sw=3, color='acc', beat=bt, anim='draw', dur=.7))
    elif kind == 'nodes':
        P = [(x + w * .2, y + h * .75), (x + w * .5, y + h * .22), (x + w * .8, y + h * .7)]
        E.append(dict(type='line', pts=[[round(a), round(b)] for a, b in P], sw=2, color='acc_soft', beat=bt, anim='draw', dur=.6))
        for i, (a, b) in enumerate(P): E.append(dict(type='circle', x=round(a), y=round(b), r=6 if i == 1 else 5, fill='acc', beat=bt, anim='pop', delay=.1 * i))
    elif kind == 'ring':
        r_ = min(w, h) / 2 - 2; E.append(dict(type='ring', x=round(x + w / 2), y=round(y + h / 2), r=round(r_), value=round(rng.choice((.6, .7, .8, .9)), 2), color='acc', stroke='glow', beat=bt, anim='draw', dur=.7))
    return E

def _rows(n, weights, gap=22):
    tot = Y1 - Y0 - gap * (len(weights) - 1); sw = sum(weights); y = Y0; out = []
    for w in weights:
        h = tot * w / sw; out.append((y, h)); y += h + gap
    return out

def _cards(layout, n, rng):
    """Return (cards, extras). card = (x, y, w, h, icon_inside). extras = dict used by build."""
    C = []; ex = {}
    if layout == 'vertical-flow':
        for (y, h) in _rows(n, [1] * n, 28):
            w = rng.choice((262, 280, 298, 318)); x = rng.choice((14, 346 - w, 180 - w / 2)); C.append((x, y, w, h, True))
    elif layout == 'side-by-side-then-result':
        pat = {3: [2, 1], 4: [2, 1, 1], 5: [2, 1, 2]}[n]; wts = {3: [1, 1.3], 4: [1, 1.2, .9], 5: [1, 1.1, 1]}[n]
        for (y, h), k in zip(_rows(n, wts, 30), pat):
            if k == 2:
                w = rng.choice((156, 160)); gap = 332 - 2 * w
                C += [(14, y, w, h, False), (14 + w + gap, y, w, h, False)]
            else:
                w = rng.choice((286, 304, 332)); C.append((180 - w / 2, y, w, h, True))
    elif layout == 'before-after':
        a = rng.choice([x for x in (n // 2, (n + 1) // 2) if x >= 1]); cols = [(14, a), (190, n - a)]
        for x, k in cols:
            for (y, h) in _rows(k, [1] * k, 16): C.append((x, y, 156, h, False))
        ex['divider'] = True
    elif layout == 'stack-and-search':
        w = rng.choice((190, 198)); x = 346 - w
        for (y, h) in _rows(n, [1] * n, 14): C.append((x, y, w, h, True))
        ex['stack'] = (16, Y0 + 24, 76, rng.choice((190, 210)))
    elif layout == 'radial':
        if n == 3: spots = [(180 - 100, Y0, 200, 84), (14, 424, 160, 80), (186, 424, 160, 80)]; ex['ring'] = (180, 326, 44)
        elif n == 4: spots = [(14, 250, 160, 112), (186, 250, 160, 112), (14, 380, 160, 124), (186, 380, 160, 124)]; ex['ring'] = (180, 204, 32)
        else: spots = [(14, 250, 160, 84), (186, 250, 160, 84), (30, 346, 300, 66), (14, 424, 160, 80), (186, 424, 160, 80)]; ex['ring'] = (180, 204, 32)
        for (x, y, w, h) in spots: C.append((x, y, w, h, w >= 200))
    else:  # curve-with-ball
        pts = []; rows = _rows(n, [1] * n, 10)
        xs = [78, 282, 78, 282, 78] if rng.random() < .5 else [282, 78, 282, 78, 282]
        for k, (y, h) in enumerate(rows):
            cx, cy = xs[k], y + h / 2; w = 160; x = 346 - w if cx < 180 else 14
            C.append((x, y + 4, w, h - 8, False)); pts.append((cx, cy))
        ex['curve'] = [(p[0], p[1]) for p in pts]
    return C, ex

def build(b, st, seed):
    from . import render, looks, scene as scn
    from PIL import Image, ImageDraw
    probe = ImageDraw.Draw(Image.new('RGB', (8, 8))); ff_ = looks.pick(b['id'], [])['font']
    rng = random.Random(seed); n = len(b['texts']); layout = b['layout']
    order = sorted(b['texts'], key=lambda o: o['beat'])
    C, ex = _cards(layout, n, rng); els = []
    K = 316 / 332.0; mx = lambda x: 22 + (x - 14) * K   # keep 22 px side margins so the slow zoom never touches the edge
    C = [(mx(x), y, w * K, h, ic) for (x, y, w, h, ic) in C]
    if 'stack' in ex: a, b_, c, d = ex['stack']; ex['stack'] = (mx(a), b_, c * K, d)
    if 'ring' in ex: a, b_, c = ex['ring']; ex['ring'] = (mx(a), b_, c)
    if 'curve' in ex: ex['curve'] = [(mx(a), b_) for a, b_ in ex['curve']]
    fill, stroke = st['card_fill'], st['card_stroke']
    an = st['anim']; beats = [o['beat'] for o in order]
    centers = [(x + (30 if ic else w / 2), y + h / 2) for (x, y, w, h, ic) in C]
    # connectors
    if layout not in ('before-after',):
        pts_all = ex.get('curve')
        if pts_all:
            els.append(dict(type='line', pts=[[round(a), round(c)] for a, c in pts_all], smooth=True, sw=4, color='acc_soft', beat=beats[0], anim='draw', dur=.9))
        else:
            for k in range(1, n):
                if layout == 'stack-and-search': break
                (x0, y0, w0, h0, _), (x1, y1, w1, h1, _) = C[k - 1], C[k]
                if layout == 'radial': break
                if y1 >= y0 + h0 + 6: a = (x0 + w0 / 2, y0 + h0 + 3); b2 = (x1 + w1 / 2, y1 - 3)
                elif x1 > x0: a = (x0 + w0 + 3, y0 + h0 / 2); b2 = (x1 - 3, y1 + h1 / 2)
                else: a = (x0 - 3, y0 + h0 / 2); b2 = (x1 + w1 + 3, y1 + h1 / 2)
                m = ((a[0] + b2[0]) / 2, (a[1] + b2[1]) / 2)
                if st['connector'] == 'curve': pts = [a, (m[0] + 18, m[1]), b2]; sm = True
                elif st['connector'] == 'dash': pts = [a, ((a[0] * 2 + b2[0]) / 3, (a[1] * 2 + b2[1]) / 3), ((a[0] + b2[0] * 2) / 3, (a[1] + b2[1] * 2) / 3), b2]; sm = False
                else: pts = [a, b2]; sm = False
                els.append(dict(type='line', pts=[[round(p[0]), round(p[1])] for p in pts], smooth=sm, sw=3, color='acc', arrow=True, beat=beats[k], anim='draw', dur=.5, **({'dash': True} if st['connector'] == 'dash' else {})))
    if 'ring' in ex:
        rx, ry, rr = ex['ring']
        els.append(dict(type='ring', x=rx, y=ry, r=rr, value=.75, color='acc', stroke='glow', beat=beats[0], anim='draw', dur=.9))
        els.append(dict(type='icon', name=b['icons'][0], x=rx, y=ry, k=1.3, color='acc', beat=beats[0], anim='pop', **({'loop': st['loop']} if st['loop'] != 'none' else {})))
        if n == 3:  # hero art: an outer orbit with six nodes around the hero icon
            R = rr + 20
            els.append(dict(type='circle', x=rx, y=ry, r=R, stroke='glow', beat=beats[0], anim='fade'))
            for q in range(6):
                a_ = q * math.pi / 3 + rng.random() * .4
                els.append(dict(type='circle', x=round(rx + R * math.cos(a_)), y=round(ry + R * math.sin(a_)), r=4 if q % 2 else 3, fill='acc' if q % 2 else 'acc_soft', beat=beats[0], anim='pop', delay=.08 * q))
        for k, (x, y, w, h, _) in enumerate(C):
            if n > 3 and k > 1: break
            cx, cy = x + w / 2, y + h / 2; dx, dy = rx - cx, ry - cy; d = math.hypot(dx, dy) or 1
            # from the ring edge to the card edge along the centre line
            ta = min((w / 2 + 4) / abs(dx) if dx else 9e9, (h / 2 + 4) / abs(dy) if dy else 9e9)
            a = (cx + dx * ta, cy + dy * ta); r2 = (rx - dx / d * (rr + 4), ry - dy / d * (rr + 4))
            els.append(dict(type='line', pts=[[round(a[0]), round(a[1])], [round(r2[0]), round(r2[1])]], sw=2, color='acc_soft', dash=False, beat=beats[k], anim='draw', dur=.5))
    if 'stack' in ex:
        sx, sy, sw_, sh = ex['stack']
        els.append(dict(type='stack', x=sx, y=sy, w=sw_, h=sh, n=4, fill=fill, stroke=stroke, beat=beats[0], anim='rise'))
        lx, ly = round(sx + sw_ / 2 + 10), round(sy + sh + 62)   # magnifier: a drawn lens with the hero icon inside, handle to the lower right
        els.append(dict(type='circle', x=lx, y=ly, r=26, stroke='acc', beat=beats[0], anim='pop'))
        els.append(dict(type='line', pts=[[lx + 19, ly + 19], [lx + 36, ly + 36]], sw=5, color='acc', beat=beats[0], anim='draw', dur=.4))
        els.append(dict(type='icon', name=b['icons'][0], x=lx, y=ly, k=.8, color='acc', beat=beats[0], anim='pop', **({'loop': st['loop']} if st['loop'] != 'none' else {})))
        for k, (x, y, w, h, _) in enumerate(C):
            els.append(dict(type='line', pts=[[sx + sw_ + 26, round(sy + sh / 2)], [x - 4, round(y + h / 2)]], sw=2, color='acc_soft', arrow=True, beat=beats[k], anim='draw', dur=.5))
    if ex.get('divider'):
        ys = [round(Y0 + i * (Y1 - Y0) / 11) for i in range(12)]
        els.append(dict(type='line', pts=[[180, y] for y in ys], sw=2, color='sub', dash=True, beat=beats[0]))
    # cards
    for k, (o, (x, y, w, h, ic)) in enumerate(zip(order, C)):
        bt = o['beat']; x, y, w, h = round(x), round(y), round(w), round(h)
        sk = stroke if not (layout == 'before-after' and x < 100) else 'sub'
        els.append(dict(type='rect', x=x, y=y, w=w, h=h, r=10, fill=fill, stroke=sk, beat=bt, anim=an))
        els.append(dict(type='circle', x=x + w - 11, y=y + 11, r=4, fill='acc', beat=bt, anim='pop'))
        big = h >= 96
        if ic:
            kk = 1.2 if big else 1.0
            els.append(dict(type='icon', name=st['card_icons'][k], x=x + 32, y=round(y + h / 2 - (6 if h >= 70 else 0)), k=kk, color='acc', beat=bt, anim='pop', **({'loop': st['loop']} if st['loop'] != 'none' else {})))
            tx, anchor, mw = x + 58, 'lm', w - 58 - 14
            mot = st['card_motifs'][k] if (w >= 240 and h >= 84 and st['card_motifs'][k] != 'none') else None
            if mot: mw -= 78
        else:
            mot = st['card_motifs'][k] if (h >= 122 and st['card_motifs'][k] != 'none') else None; band = True
            tx, anchor, mw = x + w / 2, 'mm', w - 24
            if h >= 100:
                els.append(dict(type='icon', name=st['card_icons'][k], x=round(x + w / 2), y=y + 19, k=.8, color='acc', beat=bt, anim='pop', **({'loop': st['loop']} if st['loop'] != 'none' else {})))
        ty = (y + h / 2 - (6 if h >= 70 else 0)) if ic else ((y + 36 + y + h - 6 - (36 if mot else 0)) / 2 if h >= 100 else y + h / 2)
        avail = (h - 16) if ic else ((h - 42 - (36 if mot else 0)) if h >= 100 else h - 12)
        sz = None
        for cand in ((13, 12, 11, 10.5) if ic else (12, 11, 10.5, 10)):
            ln = render.wrap(probe, o['t'].strip(), scn.font(ff_, cand, 600), mw)
            if len(ln) <= 3 and len(ln) * cand * 1.25 <= avail: sz = cand; break
        if not sz and mot:  # no room beside the diagram: drop the diagram on this card, give the text the full width
            mot = None; mw = (w - 58 - 14) if ic else (w - 24); avail = (h - 16) if ic else ((h - 42) if h >= 100 else h - 12)
            for cand in ((13, 12, 11, 10.5) if ic else (12, 11, 10.5, 10)):
                ln = render.wrap(probe, o['t'].strip(), scn.font(ff_, cand, 600), mw)
                if len(ln) <= 3 and len(ln) * cand * 1.25 <= avail: sz = cand; break
        assert sz, 'text %r does not fit its card (%d lines) in layout %s: card too small' % (o['t'][:30], len(ln), layout)
        if mot: els += motif(mot, x + w - 84, y + 14, 70, h - 32, bt, rng) if ic else motif(mot, x + 22, y + h - 38, w - 44, 26, bt, rng)
        els.append(dict(type='text', t=o['t'].strip(), x=round(tx), y=round(ty), size=sz, w=600, maxw=round(mw), anchor=anchor, color='txt', beat=bt, anim=an if an != 'slide-left' else 'rise'))
        if h >= 76 and ic: els.append(dict(type='bar', x=x + 58, y=y + h - 14, w=w - 58 - 16, h=5, value=round((k + 1) / n, 2), fill='acc', stroke='glow', beat=bt, anim='draw'))
    # moving ball hops from card to card
    if layout in ('curve-with-ball', 'stack-and-search'):  # only where the ball's path cannot cross text
        bp = ex.get('curve') or [(x + 32, y + h / 2) for (x, y, w, h, _) in C]
        els.append(dict(type='ball', pts=[[round(p[0]), round(p[1])] for p in bp], smooth=bool(ex.get('curve')), at=beats, r=7, color=st['ball'], beat=beats[0]))
    x, y, w, h, _ = C[-1]
    if st['accent'] == 'sparks': els.append(dict(type='sparks', x=round(x + w - 20), y=round(y + 14), n=8, spread=26, color='acc', beat=beats[-1]))
    sc = {'elements': els}
    if st['camera'] > 0: sc['camera'] = {'push': round(float(st['camera']), 3)}
    return sc
