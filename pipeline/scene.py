"""Scene DSL: the model composes a fresh scene for every video from a closed set of safe primitives.
No code from the model is ever executed. A scene is JSON data; this module validates it, lays it out, animates it and draws it.
Canvas is 360x640 logical px. Content area is x 14..346, y 158..528 (title above, closing and source line below).
"""
import math
from PIL import Image, ImageDraw
from . import render
from .render import S, CW, CH, font, ease, mix as mix_c

TYPES = ('text', 'chip', 'rect', 'circle', 'line', 'icon', 'stack', 'bar', 'ring', 'ball', 'sparks')
ANIMS = ('fade', 'rise', 'slide-left', 'slide-right', 'pop', 'draw', 'type')
LOOPS = ('none', 'pulse', 'float')
COLORS = ('acc', 'acc_soft', 'txt', 'sub', 'glow', 'panel', 'base')
SAFE = (14, 158, 346, 528)
MAXEL = 80

def colors(P):
    return dict(acc=P['acc'], acc_soft=mix_c(P['acc'], P['base'], .45), txt=P['txt'], sub=P['sub'], glow=P['glow'],
                panel=mix_c(P['base'], P['glow'], .75), base=P['base'])

def _num(v, lo, hi, name):
    assert isinstance(v, (int, float)) and not isinstance(v, bool), '%s must be a number' % name
    assert lo <= v <= hi, '%s=%s outside %s..%s' % (name, v, lo, hi)
    return float(v)

