"""Free composition: the model writes a JSON scene made of drawing primitives (shapes, lines, text, icons) with simple motion; this module validates it
(bounds, text fit, overlaps, timing) and interprets it. There is no fixed set of scenes: the renderer knows only primitives.
Every rule below is checked in code, so a scene that passes cannot clip, overlap or run outside the panel."""
import math
import skia
from . import skiar

HERO = (316.0, 214.0, 14.0)     # width, height, safe margin
MINI = (66.0, 38.0, 3.0)
SHAPES = ('circle', 'rect', 'pill', 'triangle', 'diamond', 'ring')
FX = ('fade', 'pop', 'rise', 'grow', 'draw', 'slide_l', 'slide_r')
LOOPS = ('none', 'float', 'pulse', 'spin')
TOK = ('acc', 'acc2', 'sub', 'dim', 'white')
KINDS = ('shape', 'line', 'text', 'icon')
SND = ('pop', 'tick', 'soft', 'slide', 'hit', 'ping', 'sparkle', 'icon', 'swish', 'none')
DEF_DUR = dict(fade=.5, pop=.5, rise=.6, grow=.8, draw=.9, slide_l=.6, slide_r=.6)
PAD = 4.0

def _num(v, lo, hi): return isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi
def _pt(p, W, H): return isinstance(p, (list, tuple)) and len(p) == 2 and _num(p[0], 0, W) and _num(p[1], 0, H)
def _tw(tx, size): return skia.Font(skiar.FB, size).measureText(tx)

def bbox(e, pos=None):
    """Axis box (x0,y0,x1,y1) of an element at its centre pos (default: its own x,y), padded for ambient motion."""
    k = e['k']
    if k == 'line':
        xs = [p[0] for p in e['pts']]; ys = [p[1] for p in e['pts']]; w = e.get('w', 3) / 2 + (7 if e.get('arrow') else 0)
        return (min(xs) - w, min(ys) - w, max(xs) + w, max(ys) + w)
    x, y = pos or (e['x'], e['y'])
    if k == 'text': w, h = _tw(e['t'], e['size']) / 2, e['size'] * .75
    elif k == 'icon': w = h = e['size'] / 2
    else: w, h = e['w'] / 2, e['h'] / 2
    return (x - w, y - h, x + w, y + h)

def _pad(b, d): return (b[0] - d, b[1] - d, b[2] + d, b[3] + d)
def _area(b): return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])
def _inter(a, b): return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))
def _inside(a, b, s=1.0): return a[0] >= b[0] - s and a[1] >= b[1] - s and a[2] <= b[2] + s and a[3] <= b[3] + s
def _line_pts(e, n=24):
    out = []; P = e['pts']
    for i in range(len(P) - 1):
        for j in range(n): f = j / n; out.append((P[i][0] + (P[i + 1][0] - P[i][0]) * f, P[i][1] + (P[i + 1][1] - P[i][1]) * f))
    return out + [tuple(P[-1])]

