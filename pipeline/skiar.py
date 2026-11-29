"""skia-python scene renderer: a JSON spec -> 10 s portrait video with drum audio synced to the spec's own event times.
Motifs: funnel, curve, layers. Everything is drawn inside code-computed boxes, so containment holds by construction.
Icons: Tabler Icons (MIT), assets/tabler."""
import skia, json, math, os, random, subprocess, wave, importlib.util
import numpy as np
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
W, H, S, FPS = 360, 640, 2, 30
HX, HY, HW, HH = 22, 124, 316, 214            # hero box
CARD_Y = (354, 410, 466); CARD_H = 48
LOOKS = {
  'ocean': dict(acc='#38d6ff', acc2='#7c5cff', bg=('#0b1020', '#141a3a', '#0a0f1e'), card=('#1d2652', '#151b3d'), panel='#10163a', dim='#4a557f', sub='#9aa6c8'),
  'ember': dict(acc='#ffb347', acc2='#ff5e7e', bg=('#160c0c', '#2a1316', '#100808'), card=('#3a1d22', '#2a1318'), panel='#26121a', dim='#7a5560', sub='#d0a8a0'),
  'jade':  dict(acc='#4ff0b0', acc2='#2f9bff', bg=('#071412', '#0d2a26', '#06100f'), card=('#143c38', '#0e2a27'), panel='#0b2220', dim='#4c7a72', sub='#9fcfc4'),
}
def col(h, a=255): h = h.lstrip('#'); return skia.Color(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), int(max(0, min(255, a))))
def cl(v): return max(0.0, min(1.0, v))
def pg(t, t0, d): return cl((t - t0) / d)
def eo3(u): return 1 - (1 - u) ** 3
def eio3(u): return 4 * u ** 3 if u < .5 else 1 - (-2 * u + 2) ** 3 / 2
def eob(u): c1 = 1.70158; c3 = c1 + 1; return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2
def lerp(a, b, f): return a + (b - a) * f
def seglen(p): return [math.dist(p[i], p[i + 1]) for i in range(len(p) - 1)]
def at(path, u):
    L = seglen(path); d = u * sum(L)
    for i, l in enumerate(L):
        if d <= l or i == len(L) - 1: f = 0 if l == 0 else min(1, d / l); return (lerp(path[i][0], path[i + 1][0], f), lerp(path[i][1], path[i + 1][1], f))
        d -= l
def partial(path, u):
    L = seglen(path); d = u * sum(L); out = [path[0]]
    for i, l in enumerate(L):
        if d >= l: out.append(path[i + 1]); d -= l
        else: f = d / l if l else 0; out.append((lerp(path[i][0], path[i + 1][0], f), lerp(path[i][1], path[i + 1][1], f))); break
    return out
FB = skia.Typeface.MakeFromFile(os.path.join(ROOT, 'assets', 'fonts', 'Poppins-Bold.ttf')) or skia.Typeface('DejaVu Sans', skia.FontStyle.Bold())
FR = skia.Typeface.MakeFromFile(os.path.join(ROOT, 'assets', 'fonts', 'Figtree%5Bwght%5D.ttf')) or skia.Typeface('DejaVu Sans')
_ic = {}
def svgdom(name, color, size):
    k = (name, color, size)
    if k not in _ic:
        s = open(os.path.join(ROOT, 'assets', 'tabler', name + '.svg')).read().replace('currentColor', color)
        d = skia.SVGDOM.MakeFromStream(skia.MemoryStream(s.encode())); d.setContainerSize(skia.Size(size, size)); _ic[k] = d
    return _ic[k]

