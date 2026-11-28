"""Template-driven frames: typed hook -> break -> drop -> items. Look (background, palette, font) and sound are chosen per video."""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from . import fx
S = 3; W, H = 360, 640; CW, CH = W * S, H * S; FPS = 30
FD = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fonts') + '/'
FONTFILE = dict(lexend='Lexend%5Bwght%5D.ttf', manrope='Manrope%5Bwght%5D.ttf', sora='Sora%5Bwght%5D.ttf', outfit='Outfit%5Bwght%5D.ttf',
                rubik='Rubik%5Bwght%5D.ttf', figtree='Figtree%5Bwght%5D.ttf', poppins='Poppins-Bold.ttf')
PALETTES = dict(
    forest=dict(base=(2, 5, 3), glow=(10, 38, 14), acc=(176, 232, 84), txt=(232, 240, 228), sub=(160, 185, 155)),
    violet=dict(base=(6, 3, 14), glow=(60, 22, 90), acc=(206, 132, 255), txt=(240, 234, 250), sub=(190, 170, 220)),
    slate=dict(base=(18, 19, 23), glow=(40, 42, 52), acc=(255, 104, 96), txt=(244, 244, 246), sub=(165, 168, 180)),
    ocean=dict(base=(3, 8, 20), glow=(10, 50, 90), acc=(92, 216, 246), txt=(232, 240, 248), sub=(150, 180, 205)),
    amber=dict(base=(5, 4, 3), glow=(80, 46, 8), acc=(255, 190, 70), txt=(250, 242, 228), sub=(200, 180, 145)),
    rose=dict(base=(14, 3, 8), glow=(88, 14, 50), acc=(255, 130, 175), txt=(252, 236, 242), sub=(210, 160, 185)))
BGS = ('glow', 'scan', 'stripes', 'dots', 'gradient')
FONTS = tuple(FONTFILE)
WM = (176, 196, 140); RULE = (42, 42, 42)

def ease(x): x = min(1, max(0, x)); return 1 - (1 - x) ** 3
def dim(c, a): return tuple(int(v * a) for v in c)
def font(name, size, w=700):
    f = ImageFont.truetype(FD + FONTFILE[name], int(size * S))
    if name != 'poppins':
        try: f.set_variation_by_axes([w])
        except Exception: pass
    return f
def rrect(d, box, r, fill=None, outline=None, w=3): d.rounded_rectangle([int(v * S) for v in box], r * S, fill=fill, outline=outline, width=w)
def wrap(d, text, f, maxw):
    words = text.split(); lines = []; cur = ''
    for w_ in words:
        t = (cur + ' ' + w_).strip()
        if d.textlength(t, font=f) / S <= maxw or not cur: cur = t
        else: lines.append(cur); cur = w_
    if cur: lines.append(cur)
    return lines
def watermark(d, ff):
    f = font(ff, 10.75, 450)
    d.text((331 * S, 34 * S), 'AI with Yousef', font=f, fill=WM, anchor='rs'); d.line([(235 * S, 39 * S), (331 * S, 39 * S)], fill=RULE, width=3)
    d.text((28 * S, 616 * S), 'AI with Yousef', font=f, fill=WM, anchor='ls'); d.line([(28 * S, 604 * S), (125 * S, 604 * S)], fill=RULE, width=3)