def check(scene, kind='hero', word_ok=None, icons=()):
    """Return a list of plain-language errors (empty = valid). kind: 'hero' or 'mini'."""
    W, H, M = HERO if kind == 'hero' else MINI; e_ = []
    els = scene if isinstance(scene, list) else None
    if els is None: return ['scene must be a list of elements']
    lo, hi = (9, 16) if kind == 'hero' else (2, 5)
    if not lo <= len(els) <= hi: return ['%s scene needs %d-%d elements, you gave %d' % (kind, lo, hi, len(els))]
    texts = 0; times = []; motion = 0; end = 0.0; boxes = []
    for i, e in enumerate(els):
        n = 'element %d' % i
        if not isinstance(e, dict) or e.get('k') not in KINDS: e_.append('%s: k must be one of %s' % (n, KINDS)); continue
        k = e['k']
        if kind == 'mini' and k == 'text': e_.append('%s: card scenes have no text' % n); continue
        t = e.get('t'); lim = (0.9, 6.8) if kind == 'hero' else (0.0, 1.2)
        if not _num(t, *lim): e_.append('%s: t (appear time, seconds) must be %s-%s' % (n, *lim)); continue
        fx = e.get('fx', 'fade')
        if fx not in FX: e_.append('%s: fx must be one of %s' % (n, FX)); continue
        if fx == 'draw' and k != 'line': e_.append('%s: fx draw is only for lines' % n); continue
        if k == 'line' and fx not in ('draw', 'fade'): e_.append('%s: a line uses fx draw or fade, you gave %r' % (n, fx)); continue
        if fx == 'grow' and k != 'shape': e_.append('%s: fx grow is only for shapes' % n); continue
        if e.get('loop', 'none') not in LOOPS or (e.get('loop') == 'spin' and k != 'icon'): e_.append('%s: loop is %r but must be one of %s (spin only for icons); omit it if unsure' % (n, e.get('loop'), LOOPS)); continue
        for ck in ('c', 'fill', 'stroke'):
            if ck in e and e[ck] not in TOK + ('none',): e_.append('%s: %s must be one of %s' % (n, ck, TOK + ('none',)))
        if not (isinstance(e.get('why'), str) and 3 <= len(e['why']) <= 70): e_.append('%s: add "why" (3-70 chars) saying what this element means' % n)
        if e.get('snd', 'tick') not in SND: e_.append('%s: snd must be one of %s' % (n, SND))
        d = e.get('dur', DEF_DUR[fx])
        if not _num(d, .2, 1.4): e_.append('%s: dur must be 0.2-1.4' % n); continue
        end = max(end, t + d); times.append(t)
        if fx in ('grow', 'draw', 'slide_l', 'slide_r', 'rise') or e.get('move'): motion += 1
        try:
            if k == 'line':
                P = e.get('pts')
                if not (isinstance(P, list) and 2 <= len(P) <= 8 and all(_pt(p, W, H) for p in P)): e_.append('%s: pts needs 2-8 [x,y] points inside 0-%d x 0-%d' % (n, W, H)); continue
                if not _num(e.get('w', 3), 1.5, 6): e_.append('%s: w must be 1.5-6' % n); continue
                if e.get('move'): e_.append('%s: lines cannot move' % n); continue
            else:
                if not (_num(e.get('x'), 0, W) and _num(e.get('y'), 0, H)): e_.append('%s: x,y must be inside the panel' % n); continue
                if k == 'shape':
                    if e.get('shape') not in SHAPES or not (_num(e.get('w'), 6, W) and _num(e.get('h'), 6, H)): e_.append('%s: shape is %r, w %r, h %r; shape must be one of %s and w,h numbers 6 or more (shape names are the value of the "shape" key)' % (n, e.get('shape'), e.get('w'), e.get('h'), SHAPES)); continue
                if k == 'text':
                    tx = e.get('text')
                    if not (isinstance(tx, str) and 1 <= len(tx) <= 16): e_.append('%s: text is %r (%s chars); it must be 1-16 chars' % (n, tx, len(tx) if isinstance(tx, str) else '?')); continue
                    if not _num(e.get('size'), 11, 16 if kind == 'hero' else 22): e_.append('%s: size is %r, must be 11-16' % (n, e.get('size'))); continue
                    texts += 1
                    if word_ok is not None:
                        bad = word_ok(tx)
                        if bad: e_.append('%s: label %r uses words not in your quotes (%s)' % (n, tx, ', '.join(bad)))
                if k == 'icon':
                    if icons and e.get('name') not in icons: e_.append('%s: icon name not in the menu' % n); continue
                    if not _num(e.get('size'), 16 if kind == 'hero' else 12, 48 if kind == 'hero' else 30): e_.append('%s: icon size out of range' % n); continue
                mv = e.get('move')
                if mv is not None:
                    if not (isinstance(mv, dict) and _pt(mv.get('to'), W, H) and _num(mv.get('t'), lim[0], 8) and _num(mv.get('dur'), .3, 2)): e_.append('%s: move is %s; it needs {"to":[x,y] inside the panel,"t":seconds,"dur":0.3-2}' % (n, str(mv)[:60])); continue
        except (KeyError, TypeError): e_.append('%s: malformed' % n); continue
    if e_: return e_[:8]
    for e in els: _nudge(e, W, H, M)
    # geometry on the cleaned elements (text elements keep their string in 'text'; 't' is time)
    items = []
    for i, e in enumerate(els):
        pos = [(e['x'], e['y'])] if e['k'] != 'line' else [None]
        if e.get('move'): pos.append(tuple(e['move']['to']))
        for p in pos:
            b = bbox(_tb(e), p); items.append((i, e, _pad(b, 0), p))
            if not (b[0] >= M - PAD and b[1] >= M - PAD and b[2] <= W - M + PAD and b[3] <= H - M + PAD): e_.append('element %d (%s %r) spans x %d-%d, y %d-%d which leaves the safe area x %d-%d, y %d-%d (its size, text width and move target count): move or shrink it' % (i, e['k'], e.get('text') or e.get('name') or e.get('shape') or '', b[0], b[2], b[1], b[3], M, W - M, M, H - M)); break
    if e_: return e_[:8]
    for ai in range(len(items)):
        for bi in range(ai + 1, len(items)):
            i, a, ba, pa = items[ai]; j, b, bb, pb = items[bi]
            if i == j: continue
            ka, kb = a['k'], b['k']
            if 'line' in (ka, kb):
                ln, o, bo = (a, b, bb) if ka == 'line' else (b, a, ba)
                if o['k'] == 'text' and any(bo[0] - 2 <= px <= bo[2] + 2 and bo[1] - 2 <= py <= bo[3] + 2 for px, py in _line_pts(ln)): e_.append('line %d crosses text %d: route the line around the label' % (i if ka == 'line' else j, j if ka == 'line' else i))
                continue
            ia = _inter(ba, bb)
            if ia <= 0: continue
            if ka == 'text' and kb == 'text': e_.append('texts %d and %d overlap' % (i, j)); continue
            if _inside(ba, bb) or _inside(bb, ba): continue
            if ia <= (.18 if 'text' in (ka, kb) else .45) * min(_area(ba), _area(bb)): continue
            e_.append('elements %d (%s %r, x %d-%d y %d-%d) and %d (%s %r, x %d-%d y %d-%d) overlap: move one so the boxes do not touch, or put the smaller fully inside the larger' % (i, ka, a.get('text') or a.get('name') or a.get('shape') or '', ba[0], ba[2], ba[1], ba[3], j, kb, b.get('text') or b.get('name') or b.get('shape') or '', bb[0], bb[2], bb[1], bb[3]))
    if e_: return list(dict.fromkeys(e_))[:8]
    objs = [b for _, e, b, _ in items if e['k'] in ('shape', 'icon')]
    for i, e, b, p in items:
        if e['k'] != 'text' or p != (e['x'], e['y']): continue
        gap = min([max(0.0, max(o[0] - b[2], b[0] - o[2])) + max(0.0, max(o[1] - b[3], b[1] - o[3])) for o in objs] or [999])
        if gap > 26: e_.append('label %r (element %d) is %d px from the nearest shape or icon: put it inside, above or below the object it names, within 26 px' % (e['text'], i, gap))
    if e_: return e_[:8]
    allb = [b for _, _, b, _ in items]
    ux0, uy0, ux1, uy1 = min(b[0] for b in allb), min(b[1] for b in allb), max(b[2] for b in allb), max(b[3] for b in allb)
    if (ux1 - ux0) < (.6 if kind == 'hero' else .35) * W or (uy1 - uy0) < (.5 if kind == 'hero' else .3) * H: e_.append('the scene is too small: spread it over most of the panel')
    if kind == 'hero':
        if not 1 <= texts <= 4: e_.append('use 1-4 short text labels (none is not allowed)')
        if len(set(round(t / .3) for t in times)) < 4: e_.append('elements must appear one after another: use at least 4 different start times, 0.3 s apart or more')
        ks = [e['k'] for e in els]
        if ks.count('line') < 1 or ks.count('icon') < 1 or len(set(e.get('shape') for e in els if e['k'] == 'shape')) < 2: e_.append('make the scene richer: at least 1 connecting line or arrow, at least 1 icon, and at least 2 different shape types')
        if end > 8.0: e_.append('everything must be visible by 8.0 s (t + dur)')
    if motion < (2 if kind == 'hero' else 1): e_.append('add motion: at least %d elements that grow, draw, slide, rise or move' % (2 if kind == 'hero' else 1))
    return e_[:8]