def smooth(pts, n=14):
    if len(pts) < 3: return [tuple(p) for p in pts]
    p = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(tuple(.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(tuple(pts[-1])); return out

def path_of(e):
    pts = [(float(a), float(b)) for a, b in e['pts']]
    return smooth(pts) if e.get('smooth') else pts

def along(pts, f):
    """Point at fraction f (0..1) of the polyline length, plus the length-limited sub-path."""
    L = [0.0]
    for a, b in zip(pts, pts[1:]): L.append(L[-1] + math.dist(a, b))
    tot = L[-1] or 1.0; target = min(max(f, 0), 1) * tot
    for i in range(1, len(pts)):
        if L[i] >= target:
            seg = (L[i] - L[i - 1]) or 1.0; u = (target - L[i - 1]) / seg
            q = (pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * u, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * u)
            return q, pts[:i] + [q]
    return pts[-1], list(pts)

def text_lines(d, e, ff):
    f = font(ff, e.get('size', 12), e.get('w', 600))
    return f, render.wrap(d, e['t'], f, e['maxw']) [:3] if e.get('maxw') else [e['t']]

def text_box(d, e, ff):
    """Logical bbox (x0,y0,x1,y1) of a text or chip element at its final position."""
    f, lines = text_lines(d, e, ff) if e['type'] == 'text' else (font(ff, e.get('size', 11), e.get('w', 600)), [e['t']])
    sz = e.get('size', 12 if e['type'] == 'text' else 11); lh = sz * 1.25
    w = max(d.textlength(l, font=f) / S for l in lines); h = lh * len(lines)
    if e['type'] == 'chip': w += 18; h = sz + 12
    an = e.get('anchor', 'mm'); x, y = e['x'], e['y']
    x0 = x - w / 2 if an[0] == 'm' else x; y0 = y - h / 2
    return (x0, y0, x0 + w, y0 + h)

def validate(sc, ff, n_beats):
    assert isinstance(sc, dict) and isinstance(sc.get('elements'), list), 'scene.elements must be a list'
    els = sc['elements']; assert 5 <= len(els) <= MAXEL, 'scene needs 5-%d elements' % MAXEL
    ext = []; ids = set(); probe = ImageDraw.Draw(Image.new('RGB', (8, 8))); boxes = []
    for i, e in enumerate(els):
        assert isinstance(e, dict) and e.get('type') in TYPES, 'element %d: type must be one of %s' % (i, TYPES)
        ty = e['type']; tag = 'element %d (%s)' % (i, ty)
        if e.get('id') is not None: assert e['id'] not in ids, 'duplicate id %r' % e['id']; ids.add(e['id'])
        assert int(_num(e.get('beat', 0), 0, n_beats - 1, tag + ' beat')) == e.get('beat', 0), tag + ' beat must be an integer'
        if e.get('anim'): assert e['anim'] in ANIMS, tag + ' anim must be one of %s' % (ANIMS,)
        if e.get('loop'): assert e['loop'] in LOOPS, tag + ' loop'
        for k in ('color', 'fill', 'stroke'):
            if e.get(k) is not None: assert e[k] in COLORS, '%s %s must be one of %s' % (tag, k, COLORS)
        if 'delay' in e: _num(e['delay'], 0, 2, tag + ' delay')
        if ty in ('text', 'chip'):
            assert isinstance(e.get('t'), str) and 1 <= len(e['t']) <= 70, tag + ' t must be 1-70 chars'
            _num(e.get('x'), 0, 360, tag + ' x'); _num(e.get('y'), 0, 640, tag + ' y'); _num(e.get('size', 12), 7, 30, tag + ' size')
            if e.get('maxw'): _num(e['maxw'], 40, 332, tag + ' maxw')
            b = text_box(probe, e, ff)
            assert b[0] >= SAFE[0] - 1 and b[2] <= SAFE[2] + 1 and b[1] >= SAFE[1] - 2 and b[3] <= SAFE[3] + 2, '%s %r is outside the safe area x%d-%d y%d-%d (box %s): move or shorten it' % (tag, e['t'][:24], SAFE[0], SAFE[2], SAFE[1], SAFE[3], [round(v) for v in b])
            for (j, o) in boxes:
                if b[0] < o[2] - 1 and o[0] < b[2] - 1 and b[1] < o[3] - 1 and o[1] < b[3] - 1:
                    raise AssertionError('%s %r overlaps element %d text: move it' % (tag, e['t'][:24], j))
            boxes.append((i, b)); ext.append((b[1], b[3]))
        elif ty in ('rect', 'stack', 'bar'):
            for k, lo, hi in (('x', 0, 360), ('y', 0, 640), ('w', 4, 340), ('h', 3, 400)): _num(e.get(k), lo, hi, '%s %s' % (tag, k))
            assert e['y'] >= 156 and e['y'] + e['h'] <= 536, tag + ' must sit inside y156-536 (the subtitle is above, the closing line below)'; ext.append((e['y'], e['y'] + e['h']))
            if ty == 'bar': _num(e.get('value', 1), 0, 1, tag + ' value')
            if ty == 'stack': _num(e.get('n', 3), 2, 5, tag + ' n')
        elif ty in ('circle', 'ring', 'ball', 'sparks', 'icon'):
            _num(e.get('x', 0), 0, 360, tag + ' x') if ty not in ('ball',) else None
            if ty != 'ball': _num(e.get('y', 0), 0, 640, tag + ' y')
            if ty in ('circle', 'ring'):
                _num(e.get('r'), 2, 170, tag + ' r'); assert 156 <= e['y'] - e['r'] and e['y'] + e['r'] <= 536, tag + ' must sit inside y156-536'; ext.append((e['y'] - e['r'], e['y'] + e['r']))
            if ty == 'ring': _num(e.get('value', 1), 0, 1, tag + ' value')
            if ty == 'icon':
                from . import make
                assert e.get('name') in make.ICONSET(), tag + ' icon name %r is not in the icon list' % e.get('name')
        if ty in ('line', 'ball'):
            pts = e.get('pts'); assert isinstance(pts, list) and 2 <= len(pts) <= 12, tag + ' pts needs 2-12 points [x,y]'
            for p in pts: _num(p[0], 0, 360, tag + ' pt x'); _num(p[1], 0, 640, tag + ' pt y')
        if ty == 'ball':
            at = e.get('at'); assert isinstance(at, list) and 2 <= len(at) <= 5 and all(isinstance(a, int) and 0 <= a < n_beats for a in at), tag + ' at must list 2-5 beat numbers'
            _num(e.get('r', 8), 3, 24, tag + ' r')
    assert any(e['type'] in ('line', 'ball', 'rect', 'circle', 'ring', 'bar', 'stack', 'chip') for e in els), 'scene needs at least one shape, not only text'
    assert len({e.get('beat', 0) for e in els}) >= min(3, n_beats), 'spread the elements over at least %d beats' % min(3, n_beats)
    def hit(a, b): return a[0] < b[2] - 1 and b[0] < a[2] - 1 and a[1] < b[3] - 1 and b[1] < a[3] - 1
    for e in els:
        if e['type'] == 'icon': bb = (e['x'] - 17 * e.get('k', 1), e['y'] - 17 * e.get('k', 1), e['x'] + 17 * e.get('k', 1), e['y'] + 17 * e.get('k', 1)); what = 'icon'
        elif e['type'] == 'stack': bb = (e['x'] - 14, e['y'] - 14, e['x'] + e['w'] + 14, e['y'] + e['h'] + 14); what = 'stack'
        else: continue
        for (j, o) in boxes:
            if hit(bb, o): raise AssertionError('%s at (%s,%s) overlaps the text of element %d: move one of them' % (what, e['x'], e['y'], j))
    assert min(a for a, _ in ext) <= 260 and max(b for _, b in ext) >= 430, 'use the whole content area: elements must reach from y<=260 down to y>=430 (the bottom third must not be empty)'
    cam = sc.get('camera') or {}
    if cam: _num(cam.get('push', 0), 0, .08, 'camera push')

def all_text(sc):
    return ' '.join(e['t'] for e in sc.get('elements', []) if e.get('t'))

class Scene:
    def __init__(self, sc, P, ff, tl):
        self.sc, self.P, self.ff, self.tl = sc, P, ff, tl; self.C = colors(P)
    def col(self, e, key, default, a=1.0):
        c = self.C[e.get(key) or default]; return (c[0], c[1], c[2], int(255 * max(0, min(1, a))))
    def prog(self, e, t, dur=.33):
        T = self.tl['items'][e.get('beat', 0)] + e.get('delay', 0)
        return ease((t - T) / e.get('dur', dur)) if t >= T else 0.0
    def draw(self, im, t):
        layer = Image.new('RGBA', (CW, CH), (0, 0, 0, 0)); d = ImageDraw.Draw(layer)
        for e in self.sc['elements']: self.one(layer, d, e, t)
        cam = self.sc.get('camera') or {}
        if cam.get('push'):
            k = min(1, max(0, (t - self.tl['drop']) / max(.1, self.tl['dur'] - self.tl['drop']))); z = 1 + cam['push'] * k
            cx, cy = 180 * S, 333 * S
            layer = layer.transform(layer.size, Image.AFFINE, (1 / z, 0, cx * (1 - 1 / z), 0, 1 / z, cy * (1 - 1 / z)), Image.BICUBIC)
        im.paste(layer, (0, 0), layer)
    def one(self, layer, d, e, t):
        p = self.prog(e, t, .6 if e.get('anim') == 'type' else .33)
        if p <= 0: return
        ty = e['type']; anim = e.get('anim', 'fade'); a = p; dx = dy = 0.0; sc = 1.0
        if anim == 'rise': dy = (1 - p) * 18
        elif anim == 'slide-left': dx = (1 - p) * 40
        elif anim == 'slide-right': dx = -(1 - p) * 40
        elif anim == 'pop': sc = .55 + .45 * p + .1 * math.sin(p * math.pi)
        lp = e.get('loop'); T0 = self.tl['items'][e.get('beat', 0)]
        if lp == 'pulse' and p >= 1: sc *= 1 + .05 * math.sin((t - T0) * 5)
        if lp == 'float' and p >= 1: dy += 3 * math.sin((t - T0) * 2.4)
        X = lambda v: (v + dx) * S; Y = lambda v: (v + dy) * S
        if ty in ('text', 'chip'):
            f, lines = text_lines(d, e, self.ff) if ty == 'text' else (font(self.ff, e.get('size', 11) * sc, e.get('w', 600)), [e['t']])
            if ty == 'text' and sc != 1: f, lines = font(self.ff, e.get('size', 12) * sc, e.get('w', 600)), lines
            sz = e.get('size', 12 if ty == 'text' else 11); lh = sz * 1.25 * S; col = self.col(e, 'color', 'txt', 1 if anim == 'type' else a)
            if ty == 'chip':
                w = d.textlength(e['t'], font=f) + 18 * S; h = (sz + 12) * S * sc
                box = [X(e['x']) - w / 2, Y(e['y']) - h / 2, X(e['x']) + w / 2, Y(e['y']) + h / 2]
                d.rounded_rectangle(box, h / 2.4, fill=self.col(e, 'fill', 'panel', a), outline=self.col(e, 'stroke', 'acc', a), width=3)
                d.text((X(e['x']), Y(e['y'])), e['t'], font=f, fill=col, anchor='mm'); return
            n = int(len(e['t']) * p) + 1 if anim == 'type' else None; shown = 0
            for i, ln in enumerate(lines):
                y = Y(e['y']) + (i - (len(lines) - 1) / 2) * lh
                if n is not None:
                    ln = ln[:max(0, n - shown)]; shown += len(lines[i])
                    if not ln: continue
                an = e.get('anchor', 'mm'); d.text((X(e['x']), y), ln, font=f, fill=col, anchor='lm' if an == 'lm' else 'mm')
            return
        if ty == 'rect':
            x, y, w, h = e['x'], e['y'], e['w'], e['h']; wd = w * (p if anim == 'draw' else sc)
            d.rounded_rectangle([X(x - (w * sc - w) / 2 * 0), Y(y), X(x) + wd * S, Y(y + h * (1 if anim == 'draw' else sc))], e.get('r', 8) * S,
                                fill=self.col(e, 'fill', 'panel', a) if e.get('fill') != 'none' and (e.get('fill') or not e.get('stroke')) else None,
                                outline=self.col(e, 'stroke', 'acc', a) if e.get('stroke') else None, width=3); return
        if ty == 'circle':
            r = e['r'] * sc; d.ellipse([X(e['x'] - r), Y(e['y'] - r), X(e['x'] + r), Y(e['y'] + r)], fill=self.col(e, 'fill', 'acc', a) if e.get('fill') or not e.get('stroke') else None,
                                       outline=self.col(e, 'stroke', 'acc', a) if e.get('stroke') else None, width=3); return
        if ty == 'ring':
            r = e['r'] * sc; v = e.get('value', 1) * (p if anim == 'draw' else 1)
            d.ellipse([X(e['x'] - r), Y(e['y'] - r), X(e['x'] + r), Y(e['y'] + r)], outline=self.col(e, 'stroke', 'glow', a * .8), width=int(5 * S / 3 * 2))
            d.arc([X(e['x'] - r), Y(e['y'] - r), X(e['x'] + r), Y(e['y'] + r)], -90, -90 + 360 * v, fill=self.col(e, 'color', 'acc', a), width=int(5 * S / 3 * 2)); return
        if ty == 'bar':
            x, y, w, h = e['x'], e['y'], e['w'], e['h']; v = e.get('value', 1) * (p if anim in ('draw', None) or True else 1)
            d.rounded_rectangle([X(x), Y(y), X(x + w), Y(y + h)], h / 2 * S, fill=self.col(e, 'stroke', 'glow', a))
            if v > .01: d.rounded_rectangle([X(x), Y(y), X(x + w * v), Y(y + h)], h / 2 * S, fill=self.col(e, 'fill', 'acc', a))
            return
        if ty == 'icon':
            px = int(34 * e.get('k', 1) * sc * S); m = render._mask(e['name'], px); c = self.C[e.get('color') or 'acc']
            m = m.point(lambda v: int(v * a)); layer.paste(Image.new('RGB', (px, px), c), (int(X(e['x']) - px / 2), int(Y(e['y']) - px / 2)), m); return
        if ty == 'stack':
            n = int(e.get('n', 3))
            for k in range(n):
                pk = ease((t - (self.tl['items'][e.get('beat', 0)] + e.get('delay', 0) + .09 * k)) / .3)
                if pk <= 0: continue
                ox, oy = k * 9, -k * 7 if False else k * 7
                x0 = X(e['x'] + ox) - (1 - pk) * 30 * S; y0 = Y(e['y'] + oy)
                d.rounded_rectangle([x0, y0, x0 + e['w'] * S, y0 + e['h'] * S], 7 * S, fill=self.col(e, 'fill', 'panel', pk), outline=self.col(e, 'stroke', 'acc' if k == n - 1 else 'sub', pk), width=3)
                if k == n - 1:
                    for q in range(3): d.line([(x0 + 12 * S, y0 + (16 + q * 12) * S), (x0 + (e['w'] - (14 if q < 2 else 40)) * S, y0 + (16 + q * 12) * S)], fill=self.col(e, 'color', 'sub', pk), width=3)
            return
        if ty == 'sparks':
            import random
            rnd = random.Random(str(e.get('id', 'sp')) + str(e.get('x'))); n = int(min(12, e.get('n', 7)))
            for k in range(n):
                ang = rnd.random() * 6.283; rad = (e.get('spread', 40)) * (.35 + .65 * rnd.random()); ph = rnd.random() * 6.283
                tw = .5 + .5 * math.sin(t * 3 + ph); r = (1.5 + 2 * rnd.random()) * (.6 + .6 * tw)
                x = e['x'] + rad * math.cos(ang); y = e['y'] + rad * math.sin(ang) - ((t * 6) % 12) * 0
                d.ellipse([X(x - r), Y(y - r), X(x + r), Y(y + r)], fill=self.col(e, 'color', 'acc', a * (.4 + .6 * tw)))
            return
        if ty == 'line':
            pts = path_of(e); w = int(e.get('sw', 3) * S / 3 * 2)
            if anim == 'draw': _, pts = along(pts, p)
            else: a = a
            c = self.col(e, 'color', 'acc', a if anim != 'draw' else 1)
            xy = [(X(x), Y(y)) for x, y in pts]
            if e.get('dash'):
                for i in range(0, len(xy) - 1, 2): d.line([xy[i], xy[i + 1]], fill=c, width=w)
            else: d.line(xy, fill=c, width=w, joint='curve')
            if e.get('arrow') and len(xy) >= 2 and p >= .99:
                (x0, y0), (x1, y1) = xy[-2], xy[-1]; ang = math.atan2(y1 - y0, x1 - x0); L = 9 * S
                d.polygon([(x1, y1), (x1 - L * math.cos(ang - .45), y1 - L * math.sin(ang - .45)), (x1 - L * math.cos(ang + .45), y1 - L * math.sin(ang + .45))], fill=c)
            return
        if ty == 'ball':
            pts = path_of(e); at = e['at']; m = len(at); f = 0.0
            for k in range(1, m):
                Tk = self.tl['items'][at[k]] + e.get('delay', 0); f_prev = (k - 1) / (m - 1); f_k = k / (m - 1)
                if t >= Tk: f = f_prev + (f_k - f_prev) * ease((t - Tk) / .45)
            q, _ = along(pts, f); r = e.get('r', 8); bob = 2 * math.sin(t * 4) if f >= .999 else 0
            d.ellipse([X(q[0] - r - 5), Y(q[1] - r - 5 + bob), X(q[0] + r + 5), Y(q[1] + r + 5 + bob)], fill=self.col(e, 'color', 'acc', a * .25))
            d.ellipse([X(q[0] - r), Y(q[1] - r + bob), X(q[0] + r), Y(q[1] + r + bob)], fill=self.col(e, 'color', 'acc', a)); return