class Ctx:
    def __init__(s, c, L, t): s.c, s.L, s.t = c, L, t
    def P(s, **k): return skia.Paint(AntiAlias=True, **k)
    def text(s, tx, x, y, size, color, a=1.0, bold=True, anchor='c'):
        if a <= 0: return
        f = skia.Font(FB if bold else FR, size); w = f.measureText(tx); s.c.drawString(tx, x - (w / 2 if anchor == 'c' else 0), y, f, s.P(Color=col(color, 255 * a)))
    def fit(s, tx, maxw, size):
        """Largest size (down to 10.5) that fits on one line, else two balanced lines. Returns (lines, size)."""
        for sz in (size, size - .5, size - 1, size - 1.5, size - 2):
            if skia.Font(FB, sz).measureText(tx) <= maxw: return [tx], sz
        w = tx.split(); best = None
        for k in range(1, len(w)):
            a, b = ' '.join(w[:k]), ' '.join(w[k:]); m = max(skia.Font(FB, 11).measureText(a), skia.Font(FB, 11).measureText(b))
            if best is None or m < best[0]: best = (m, [a, b])
        return best[1], 11
    def wrap(s, tx, maxw, size, minsz=12):
        """Largest size in [minsz, size] where tx fits in 1 line, else 2 balanced lines at the largest size that fits. Returns (lines, size)."""
        sz = size
        while sz >= minsz:
            if skia.Font(FB, sz).measureText(tx) <= maxw: return [tx], sz
            sz -= .5
        w = tx.split(); sz = size
        while sz >= minsz - 1:
            best = None
            for k in range(1, len(w)):
                a, b = ' '.join(w[:k]), ' '.join(w[k:]); m = max(skia.Font(FB, sz).measureText(a), skia.Font(FB, sz).measureText(b))
                if best is None or m < best[0]: best = (m, [a, b])
            if best and best[0] <= maxw: return best[1], sz
            sz -= .5
        return best[1], sz
    def icon(s, name, x, y, size, color, a=1.0, sc=1.0):
        if a <= 0 or sc <= 0: return
        s.c.save(); s.c.translate(x, y); s.c.scale(sc, sc); s.c.translate(-size / 2, -size / 2)
        if a < 1: s.c.saveLayerAlpha(None, int(255 * a)); svgdom(name, color, size).render(s.c); s.c.restore()
        else: svgdom(name, color, size).render(s.c)
        s.c.restore()
    def glow(s, x, y, r, color, a=170, blur=7):
        p = s.P(Color=col(color, a)); p.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, blur)); s.c.drawCircle(x, y, r, p)
    def orb(s, x, y, r, a=1.0, glow=True):
        if r <= .2 or a <= 0: return
        L = s.L
        if glow: s.glow(x, y, r * 1.7, L['acc'], 170 * a, 5 + r * .5)
        p = s.P(); p.setShader(skia.GradientShader.MakeRadial((x - r * .3, y - r * .3), r * 1.2, [col('#ffffff', 255 * a), col(L['acc'], 255 * a)])); s.c.drawCircle(x, y, r, p)
    def line(s, pts, w, c1, c2=None, a=255, dash=None, grad=None):
        if len(pts) < 2: return
        p = skia.Path(); p.moveTo(*pts[0]); [p.lineTo(*q) for q in pts[1:]]
        pa = s.P(Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join)
        if c2: pa.setShader(skia.GradientShader.MakeLinear(list(grad or (pts[0], pts[-1])), [col(c1, a), col(c2, a)]))
        else: pa.setColor(col(c1, a))
        if dash: pa.setPathEffect(skia.DashPathEffect.Make(dash, 0))
        s.c.drawPath(p, pa)
    def burst(s, x, y, t0, r=34, n=10):
        u = pg(s.t, t0, .8)
        if u <= 0 or u >= 1: return
        for i in range(n):
            a = i * 2 * math.pi / n + .3; d = r * eo3(u); s.c.drawCircle(x + d * math.cos(a), y + d * math.sin(a), 2.2 * (1 - u) + .4, s.P(Color=col(s.L['acc'], 230 * (1 - u))))
        s.c.drawCircle(x, y, 6 + r * .8 * eo3(u), s.P(Style=skia.Paint.kStroke_Style, StrokeWidth=1.8, Color=col(s.L['acc'], 200 * (1 - u))))

def _rgb(h): h = h.lstrip('#'); return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
def _hex(c): return '#%02x%02x%02x' % tuple(int(max(0, min(255, v))) for v in c)
def _mix(a, b, f): return _hex([x + (y - x) * f for x, y in zip(_rgb(a), _rgb(b))])
def _lum(h): r, g, b = [v / 255 for v in _rgb(h)]; return .2126 * r + .7152 * g + .0722 * b
def make_look(acc, acc2, bg):
    """A per-video look from 3 model-chosen hex colours. Contrast is guaranteed here: accents are lifted until bright, the background is darkened until dark."""
    while _lum(acc) < .38: acc = _mix(acc, '#ffffff', .12)
    while _lum(acc2) < .22: acc2 = _mix(acc2, '#ffffff', .12)
    while _lum(bg) > .05: bg = _mix(bg, '#000000', .2)
    return dict(acc=acc, acc2=acc2, bg=(_mix(bg, '#000000', .25), _mix(bg, acc2, .16), _mix(bg, '#000000', .4)), card=(_mix(bg, acc, .2), _mix(bg, acc, .1)), panel=_mix(bg, acc2, .1), dim=_mix(bg, '#ffffff', .32), sub=_mix(acc, '#ffffff', .55))