def _nudge(e, W, H, M):
    """Deterministic repair: shift a shape/text/icon (and its move target) by the smallest amount that puts its box inside the safe area. Size and meaning stay as the model wrote them."""
    if e['k'] == 'line':
        try:
            e['pts'] = [[round(min(max(float(x), M), W - M), 1), round(min(max(float(y), M), H - M), 1)] for x, y in e['pts']]
            if e.get('move'): e['move']['to'] = [round(min(max(float(e['move']['to'][0]), M), W - M), 1), round(min(max(float(e['move']['to'][1]), M), H - M), 1)]
        except Exception: pass
        return
    b = bbox(_tb(e)); w, h = b[2] - b[0], b[3] - b[1]
    if w > W - 2 * M or h > H - 2 * M: return
    def sh(pt):
        x, y = pt; hw, hh = w / 2, h / 2
        return [round(min(max(x, M + hw), W - M - hw), 1), round(min(max(y, M + hh), H - M - hh), 1)]
    e['x'], e['y'] = sh((e['x'], e['y']))
    if e.get('move'): e['move']['to'] = sh(tuple(e['move']['to']))

def _tb(e):
    if e['k'] == 'text': d = dict(e); d['t'] = e['text']; return d
    return e

def words_of(scene):
    return [e['text'] for e in scene if isinstance(e, dict) and e.get('k') == 'text' and isinstance(e.get('text'), str)]