def make_bg(kind, P):
    yy, xx = np.mgrid[0:CH, 0:CW].astype(np.float32)
    base = np.array(P['base'], np.float32); glow = np.array(P['glow'], np.float32)
    if kind in ('glow', 'scan'):
        g = np.clip(1 - np.sqrt(((xx / CW) - .5) ** 2 + ((yy / CH) - .42) ** 2) / .8, 0, 1) ** 1.8
        a = base + g[:, :, None] * glow
        if kind == 'scan': a[::6] *= .55
    elif kind == 'gradient':
        t = (yy / CH)[:, :, None]; a = glow * .5 * (1 - t) + base * t + base * .3
    else:
        a = np.zeros((CH, CW, 3), np.float32) + base
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    if kind == 'stripes':
        c = tuple(int(v) for v in (base + (glow - base) * .35))
        for x in range(-CH, CW, 54 * S // 3 * 3): d.line([(x, 0), (x + CH, CH)], fill=c, width=14)
    if kind == 'dots':
        c = tuple(int(v) for v in (base + (glow - base) * .5))
        for x in range(0, W, 24):
            for y in range(0, H, 24): d.ellipse([x * S - 2, y * S - 2, x * S + 2, y * S + 2], fill=c)
    return im

def timeline(bpm, hook_lines, n_items, hold_beats=4):
    beat = 60.0 / bpm; g16 = beat / 4; nch = sum(len(l) for l in hook_lines)
    typed_end = (4 + nch) * g16
    brk = math.ceil((typed_end + beat * .5) / beat) * beat
    drop = brk + beat
    items = [round(drop + 2 * beat * (k + 1), 4) for k in range(n_items)]
    dur = round(items[-1] + hold_beats * beat, 3)
    return dict(beat=beat, g16=g16, brk=round(brk, 4), drop=round(drop, 4), items=items, dur=dur, bpm=bpm,
                char_times=[round((4 + c) * g16, 4) for c in range(nch)])

class Video:
    def __init__(self, spec, look, tl):
        self.s, self.look, self.tl = spec, look, tl
        self.P = PALETTES[look['palette']]; self.ff = look['font']
        self._bg = make_bg(look['bg'], self.P)
    def bg(self): return self._bg.copy()
    def typed(self, d, t):
        g16 = self.tl['g16']; n = int(max(0, math.floor(t / g16 - 4 + 1e-6) + 1)); c = 0
        f = font(self.ff, 24, 700); lines = self.s['hook']
        for li, ln in enumerate(lines):
            vis = ln[:max(0, n - c)]; c += len(ln); y = 290 + li * 36
            x0 = 180 - d.textlength(ln, font=f) / S / 2
            if vis: d.text((x0 * S, y * S), vis, font=f, fill=self.P['txt'], anchor='ls')
            if (n < c and n >= c - len(ln)) or (li == len(lines) - 1 and n >= c):
                cx = x0 + d.textlength(vis, font=f) / S
                if n < c or int(t * 3) % 2 == 0: d.rectangle([(cx + 2) * S, (y - 22) * S, (cx + 12) * S, (y + 2) * S], fill=self.P['acc'])
    def hook_img(self, t):
        im = self.bg(); d = ImageDraw.Draw(im); watermark(d, self.ff); self.typed(d, t); return im
    def frame(self, t):
        tl = self.tl; drop = tl['drop']
        if t < drop: return self.hook_img(t)
        im = self.bg(); d = ImageDraw.Draw(im); watermark(d, self.ff)
        if t < drop + .25: im = Image.blend(im, self.hook_img(drop - .01), 1 - ease((t - drop) / .22)); d = ImageDraw.Draw(im); watermark(d, self.ff)
        P = self.P; s = self.s; e = ease((t - drop) / .33)
        d.text((180 * S, (92 - (1 - e) * 20) * S), s['title'], font=font(self.ff, 24, 800), fill=dim(P['acc'], e), anchor='mm')
        d.text((180 * S, 128 * S), s['subtitle'], font=font(self.ff, 11, 500), fill=dim(P['sub'], e), anchor='mm')
        getattr(self, 't_' + s['template'])(d, t)
        last = tl['items'][-1]
        if t >= last:
            ee = ease((t - last) / .33)
            d.text((180 * S, 538 * S), s['closing'], font=font(self.ff, 12.5, 600), fill=dim(P['txt'], ee), anchor='mm')
            d.text((180 * S, 574 * S), 'Source: ' + s['source_name'], font=font(self.ff, 8.5, 400), fill=dim(P['sub'], ee * .8), anchor='mm')
        return im
    def _rows(self, n):
        return [200 + k * (300 // n) for k in range(n)]
    def t_steps(self, d, t):
        P = self.P; its = self.s['items']; n = len(its)
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = self._rows(n)[j]; xo = int((1 - ee) * 30 * S)
            d.ellipse([34 * S, (y - 14) * S, 62 * S, (y + 14) * S], outline=dim(P['acc'], ee), width=4)
            d.text((48 * S, y * S), str(j + 1), font=font(self.ff, 13, 800), fill=dim(P['acc'], ee), anchor='mm')
            d.text((76 * S + xo, (y - 2) * S), it['head'], font=font(self.ff, 15, 700), fill=dim(P['txt'], ee), anchor='ls')
            fd = font(self.ff, 10, 400)
            for q, ln in enumerate(wrap(d, it['detail'], fd, 240)[:2]): d.text((76 * S + xo, (y + 14 + q * 13) * S), ln, font=fd, fill=dim(P['sub'], ee), anchor='ls')
    def t_cards(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); step = 300 // n
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = 176 + j * step; xo = int((1 - ee) * 60 * S); h = step - 14
            rrect(d, (24, y, 336, y + h), 14, fill=dim(mix(P['base'], P['glow'], .7), ee)); d.rectangle([24 * S + xo, (y + 10) * S, 29 * S + xo, (y + h - 10) * S], fill=dim(P['acc'], ee))
            d.text((46 * S + xo, (y + 30) * S), it['head'], font=font(self.ff, 15, 700), fill=dim(P['txt'], ee), anchor='ls')
            fd = font(self.ff, 9.6, 400)
            for q, ln in enumerate(wrap(d, it['detail'], fd, 270)[:2]): d.text((46 * S + xo, (y + 48 + q * 13) * S), ln, font=fd, fill=dim(P['sub'], ee), anchor='ls')
    def t_flow(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); ys = [195 + k * (330 // n) for k in range(n)]; hh = min(34, 150 // n)
        for j in range(n - 1):
            if t >= self.tl['items'][j + 1]:
                d.line([(180 * S, (ys[j] + hh) * S), (180 * S, (ys[j + 1] - hh) * S)], fill=dim(P['acc'], .5), width=4)
                ph = ((t - self.tl['items'][j + 1]) * 1.4) % 1.0; yy = ys[j] + hh + ph * (ys[j + 1] - ys[j] - 2 * hh)
                d.ellipse([(180 - 5) * S, (yy - 5) * S, (180 + 5) * S, (yy + 5) * S], fill=P['acc'])
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = ys[j]; xo = int((1 - ee) * 50 * S)
            rrect(d, (40, y - hh, 320, y + hh), 14, fill=dim(mix(P['base'], P['glow'], .7), ee), outline=dim(P['acc'], ee), w=4)
            d.ellipse([58 * S + xo, (y - 18) * S, 94 * S + xo, (y + 18) * S], fill=dim(P['acc'], ee))
            d.text((76 * S + xo, y * S), str(j + 1), font=font(self.ff, 18, 800), fill=P['base'], anchor='mm')
            d.text((108 * S + xo, (y - 3) * S), it['head'], font=font(self.ff, 16, 700), fill=dim(P['txt'], ee), anchor='ls')
            fd = font(self.ff, 9.6, 400)
            for q, ln in enumerate(wrap(d, it['detail'], fd, 200)[:2]): d.text((108 * S + xo, (y + 13 + q * 12) * S), ln, font=fd, fill=dim(P['sub'], ee), anchor='ls')

def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def fx_plan(tl):
    return dict(push=(.5, tl['brk']), brk=(tl['brk'], tl['drop']), drop=tl['drop'], whips=tl['items'], pulses=[])
def frames(v):
    p = fx_plan(v.tl); n = int(round(v.tl['dur'] * FPS))
    for i in range(n): yield fx.frame(v.frame(i / FPS).convert('RGB'), i / FPS, p)