# ---------------------------------------------------------------- motifs: plan(spec) -> times, draw(ctx, spec)
def funnel_geom(sp):
    r = random.Random(sp['id']); n = sp['mp'].get('n', 18); keep = sp['mp'].get('keep', 5); dots = []
    for i in range(n):
        k = i < keep
        dots.append(dict(x0=24 + (i % 6) * 17 + r.uniform(-3, 3), y0=34 + (i // 6) * 50 + r.uniform(-8, 8), keep=k, r=7 if k else 5.5))
    r.shuffle(dots)
    tg = [(254, 82), (286, 96), (258, 118), (288, 130), (262, 142), (284, 70)]
    j = 0
    for i, d in enumerate(dots):
        d['pop'] = round(1.0 + .1 * i, 1); d['go'] = round(4.0 + .1 * (i // 2), 1)
        if d['keep']: d['tg'] = tg[j % len(tg)]; j += 1
        y = d['y0']
        d['path'] = ([(d['x0'], y), (100, 107 + (y - 107) * .6), (150, 107 + (y - 107) * .2), (190, 107), (236, 107), d['tg']] if d['keep']
                     else [(d['x0'], y), (110, 107 + (y - 107) * .6), (140 + 6 * (i % 3), 107 + (y - 107) * (.78 if y > 107 else .78))])
    return dots
DUR_TRAVEL = 2.4
def plan_funnel(sp):
    ds = funnel_geom(sp); arr = sorted(round(d['go'] + DUR_TRAVEL, 1) for d in ds if d['keep'])
    return dict(taps=[d['pop'] for d in ds] + [2.8], drop=4.0, accents=arr + [7.2])
def draw_funnel(x, sp):
    c, t, L = x.c, x.t, x.L; ds = funnel_geom(sp)
    up = [(112, 26), (178, 96), (236, 96)]; lo = [(112, 188), (178, 118), (236, 118)]
    fp = eio3(pg(t, 2.8, 1.0))
    if fp > 0:
        for w in (up, lo): x.line(partial(w, fp), 3.5, L['acc'], L['acc2'], grad=((112, 26), (236, 118)))
    ip = eob(pg(t, 3.6, .5)); x.glow(150, 107, 22 * ip, L['acc2'], 90 * ip, 12); x.icon('filter', 148, 107, 30, L['acc'], a=cl(ip), sc=ip)
    if fp > .9 and t > 3.4: c.drawRoundRect(skia.Rect(236, 58, 304, 156), 16, 16, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=1.2, Color=col(L['acc'], 80 * cl((t - 3.4) / .6))))
    for d in ds:
        pp = eob(pg(t, d['pop'], .45)); r0 = d['r'] * max(0, pp); tp = pg(t, d['go'], DUR_TRAVEL); e = eio3(tp); px, py = at(d['path'], e)
        if not d['keep']:
            f = cl((e - .55) / .45); r0 *= (1 - .7 * f); a = 1 - f
            if r0 > .2 and a > 0: c.drawCircle(px, py, r0, x.P(Color=col(L['dim'], 255 * a)))
        else:
            r1 = r0 * (1 + .4 * eo3(pg(t, d['go'] + DUR_TRAVEL * .95, .5))); x.orb(px, py, r1)
            ra = pg(t, d['go'] + DUR_TRAVEL, .8)
            if 0 < ra < 1: c.drawCircle(px, py, r1 + 24 * eo3(ra), x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=2, Color=col(L['acc'], 200 * (1 - ra))))
    for d in ds:
        if d['keep']: x.burst(d['tg'][0], d['tg'][1], d['go'] + DUR_TRAVEL, 22, 7)

def curve_pts(sp, ghost=False):
    pts = []
    for i in range(61):
        u = i / 60; base = 22 + (150 if not ghost else 105) * math.exp(-3.4 * u) if not ghost else 60 + 105 * math.exp(-1.2 * u)
        wob = (9 * math.exp(-4 * u) * math.sin(u * 26) if not ghost else 5 * math.sin(u * 14))
        pts.append((26 + 274 * u, base + wob))
    return pts
CK = (0.28, 0.6, 1.0); CKT = (5.0, 5.8, 6.6)
def plan_curve(sp): return dict(taps=[1.0, 1.2, 1.4, 1.6, 1.8, 2.0, 2.2, 2.4, 2.6], drop=4.0, accents=list(CKT))
def draw_curve(x, sp):
    c, t, L = x.c, x.t, x.L
    ap = eo3(pg(t, 1.0, .8)); gp = [pg(t, 1.2 + .2 * i, .4) for i in range(4)]
    for i in range(4):
        if gp[i] > 0: x.line([(26, 34 + i * 44), (26 + 274 * eo3(gp[i]), 34 + i * 44)], 1, L['dim'], a=110)
    x.line(partial([(26, 14), (26, 196), (304, 196)], ap), 2.2, L['sub'], a=200)
    gh = curve_pts(sp, True); gg = eio3(pg(t, 1.6, 1.0))
    if gg > 0: x.line(partial(gh, gg), 2.5, L['dim'], dash=[6, 6])
    main = curve_pts(sp); u = eio3(pg(t, 4.0, 2.6))
    if u > 0:
        pts = partial(main, u); p = skia.Path(); p.moveTo(pts[0][0], 196); [p.lineTo(*q) for q in pts]; p.lineTo(pts[-1][0], 196); p.close()
        fp = x.P(); fp.setShader(skia.GradientShader.MakeLinear([(0, 20), (0, 196)], [col(L['acc'], 90), col(L['acc2'], 0)])); c.drawPath(p, fp)
        x.line(pts, 4, L['acc'], L['acc2'], grad=((26, 40), (300, 190)))
        hx, hy = pts[-1]
        for k in range(1, 7):
            j = max(0, len(pts) - 1 - k * 2); x.glow(pts[j][0], pts[j][1], 5 - k * .6, L['acc'], 120 - k * 16, 4)
        x.orb(hx, hy, 8)
    for i, uc in enumerate(CK):
        tt = CKT[i]; mx, my = at(main, uc)
        pp = eob(pg(t, tt, .4))
        if pp > 0: c.drawCircle(mx, my, 6 * pp, x.P(Color=col(L['bg'][0]))); c.drawCircle(mx, my, 6 * pp, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=2.2, Color=col(L['acc'])))
        x.burst(mx, my, tt, 26, 8)
    ip = eob(pg(t, 6.8, .5)); x.glow(274, 52, 24 * ip, L['acc2'], 90 * ip, 12); x.icon('chart-line', 274, 52, 32, L['acc'], a=cl(ip), sc=ip)

LY = (40, 82, 124, 166); LH = (4.4, 4.9, 5.4, 5.9)
def plan_layers(sp): return dict(taps=[1.0, 1.4, 1.8, 2.2, 2.6, 3.0], drop=4.0, accents=list(LH) + [7.2])
def draw_layers(x, sp):
    c, t, L = x.c, x.t, x.L; hi = sp['mp'].get('hi', 2)
    ip = eo3(pg(t, 1.0, .6)); x.glow(40, 107, 22 * ip, L['acc2'], 70 * ip, 12); x.icon('database', 40, 107, 28, L['acc'], a=ip)
    # beam: top of stack down through the layers, time-keyed to the hits
    LX = 150
    ky = [(3.9, 8)] + [(LH[i], LY[i]) for i in range(4)] + [(6.1, 196)]
    for i in range(4):
        sl = eo3(pg(t, 1.0 + .4 * i, .7)); lx = LX + (1 - sl) * 150 * (1 if i % 2 else -1)
        if sl <= 0: continue
        fl = 0 if t < LH[i] else math.exp(-(t - LH[i]) * 3.2); hl = i == hi
        y = LY[i]; sk = 20; x0, x1 = lx - 62, lx + 62
        p = skia.Path(); p.moveTo(x0 + sk, y - 16); p.lineTo(x1 + sk, y - 16); p.lineTo(x1, y + 16); p.lineTo(x0, y + 16); p.close()
        if fl > .02 or hl and t > LH[i]: x.glow(lx + 10, y, 60, L['acc'], 80 * (fl + (.4 if hl and t > LH[i] else 0)), 14)
        fpt = x.P(); fpt.setShader(skia.GradientShader.MakeLinear([(x0, y), (x1, y)], [col(L['card'][0], 255 * sl), col(L['acc2'] if hl else L['card'][1], (255 if hl else 255) * sl * (.55 if hl else 1))])); c.drawPath(p, fpt)
        c.drawPath(p, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=1.6, Color=col(L['acc'], (120 + 120 * fl + (90 if hl else 0)) * sl)))
        for k in range(5): c.drawCircle(lx - 36 + k * 18 + 10, y, 2.2, x.P(Color=col(L['acc'], (90 + 140 * fl) * sl)))
    if t >= 3.9:
        yy = at([(0, k[1]) for k in ky] and [(a, b) for a, b in ky], 0)
        ts = [k[0] for k in ky]; ys = [k[1] for k in ky]
        by = float(np.interp(t, ts, ys)); a = cl(pg(t, 3.9, .15)) * (1 - pg(t, 6.1, .3))
        if a > 0: x.line([(LX, 0), (LX, by)], 2, L['acc'], a=70 * a); x.orb(LX, by, 6, a)
    rp = pg(t, 6.2, 1.0)
    cx, cy = 276, 107
    x.line(partial([(206, 170), (232, 134), (cx - 29, cy + 4)], eo3(pg(t, 6.0, .5))), 2.2, L['acc'], a=190)
    if t > 6.0:
        c.drawCircle(cx, cy, 28, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=5, Color=col(L['dim'], 120)))
        pa = skia.Path(); pa.addArc(skia.Rect(cx - 28, cy - 28, cx + 28, cy + 28), -90, 360 * eio3(rp))
        ap_ = x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=5, StrokeCap=skia.Paint.kRound_Cap); ap_.setShader(skia.GradientShader.MakeLinear([(cx - 28, cy), (cx + 28, cy)], [col(L['acc']), col(L['acc2'])])); c.drawPath(pa, ap_)
        x.icon('target', cx, cy, 26, L['acc'], a=eo3(pg(t, 6.6, .5)))
    x.burst(cx, cy, 7.2, 40, 12)