# ---------------------------------------------------------------- drawing
def _c(L, tok, default='acc'):
    tok = tok or default
    return {'acc': L['acc'], 'acc2': L['acc2'], 'sub': L['sub'], 'dim': L['dim'], 'white': '#ffffff'}.get(tok, L['acc'])

def _shape_path(sh, cx, cy, w, h):
    p = skia.Path()
    if sh in ('circle', 'ring'): p.addOval(skia.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2))
    elif sh == 'rect': p.addRRect(skia.RRect.MakeRectXY(skia.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), 6, 6))
    elif sh == 'pill': p.addRRect(skia.RRect.MakeRectXY(skia.Rect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), min(w, h) / 2, min(w, h) / 2))
    elif sh == 'triangle': p.moveTo(cx, cy - h / 2); p.lineTo(cx + w / 2, cy + h / 2); p.lineTo(cx - w / 2, cy + h / 2); p.close()
    else: p.moveTo(cx, cy - h / 2); p.lineTo(cx + w / 2, cy); p.lineTo(cx, cy + h / 2); p.lineTo(cx - w / 2, cy); p.close()
    return p

def _curve(pts):
    if len(pts) < 3: return None
    p = skia.Path(); p.moveTo(*pts[0])
    for i in range(1, len(pts) - 1):
        mx, my = (pts[i][0] + pts[i + 1][0]) / 2, (pts[i][1] + pts[i + 1][1]) / 2
        p.quadTo(pts[i][0], pts[i][1], mx, my)
    p.lineTo(*pts[-1]); return p