FLOW_ICONS = ('database', 'filter', 'adjustments', 'cpu', 'target')
def flow_geom(sp):
    n = int(sp['mp'].get('n', 4)); loop = bool(sp['mp'].get('loop', False))
    xs = [58 + i * (214 / (n - 1)) for i in range(n)]; ys = [96 + (-30 if i % 2 == 0 else 30) for i in range(n)]
    nt = [1.0 + .45 * i for i in range(n)]; arr = [3.6 + .5 * (i + 1) for i in range(n - 1)]
    return dict(n=n, loop=loop, pts=list(zip(xs, ys)), nt=nt, arr=arr, lp=3.6 + .5 * n + .3)
def plan_flow(sp):
    g = flow_geom(sp); return dict(taps=g['nt'] + [3.6], drop=4.0, accents=g['arr'] + ([g['lp']] if g['loop'] else []))
def draw_flow(x, sp):
    c, t, L = x.c, x.t, x.L; g = flow_geom(sp); P_ = g['pts']; n = g['n']
    icons = [FLOW_ICONS[0]] + [FLOW_ICONS[1 + (i - 1) % 3] for i in range(1, n - 1)] + [FLOW_ICONS[4]]
    for i in range(n - 1):
        lp = eo3(pg(t, g['nt'][i] + .3, .5))
        if lp > 0: x.line(partial([P_[i], P_[i + 1]], lp), 2.4, L['sub'], a=170, dash=[6, 5])
    if g['loop']:
        lq = eo3(pg(t, g['lp'], .9)); pts = [P_[-1], (P_[-1][0], 180), (P_[0][0], 180), P_[0]]
        if lq > 0: x.line(partial(pts, lq), 2.4, L['acc2'], a=200)
    # packet travelling the chain
    if t >= 3.6:
        for k in range(n - 1):
            u = pg(t, 3.6 + .5 * k, .5)
            if 0 < u < 1:
                a_, b_ = P_[k], P_[k + 1]; px, py = a_[0] + (b_[0] - a_[0]) * eio3(u), a_[1] + (b_[1] - a_[1]) * eio3(u)
                x.orb(px, py, 6, 1.0)
        if g['loop']:
            u = pg(t, g['lp'], .9)
            if 0 < u < 1: pts = [P_[-1], (P_[-1][0], 180), (P_[0][0], 180), P_[0]]; q = at(pts, eio3(u)); x.orb(q[0], q[1], 5, 1.0)
    for i, (px, py) in enumerate(P_):
        pp = eob(pg(t, g['nt'][i], .45))
        if pp <= 0: continue
        arr = g['arr'][i - 1] if i > 0 else 3.6; fl = math.exp(-(t - arr) * 3.0) if t >= arr else 0
        x.glow(px, py, 30 * pp, L['acc'], (50 + 110 * fl) * pp, 12)
        c.drawCircle(px, py, 22 * pp, x.P(Color=col(L['card'][0], 255)))
        c.drawCircle(px, py, 22 * pp, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=2.0 + 1.4 * fl, Color=col(L['acc2'] if i == n - 1 else L['acc'])))
        x.icon(icons[i], px, py, 24, L['acc'], a=cl(pp), sc=pp)
        if t >= arr: x.burst(px, py, arr, 20, 6)


CMP_T = dict(b1=1.0, b2=2.8, ar=5.0, pulse=6.2)
def plan_compare(sp): return dict(taps=[1.0, 1.3, 1.6, 2.8, 3.1, 3.4], drop=4.0, accents=[CMP_T['b2'] + 1.0, CMP_T['ar'], CMP_T['pulse']])
def draw_compare(x, sp):
    c, t, L = x.c, x.t, x.L; mp = sp['mp']; h1, h2 = mp.get('before', 30) / 100.0, mp.get('after', 80) / 100.0
    base = 184; H_ = 118
    x.line([(30, base), (300, base)], 2.2, L['sub'], a=190)
    for k, (cx, hh, tt, hot) in enumerate(((100, h1, CMP_T['b1'], False), (230, h2, CMP_T['b2'], True))):
        u = eo3(pg(t, tt, 1.1)); hgt = H_ * hh * u
        if u <= 0: continue
        r = skia.RRect.MakeRectXY(skia.Rect(cx - 34, base - hgt, cx + 34, base), 8, 8)
        fp = x.P(); fp.setShader(skia.GradientShader.MakeLinear([(0, base - hgt), (0, base)], [col(L['acc'] if hot else L['dim'], 235 if hot else 150), col(L['acc2'] if hot else L['card'][1], 200 if hot else 120)])); 
        if hot: x.glow(cx, base - hgt, 40, L['acc'], 80 * u, 14)
        c.drawRRect(r, fp); c.drawRRect(r, x.P(Style=skia.Paint.kStroke_Style, StrokeWidth=1.6, Color=col(L['acc'] if hot else L['sub'], 200)))
        ic = ('target' if h2 >= h1 else 'trending-down') if hot else 'database'; ip = eob(pg(t, tt + .9, .45)); x.icon(ic, cx, base - hgt - 22, 26, L['acc'] if hot else L['sub'], a=cl(ip), sc=ip)
    ap = eo3(pg(t, CMP_T['ar'], .8))
    if ap > 0:
        y1 = base - H_ * h1 - 40; y2 = base - H_ * h2 - 40
        x.line(partial([(100, y1), (165, min(y1, y2) - 16), (230, y2)], ap), 3, L['acc'], L['acc2'], grad=((100, 40), (230, 40)))
        if ap > .9:
            import math as _m
            _my = min(y1, y2) - 16; _dx, _dy = 65.0, y2 - _my; _n = _m.hypot(_dx, _dy); _ux, _uy = _dx / _n, _dy / _n; _px, _py = -_uy, _ux
            ah = [(230 + _ux * 4, y2 + _uy * 4), (230 - _ux * 12 + _px * 7, y2 - _uy * 12 + _py * 7), (230 - _ux * 12 - _px * 7, y2 - _uy * 12 - _py * 7)]; pa = skia.Path(); pa.moveTo(*ah[0]); pa.lineTo(*ah[1]); pa.lineTo(*ah[2]); pa.close(); c.drawPath(pa, x.P(Color=col(L['acc2'])))
        if ap > .95: x.burst(230, y2, CMP_T['ar'] + .6, 26, 8)
    pl = pg(t, CMP_T['pulse'], .6)
    if pl > 0: x.glow(230, base - H_ * h2, 60 * eo3(pl), L['acc2'], 90 * (1 - pl), 16)