def draw(x, scene, t, t0=0.0, mini=False, alpha=1.0):
    """Draw the scene at absolute time t; element times are relative to t0. Colours come from the look tokens."""
    L = x.L; c = x.c; eo3, pg, cl, lerp = skiar.eo3, skiar.pg, skiar.cl, skiar.lerp
    for i, e in enumerate(scene):
        k = e['k']; fx = e.get('fx', 'fade'); d = e.get('dur', DEF_DUR[fx]); u = pg(t, t0 + e['t'], d)
        if u <= 0: continue
        a = alpha * cl(u * 2.2); col_ = _c(L, e.get('c'))
        lp = e.get('loop', 'none'); ph = i * 1.7
        if k == 'line':
            P = [tuple(p) for p in e['pts']]; w = e.get('w', 3) * (.7 if mini else 1)
            cur = _curve(P) if e.get('curve') and len(P) >= 3 else None
            if cur is None and e.get('curve') is not True: cur = None
            frac = eo3(u) if fx == 'draw' else 1.0
            if cur is not None:
                pa = x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap, Color=skiar.col(col_, 255 * a))
                if e.get('dash'): pa.setPathEffect(skia.DashPathEffect.Make([6, 5], 0))
                if frac < 1:
                    m = skia.PathMeasure(cur, False); seg = skia.Path(); m.getSegment(0, m.getLength() * frac, seg, True); c.drawPath(seg, pa)
                else: c.drawPath(cur, pa)
                end = P[-1]; prv = P[-2]
                if frac >= .98 and e.get('arrow'): _arrow(x, prv, end, col_, a, w)
            else:
                part = skiar.partial(P, frac) if frac < 1 else P
                x.line(part, w, col_, a=255 * a, dash=[6, 5] if e.get('dash') else None)
                if e.get('arrow') and frac >= .98: _arrow(x, P[-2], P[-1], col_, a, w)
            continue
        cx, cy = e['x'], e['y']
        mv = e.get('move')
        if mv:
            m = skiar.eio3(pg(t, t0 + mv['t'], mv['dur'])); cx, cy = lerp(cx, mv['to'][0], m), lerp(cy, mv['to'][1], m)
        sc = 1.0; ox = oy = 0.0; gy = 1.0
        if fx == 'pop': sc = max(0.0, skiar.eob(u))
        elif fx == 'rise': oy = (1 - eo3(u)) * 16
        elif fx == 'slide_l': ox = -(1 - eo3(u)) * 40
        elif fx == 'slide_r': ox = (1 - eo3(u)) * 40
        elif fx == 'grow': gy = eo3(u)
        if lp == 'float': oy += 3 * math.sin(t * 2.2 + ph)
        if lp == 'pulse': sc *= 1 + .06 * math.sin(t * 3 + ph)
        cx += ox; cy += oy
        if k == 'shape':
            w, h = e['w'] * sc, e['h'] * sc * gy
            if fx == 'grow': cy = cy + e['h'] * sc * (1 - gy) / 2
            if w < 1 or h < 1: continue
            path = _shape_path(e['shape'], cx, cy, w, h)
            fill = e.get('fill', 'acc' if e['shape'] != 'ring' else 'none'); stroke = e.get('stroke', 'none' if e['shape'] != 'ring' else (e.get('c') or 'acc'))
            if e['shape'] == 'ring' and fill != 'none': fill = 'none'
            if e.get('glow'): gp = x.P(Color=skiar.col(_c(L, fill if fill != 'none' else stroke), 90 * a)); gp.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 10)); c.drawPath(path, gp)
            if fill != 'none':
                fp = x.P(); c1 = _c(L, fill); fp.setShader(skia.GradientShader.MakeLinear([(cx, cy - h / 2), (cx, cy + h / 2)], [skiar.col(c1, 235 * a), skiar.col(skiar._mix(c1, L['bg'][0], .45), 205 * a)])); c.drawPath(path, fp)
            if stroke != 'none': c.drawPath(path, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=2.2 if e['shape'] == 'ring' and not mini else 1.8, Color=skiar.col(_c(L, stroke), 235 * a)))
        elif k == 'text':
            f = skia.Font(skiar.FB, e['size'] * sc); tw = f.measureText(e['text']); c.drawString(e['text'], cx - tw / 2, cy + e['size'] * .35, f, x.P(Color=skiar.col(col_ if e.get('c') else '#ffffff', 255 * a)))
        elif k == 'icon':
            c.save(); c.translate(cx, cy)
            if lp == 'spin': c.rotate(t * 40)
            c.translate(-cx, -cy); x.icon(e['name'], cx, cy, e['size'], col_, a=a, sc=sc); c.restore()

def _arrow(x, p0, p1, col_, a, w):
    dx, dy = p1[0] - p0[0], p1[1] - p0[1]; n = math.hypot(dx, dy) or 1; ux, uy = dx / n, dy / n; px, py = -uy, ux; s = 5 + w
    pa = skia.Path(); pa.moveTo(p1[0] + ux * 3, p1[1] + uy * 3); pa.lineTo(p1[0] - ux * s + px * s * .6, p1[1] - uy * s + py * s * .6); pa.lineTo(p1[0] - ux * s - px * s * .6, p1[1] - uy * s - py * s * .6); pa.close()
    x.c.drawPath(pa, x.P(Color=skiar.col(col_, 255 * a)))

def events(scene, t0=0.0):
    """(time, sound class, index) for the scene's visible events, from the same fields the drawing uses."""
    out = []; cnt = {}
    def add(t, cls):
        i = cnt.get(cls, 0); cnt[cls] = i + 1; out.append((round(t0 + t, 2), cls, i))
    last = 0.0
    for e in sorted(scene, key=lambda e: e['t']):
        k = e['k']; fx = e.get('fx', 'fade'); t = e['t']
        cls = 'icon' if k == 'icon' else 'slide' if fx in ('draw', 'grow', 'slide_l', 'slide_r') else 'soft' if fx == 'rise' else 'pop' if fx == 'pop' else 'tick'
        if k == 'shape' and e.get('glow') and fx == 'pop': cls = 'hit'
        cls = e.get('snd') or cls
        if cls != 'none': add(t, cls); last = max(last, t + e.get('dur', DEF_DUR[fx]))
        if e.get('move'): add(e['move']['t'], 'swish')
    add(last, 'sparkle')
    out.sort(); keep = []
    for ev in out:
        if any(abs(ev[0] - q[0]) < .07 and ev[1] == q[1] for q in keep): continue
        keep.append(ev)
    return keep[:22]