MOTIFS = {'funnel': (plan_funnel, draw_funnel), 'curve': (plan_curve, draw_curve), 'layers': (plan_layers, draw_layers), 'flow': (plan_flow, draw_flow), 'compare': (plan_compare, draw_compare)}
T_CARD = (2.0, 4.2, 6.6); T_CLOSE, T_SRC = 8.4, 8.7

def events(sp):
    pl = MOTIFS[sp['motif']][0](sp); taps = sorted(set(round(v, 1) for v in pl['taps'] + [T_CARD[0]]))
    acc = sorted(set(round(v, 1) for v in pl['accents'] + [T_CARD[1], T_CARD[2], T_CLOSE]))
    return dict(taps=taps, accents=acc, drop=pl['drop'])

def sfx_events(sp):
    """(time, class, index-in-group) for every visual event, from the same constants the drawing code uses."""
    ev = [(.05, 'swell', 0), (.4, 'swish', 0)]
    if sp['motif'] == 'scene':
        from . import scene2; ev += scene2.events(sp['scene'])
    elif sp['motif'] == 'funnel':
        ds = funnel_geom(sp); ev += [(d['pop'], 'pop', i) for i, d in enumerate(ds)]
        ev += [(2.8, 'sweep', 0), (3.6, 'icon', 0)]
        for j, d in enumerate(sorted([d for d in ds if d['keep']], key=lambda d: d['go'])):
            ev += [(round(d['go'] + DUR_TRAVEL, 2), 'arrive', j), (round(d['go'] + DUR_TRAVEL, 2), 'sparkle', j)]
    elif sp['motif'] == 'curve':
        ev += [(1.0, 'sweep', 0)] + [(1.2 + .2 * i, 'tick', i) for i in range(4)] + [(1.6, 'soft', 0), (4.0, 'rise', 0)]
        ev += [(CKT[i], 'ping', i) for i in range(3)] + [(CKT[i], 'sparkle', i) for i in range(3)] + [(6.8, 'icon', 0)]
    elif sp['motif'] == 'compare':
        ev += [(CMP_T['b1'], 'rise', 0), (CMP_T['b1'] + .9, 'icon', 0), (CMP_T['b2'], 'rise', 1), (CMP_T['b2'] + 1.0, 'hit', 0), (CMP_T['b2'] + 1.1, 'sparkle', 0), (CMP_T['ar'], 'sweep', 0), (CMP_T['ar'] + .6, 'ping', 0), (CMP_T['pulse'], 'arrive', 0)]
    elif sp['motif'] == 'flow':
        g = flow_geom(sp); ev += [(g['nt'][i], 'pop', i) for i in range(g['n'])] + [(g['nt'][i] + .3, 'tick', i) for i in range(g['n'] - 1)]
        ev += [(3.6, 'sweep', 0)] + [(g['arr'][i], 'ping', i) for i in range(g['n'] - 1)] + [(g['arr'][-1], 'sparkle', 0)]
        if g['loop']: ev += [(g['lp'], 'rise', 0)]
    else:
        ev += [(1.0, 'icon', 0)] + [(1.0 + .4 * i, 'slide', i) for i in range(4)] + [(3.9, 'zap', 0)] + [(LH[i], 'hit', i) for i in range(4)]
        ev += [(6.0, 'rise', 0), (6.6, 'icon', 1), (7.2, 'sparkle', 0)]
    ev += [(T_CARD[k], 'card', k) for k in range(3)] + [(T_CLOSE, 'close', 0), (T_SRC, 'tick', 5)]
    return sorted(ev)
TW = 338 - 22 - 70 - 14
def _lines(tx, z, tw=TW):
    f = skia.Font(FB, z)
    if f.measureText(tx) <= tw: return [tx]
    w = tx.split(); best = None
    for k in range(1, len(w)):
        m = max(f.measureText(' '.join(w[:k])), f.measureText(' '.join(w[k:])))
        if best is None or m < best[0]: best = (m, [' '.join(w[:k]), ' '.join(w[k:])])
    return best[1] if best and best[0] <= tw else None
def card_size(texts, tw=TW): return next((z for z in (14.5, 14, 13.5, 13, 12.5, 12, 11.5, 11) if all(_lines(q, z, tw) for q in texts)), 11)
def frame(sp, t):
    L = sp['look'] if isinstance(sp['look'], dict) else LOOKS[sp['look']]; surf = skia.Surface(W * S, H * S); c = surf.getCanvas(); c.scale(S, S)
    p = skia.Paint(); p.setShader(skia.GradientShader.MakeLinear([(0, 0), (0, H)], [col(L['bg'][0]), col(L['bg'][1]), col(L['bg'][2])], [0, .5, 1])); c.drawRect(skia.Rect(0, 0, W, H), p)
    zz = 1 + .025 * t / 10; c.translate(W / 2, H / 2); c.scale(zz, zz); c.translate(-W / 2, -H / 2)
    x = Ctx(c, L, t); L = dict(L); L['bg'] = L['bg']; x.L = L
    u = eo3(pg(t, 0, .6)); tl_, tsz = x.wrap(sp['title'], 316, 26, 18); x.text(tl_[0] if len(tl_) == 1 else ' '.join(tl_), 180, 66 + (1 - u) * 14, tsz, L['acc'], a=u); x.text(sp['subtitle'], 180, 92 + (1 - u) * 14, 12.5, L['sub'], a=u, bold=False)
    hp = eo3(pg(t, .4, .6))
    if hp > 0:
        g = skia.Paint(); g.setShader(skia.GradientShader.MakeRadial((180, HY + HH / 2), 200, [col(L['acc2'], 70 * hp), col(L['acc2'], 0)])); c.drawRect(skia.Rect(0, HY - 30, W, HY + HH + 30), g)
        rr = skia.RRect.MakeRectXY(skia.Rect(HX, HY, HX + HW, HY + HH), 20, 20)
        c.drawRRect(rr, skia.Paint(Color=col(L['panel'], 190 * hp), AntiAlias=True)); c.drawRRect(rr, skia.Paint(Color=col(L['acc'], 55 * hp), AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1))
    c.save(); c.clipRRect(skia.RRect.MakeRectXY(skia.Rect(HX + 2, HY + 2, HX + HW - 2, HY + HH - 2), 18, 18), skia.ClipOp.kIntersect, True); c.translate(HX, HY)
    # ambient motes keep the box alive
    r = random.Random(7)
    for i in range(22):
        bx, by = r.uniform(8, HW - 8), r.uniform(8, HH - 8); ph = r.uniform(0, 6.28)
        c.drawCircle(bx + 5 * math.sin(t * .6 + ph), by + 5 * math.cos(t * .5 + ph), 1.1, x.P(Color=col(L['acc'], hp * (40 + 25 * math.sin(t * 1.3 + ph)))))
    if sp['motif'] == 'scene':
        from . import scene2; scene2.draw(x, sp['scene'], t, 0.0)
    else: MOTIFS[sp['motif']][1](x, sp)
    c.restore()
    CSZ = card_size([q['t'] for q in sp['cards']], 186 if any(q.get('scene') for q in sp['cards']) else TW)  # one size for all cards, up to two balanced lines
    for k, cd in enumerate(sp['cards']):
        cp = eo3(pg(t, T_CARD[k], .55))
        if cp <= 0: continue
        y = CARD_Y[k] + (1 - cp) * 18; rr = skia.RRect.MakeRectXY(skia.Rect(22, y, 338, y + CARD_H), 14, 14)
        sh = skia.Paint(AntiAlias=True, Color=col('#000000', 150 * cp)); sh.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 8)); c.save(); c.translate(0, 5); c.drawRRect(rr, sh); c.restore()
        f = skia.Paint(AntiAlias=True); f.setShader(skia.GradientShader.MakeLinear([(22, y), (338, y + CARD_H)], [col(L['card'][0], 255 * cp), col(L['card'][1], 255 * cp)])); c.drawRRect(rr, f)
        b = skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.2); b.setShader(skia.GradientShader.MakeLinear([(22, y), (338, y + CARD_H)], [col(L['acc'], 200 * cp), col(L['acc2'], 80 * cp)])); c.drawRRect(rr, b)
        if cd.get('scene'):
            from . import scene2
            if max(skia.Font(FB, CSZ).measureText(l_) for l_ in (_lines(cd['t'], CSZ) or [cd['t']])) <= 186:
                c.save(); c.translate(268, y + (CARD_H - 38) / 2); c.clipRect(skia.Rect(0, 0, 66, 38)); scene2.draw(x, cd['scene'], t, T_CARD[k] + .25, mini=True, alpha=.9 * cp); c.restore()
        elif cd.get('mini') in MINIS and cd.get('mini') != 'none' and max(skia.Font(FB, CSZ).measureText(l_) for l_ in (_lines(cd['t'], CSZ) or [cd['t']])) <= 186: draw_mini(x, cd['mini'], y, cp, pg(t, T_CARD[k] + .25, .9), L)
        x.icon(cd['icon'], 50, y + CARD_H / 2, 24, L['acc'], a=cp)
        lines, sz = (_lines(cd['t'], CSZ) or x.fit(cd['t'], TW, CSZ)[0]), CSZ
        for i, ln in enumerate(lines): x.text(ln, 76, y + CARD_H / 2 + 4.5 + (i - (len(lines) - 1) / 2) * 16 * (1 if len(lines) > 1 else 0), sz, '#ffffff', a=cp, anchor='l')
    cp = eo3(pg(t, T_CLOSE, .5)); cl_, csz = x.wrap(sp['closing'], 300, 16, 13.5)
    for i, ln in enumerate(cl_): x.text(ln, 180, 552 + i * 21 + (1 - cp) * 10 + (0 if len(cl_) > 1 else 8), csz, '#ffffff', a=cp)
    sr = eo3(pg(t, T_SRC, .5)); sl_, ssz = x.wrap(sp['source'], 316, 10.5, 8.5)
    for i, ln in enumerate(sl_): x.text(ln, 180, 598 + i * 12, ssz, L['sub'], a=sr * .9, bold=False)
    return surf.makeImageSnapshot()

def audio_wav(sp, path):
    if sp.get('sfx'):
        from . import sfx; return sfx.build(sfx_events(sp), sp['sfx'], path)
    spc = importlib.util.spec_from_file_location('audio', os.path.join(ROOT, 'pipeline', 'audio.py')); au = importlib.util.module_from_spec(spc); spc.loader.exec_module(au)
    au.D = os.path.join(ROOT, 'assets', 'fd'); ev = events(sp)
    gk, pk = sp.get('groove', 'B'), sp.get('pitch', 'mid')
    if sp.get('audio'):
        from . import skiaudio; gk, pk = skiaudio.apply(au, sp['audio'])
    tl = dict(beat=.4, g16=.1, drop=ev['drop'], brk=3.0, items=ev['accents'], dur=10.0, char_times=ev['taps'])
    return au.build(tl, gk, pk, path)


MINIS = ('bars', 'spark', 'ring', 'dots', 'wave', 'none')
def draw_mini(x, kind, y, cp, u, L):
    """Small code-drawn accent on the right of a card, behind the text, animated by u (0..1). Pure decoration: it carries no claim."""
    c = x.c; x0, x1, cy = 268.0, 322.0, y + CARD_H / 2; a = .55 * cp
    P = lambda col_, w=2.0: skia.Paint(AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=w, StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join, Color=col(col_, 255 * a))
    F = lambda col_, al=1.0: skia.Paint(AntiAlias=True, Color=col(col_, 255 * a * al))
    if kind == 'bars':
        for i, hh in enumerate((.35, .6, .5, .9)):
            h = 28 * hh * eo3(cl(u * 1.6 - i * .2)); bx = x0 + 4 + i * 13
            c.drawRRect(skia.RRect.MakeRectXY(skia.Rect(bx, cy + 14 - h, bx + 8, cy + 14), 2, 2), F(L['acc'] if i == 3 else L['acc2'], 1 if i == 3 else .7))
    elif kind == 'spark':
        pts = [(0, .8), (.2, .55), (.4, .65), (.65, .25), (1, .1)]; path = skia.Path(); n = max(2, int(2 + 3 * u))
        for i, (px, py) in enumerate(pts[:n]):
            X, Y = x0 + px * (x1 - x0), cy - 14 + py * 28; path.moveTo(X, Y) if i == 0 else path.lineTo(X, Y)
        c.drawPath(path, P(L['acc']))
        px, py = pts[n - 1]; c.drawCircle(x0 + px * (x1 - x0), cy - 14 + py * 28, 3.2, F(L['acc']))
    elif kind == 'ring':
        r = 13; oval = skia.Rect(x0 + 14 - r + 8, cy - r, x0 + 14 + r + 8, cy + r)
        c.drawArc(oval, 0, 360, False, P(L['acc2'], 3.2)); c.drawArc(oval, -90, 300 * eo3(u), False, P(L['acc'], 3.2))
    elif kind == 'dots':
        for i in range(3):
            c.drawCircle(x0 + 8 + i * 20, cy, 4.2 + (1.5 if i == 2 else 0) * eo3(cl(u * 2 - i * .4)), F(L['acc'] if i == 2 else L['acc2'], eo3(cl(u * 2 - i * .4))))
            if i < 2: c.drawLine(x0 + 13 + i * 20, cy, x0 + 23 + i * 20, cy, P(L['acc2'], 1.5))
    elif kind == 'wave':
        path = skia.Path(); n = int(4 + 24 * eo3(u))
        for i in range(n):
            X = x0 + i * (x1 - x0) / 27; Y = cy + 9 * math.sin(i * .5) * (1 - i / 40)
            path.moveTo(X, Y) if i == 0 else path.lineTo(X, Y)
        c.drawPath(path, P(L['acc']))

def render(sp, out, keyframes=()):
    wav = out + '.wav'; stats = audio_wav(sp, wav); tmp = out + '.v.mp4'
    ff = subprocess.Popen(['ffmpeg', '-loglevel', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgra', '-s', f'{W*S}x{H*S}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '18', tmp], stdin=subprocess.PIPE)
    for i in range(int(10 * FPS)):
        img = frame(sp, i / FPS); ff.stdin.write(img.tobytes())
        if i in keyframes: img.save(f'{out}.f{i}.png', skia.kPNG)
    ff.stdin.close(); ff.wait()
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', tmp, '-i', wav, '-filter_complex', '[1:a]adelay=50|50,apad,atrim=0:10[a]', '-map', '0:v:0', '-map', '[a]', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-t', '10', '-movflags', '+faststart', out], check=True)
    os.remove(tmp); os.remove(wav); return stats
