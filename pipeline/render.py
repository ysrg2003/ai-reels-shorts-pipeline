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
def fit(d, text, name, size, w, maxw, minscale=.6):
    """Shrink the font until the text fits maxw (logical px)."""
    sz = size
    while sz > size * minscale:
        f = font(name, sz, w)
        if d.textlength(text, font=f) / S <= maxw: return f
        sz -= .5
    return font(name, size * minscale, w)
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


ICOND = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'icons')
_ic = {}
def lucide_names():
    import json
    try: return json.load(open(ICOND + '/index.json'))
    except Exception: return []
def _mask(name, px):
    key = (name, px)
    if key not in _ic:
        import io, cairosvg
        svg = open('%s/%s.svg' % (ICOND, name)).read().replace('currentColor', '#ffffff').replace('stroke-width="2"', 'stroke-width="1.8"')
        png = cairosvg.svg2png(bytestring=svg.encode(), output_width=px, output_height=px)
        _ic[key] = Image.open(io.BytesIO(png)).convert('RGBA').split()[3]
    return _ic[key]
def icon(d, name, cx, cy, c, k=1.0):
    if os.path.exists('%s/%s.svg' % (ICOND, name)):
        px = int(34 * k * S); m = _mask(name, px)
        d._image.paste(Image.new('RGB', (px, px), c), (int(cx * S - px / 2), int(cy * S - px / 2)), m); return
    return icon_drawn(d, name, cx, cy, c, k)
def icon_drawn(d, name, cx, cy, c, k=1.0):
    """Line icons (no assets). cx,cy in logical px, k scales."""
    def P(x, y): return ((cx + x * k) * S, (cy + y * k) * S)
    w = max(2, int(4 * k)); a = lambda x0, y0, x1, y1: [P(x0, y0), P(x1, y1)]
    if name == 'toggle':
        d.rounded_rectangle([*P(-16, -9), *P(16, 9)], 9 * k * S, outline=c, width=w); d.ellipse([*P(4, -6), *P(14, 6)], fill=c)
    elif name == 'clock':
        d.ellipse([*P(-14, -14), *P(14, 14)], outline=c, width=w); d.line(a(0, 0, 0, -9), fill=c, width=w); d.line(a(0, 0, 7, 3), fill=c, width=w)
    elif name == 'lock':
        d.rectangle([*P(-12, -2), *P(12, 13)], outline=c, width=w); d.arc([*P(-8, -15), *P(8, 5)], 180, 360, fill=c, width=w)
    elif name == 'briefcase':
        d.rounded_rectangle([*P(-14, -8), *P(14, 11)], 3 * k * S, outline=c, width=w); d.rectangle([*P(-5, -13), *P(5, -8)], outline=c, width=w)
    elif name == 'search':
        d.ellipse([*P(-12, -12), *P(5, 5)], outline=c, width=w); d.line(a(3, 3, 13, 13), fill=c, width=w)
    elif name == 'docs':
        for q in range(3): d.rectangle([*P(-12 + q * 7, -14 + q * 4), *P(4 + q * 7, 4 + q * 4)], outline=c, width=max(2, w - 1))
    elif name == 'chat':
        d.rounded_rectangle([*P(-15, -12), *P(15, 7)], 6 * k * S, outline=c, width=w); d.polygon([P(-6, 7), P(-8, 15), P(2, 7)], fill=c)
    elif name == 'gear':
        d.ellipse([*P(-8, -8), *P(8, 8)], outline=c, width=w)
        for q in range(8):
            ang = q * math.pi / 4; d.line([P(11 * math.cos(ang), 11 * math.sin(ang)), P(15 * math.cos(ang), 15 * math.sin(ang))], fill=c, width=w)
    elif name == 'check':
        d.line([P(-12, 0), P(-4, 9), P(13, -10)], fill=c, width=w + 1, joint='curve')
    elif name == 'warning':
        d.polygon([P(0, -14), P(15, 12), P(-15, 12)], outline=c, width=w); d.line(a(0, -5, 0, 4), fill=c, width=w); d.ellipse([*P(-1.5, 7), *P(1.5, 10)], fill=c)
    elif name == 'database':
        d.ellipse([*P(-13, -14), *P(13, -6)], outline=c, width=w); d.line(a(-13, -10, -13, 10), fill=c, width=w); d.line(a(13, -10, 13, 10), fill=c, width=w); d.arc([*P(-13, 6), *P(13, 14)], 0, 180, fill=c, width=w)
    elif name == 'spark':
        d.polygon([P(0, -15), P(4, -4), P(15, 0), P(4, 4), P(0, 15), P(-4, 4), P(-15, 0), P(-4, -4)], outline=c, width=max(2, w - 1))
    elif name == 'brain':
        d.ellipse([*P(-14, -11), *P(0, 5)], outline=c, width=w); d.ellipse([*P(-1, -11), *P(14, 5)], outline=c, width=w); d.line(a(0, -11, 0, 14), fill=c, width=w)
    else:  # dot
        d.ellipse([*P(-6, -6), *P(6, 6)], fill=c)
ICONS = ('toggle', 'clock', 'lock', 'briefcase', 'search', 'docs', 'chat', 'gear', 'check', 'warning', 'database', 'spark', 'brain')
MOTIFS = ('none', 'brackets', 'orb', 'rule')

class Video:
    def __init__(self, spec, look, tl):
        self.s, self.look, self.tl = spec, look, tl
        self.P = PALETTES[look['palette']]; self.ff = look['font']
        self._bg = make_bg(look['bg'], self.P)
        if look.get('motif') == 'orb':
            from PIL import ImageChops, ImageFilter
            ov = Image.new('RGB', (CW, CH), (0, 0, 0)); ImageDraw.Draw(ov).ellipse([30 * S, -110 * S, 330 * S, 190 * S], fill=dim(self.P['acc'], .16))
            self._bg = ImageChops.add(self._bg, ov.filter(ImageFilter.GaussianBlur(45 * S)))
    def bg(self): return self._bg.copy()
    def typed(self, d, t):
        g16 = self.tl['g16']; n = int(max(0, math.floor(t / g16 - 4 + 1e-6) + 1)); c = 0
        lines = self.s['hook']; f = font(self.ff, 24, 700)
        for ln in lines: f = min((f, fit(d, ln, self.ff, 24, 700, 320)), key=lambda z: z.size)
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
        self.motif(d, e)
        ty = 92
        if s.get('icon'): icon(d, s['icon'], 180, 62, dim(P['acc'], e), 1.0); ty = 108
        d.text((180 * S, (ty - (1 - e) * 20) * S), s['title'], font=fit(d, s['title'], self.ff, 24, 800, 300), fill=dim(P['acc'], e), anchor='mm')
        d.text((180 * S, (ty + 36) * S), s['subtitle'], font=fit(d, s['subtitle'], self.ff, 11, 500, 300), fill=dim(P['sub'], e), anchor='mm')
        getattr(self, 't_' + s['template'])(d, t)
        last = tl['items'][-1]
        if t >= last:
            ee = ease((t - last) / .33)
            d.text((180 * S, 538 * S), s['closing'], font=fit(d, s['closing'], self.ff, 12.5, 600, 320), fill=dim(P['txt'], ee), anchor='mm')
            d.text((180 * S, 574 * S), 'Source: ' + s['source_name'], font=font(self.ff, 8.5, 400), fill=dim(P['sub'], ee * .8), anchor='mm')
        return im
    def motif(self, d, e):
        P = self.P; m = self.look.get('motif', 'none')
        if m == 'brackets':
            c = dim(P['acc'], e * .6); L = 22
            for (x, y, sx, sy) in ((18, 60, 1, 1), (342, 60, -1, 1), (18, 590, 1, -1), (342, 590, -1, -1)):
                d.line([(x * S, (y + sy * L) * S), (x * S, y * S), ((x + sx * L) * S, y * S)], fill=c, width=4)
        elif m == 'rule':
            d.line([(120 * S, 150 * S), (240 * S, 150 * S)], fill=dim(P['acc'], e * .7), width=5)

    def t_loop(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); cx, cy, r = 180, 335, 105
        pos = [(cx + r * math.sin(2 * math.pi * k / n), cy - r * math.cos(2 * math.pi * k / n)) for k in range(n)]
        for j in range(n):
            nxt = (j + 1) % n
            if t >= self.tl['items'][min(nxt, n - 1)] or (nxt == 0 and t >= self.tl['items'][-1]):
                d.line([(pos[j][0] * S, pos[j][1] * S), (pos[nxt][0] * S, pos[nxt][1] * S)], fill=dim(P['acc'], .45), width=4)
        if t >= self.tl['items'][-1]:
            ph = ((t - self.tl['items'][-1]) * .6) % 1.0; q = int(ph * n); f = ph * n - q; a, b = pos[q % n], pos[(q + 1) % n]
            d.ellipse([(a[0] + (b[0] - a[0]) * f - 6) * S, (a[1] + (b[1] - a[1]) * f - 6) * S, (a[0] + (b[0] - a[0]) * f + 6) * S, (a[1] + (b[1] - a[1]) * f + 6) * S], fill=P['acc'])
        if self.s.get('center'): d.text((cx * S, cy * S), self.s['center'], font=font(self.ff, 12, 700), fill=dim(P['sub'], ease((t - self.tl['items'][0]) / .5)), anchor='mm')
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); x, y = pos[j]
            d.ellipse([(x - 22) * S, (y - 22) * S, (x + 22) * S, (y + 22) * S], fill=dim(mix(P['base'], P['glow'], .8), ee), outline=dim(P['acc'], ee), width=4)
            if it.get('icon'): icon(d, it['icon'], x, y, dim(P['acc'], ee), .8)
            else: d.text((x * S, y * S), str(j + 1), font=font(self.ff, 15, 800), fill=dim(P['acc'], ee), anchor='mm')
            lab = font(self.ff, 11.5, 700); yy = y + 36 if y >= cy else y - 44
            d.text((x * S, yy * S), it['head'], font=lab, fill=dim(P['txt'], ee), anchor='mm')
            d.text((x * S, (yy + 14) * S), it['detail'][:34], font=font(self.ff, 8.5, 400), fill=dim(P['sub'], ee), anchor='mm')
    def t_bars(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); mx = max(float(i['value']) for i in its) or 1; step = 300 // n
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .5); y = 190 + j * step
            d.text((34 * S, y * S), it['head'], font=font(self.ff, 13, 700), fill=dim(P['txt'], ee), anchor='ls')
            d.text((326 * S, y * S), it['detail'], font=font(self.ff, 10, 500), fill=dim(P['sub'], ee), anchor='rs')
            L = 292 * float(it['value']) / mx * ee
            rrect(d, (34, y + 10, 326, y + 30), 10, fill=dim(mix(P['base'], P['glow'], .7), ee)); rrect(d, (34, y + 10, 34 + max(L, 10), y + 30), 10, fill=dim(P['acc'], ee))
    def t_chips(self, d, t):
        P = self.P; its = self.s['items']; f = font(self.ff, 15, 700); x, y = 34, 195; cur = None
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .3); w_ = d.textlength(it['head'], font=f) / S + 22
            if x + w_ > 326: x, y = 34, y + 46
            col = P['acc'] if j % 2 == 0 else mix(P['acc'], P['txt'], .55)
            rrect(d, (x, y, x + w_, y + 34), 10, fill=dim(mix(P['base'], col, .25), ee), outline=dim(col, ee), w=3)
            d.text(((x + 11) * S, (y + 18) * S), it['head'], font=f, fill=dim(P['txt'], ee), anchor='lm')
            x += w_ + 8; cur = (it, ee)
        if cur:
            fd = font(self.ff, 10.5, 400)
            for q, ln in enumerate(wrap(d, cur[0]['detail'], fd, 290)[:3]): d.text((180 * S, (400 + q * 15) * S), ln, font=fd, fill=dim(P['sub'], cur[1]), anchor='mm')
    def t_compare(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); cols = self.s.get('columns', ['A', 'B']); step = 270 // n
        for k, (x0, nm) in enumerate(((24, cols[0]), (188, cols[1]))):
            e = ease((t - self.tl['drop'] - .2) / .4)
            rrect(d, (x0, 176, x0 + 148, 206), 10, fill=dim(P['acc'] if k == 0 else mix(P['acc'], P['txt'], .5), e)); d.text(((x0 + 74) * S, 191 * S), nm, font=font(self.ff, 12.5, 800), fill=P['base'], anchor='mm')
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = 222 + j * step; fd = font(self.ff, 10.5, 500)
            d.text((180 * S, (y - 4) * S), it['head'], font=font(self.ff, 9, 700), fill=dim(P['sub'], ee), anchor='mm')
            for x0, key in ((24, 'left'), (188, 'right')):
                rrect(d, (x0, y + 4, x0 + 148, y + step - 18), 10, fill=dim(mix(P['base'], P['glow'], .7), ee))
                for q, ln in enumerate(wrap(d, it[key], fd, 128)[:3]): d.text(((x0 + 74) * S, (y + 20 + q * 13) * S), ln, font=fd, fill=dim(P['txt'], ee), anchor='mm')
    def t_bubbles(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); fd = font(self.ff, 11.5, 500); y = 180
        for j, it in enumerate(its):
            tt = self.tl['items'][j]; lines = wrap(d, it['detail'], fd, 210)[:3]; h = 16 + 15 * len(lines)
            if t >= tt:
                ee = ease((t - tt) / .3); ai = it.get('side', 'ai') == 'ai'; x0 = 28 if ai else 332 - 232
                rrect(d, (x0, y, x0 + 232, y + h), 14, fill=dim(mix(P['base'], P['glow'], .8) if ai else mix(P['base'], P['acc'], .35), ee), outline=dim(P['acc'], ee) if ai else None, w=3)
                d.text(((x0 + 12) * S, (y - 6) * S), 'AI' if ai else 'You', font=font(self.ff, 8.5, 700), fill=dim(P['sub'], ee), anchor='ls')
                for q, ln in enumerate(lines): d.text(((x0 + 14) * S, (y + 20 + q * 15) * S), ln, font=fd, fill=dim(P['txt'], ee), anchor='ls')
            y += h + 24
    def t_scene(self, d, t):
        from . import scene
        if not hasattr(self, '_scene'): self._scene = scene.Scene(self.s['scene'], self.P, self.ff, self.tl)
        self._scene.draw(d._image, t)
    def t_bignum(self, d, t):
        P = self.P; its = self.s['items']; tt = self.tl['items'][0]
        if t >= tt:
            ee = ease((t - tt) / .4); d.text((180 * S, 262 * S), its[0]['head'], font=font(self.ff, 62, 800), fill=dim(P['acc'], ee), anchor='mm')
            d.text((180 * S, 316 * S), its[0]['detail'], font=font(self.ff, 12, 500), fill=dim(P['sub'], ee), anchor='mm')
        for j, it in enumerate(its[1:], 1):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = 372 + (j - 1) * 46
            d.text((180 * S, y * S), it['head'], font=font(self.ff, 14, 700), fill=dim(P['txt'], ee), anchor='mm')
            d.text((180 * S, (y + 16) * S), it['detail'], font=font(self.ff, 9.5, 400), fill=dim(P['sub'], ee), anchor='mm')
    def t_curve(self, d, t):
        """U-shaped curve with a ball stepping to the bottom, one step per item (e.g. gradient descent, training, converging)."""
        P = self.P; its = self.s['items']; n = len(its); drop = self.tl['drop']
        cy = lambda x: 205 + 190 * (1 - ((x - 180) / 140) ** 2) * 0.62 + 0
        e = ease((t - drop) / .6); xs = list(range(30, 331, 3)); m = int(len(xs) * e)
        d.line([(x * S, cy(x) * S) for x in xs[:max(2, m)]], fill=dim(P['acc'], .9), width=7, joint='curve')
        d.text((50 * S, 175 * S), self.s.get('curve_label', 'error'), font=font(self.ff, 10, 600), fill=dim(P['sub'], e), anchor='mm')
        BALL = [52, 98, 135, 162, 178]; k = sum(1 for tt in self.tl['items'] if t >= tt); pos = BALL[0]
        if k > 0:
            prev = BALL[k - 1]; tt = self.tl['items'][k - 1]; nxt = BALL[min(k, 4)]
            pos = prev + (nxt - prev) * ease((t - tt) / .3)
        for j in range(min(k, 4)): d.ellipse([(BALL[j] - 4) * S, (cy(BALL[j]) - 4) * S, (BALL[j] + 4) * S, (cy(BALL[j]) + 4) * S], fill=dim(P['acc'], .55))
        b = ease((t - drop - .3) / .3); Y = mix(P['acc'], (255, 214, 90), .8)
        d.ellipse([(pos - 11) * S, (cy(pos) - 24) * S, (pos + 11) * S, (cy(pos) - 2) * S], fill=dim(Y, b))
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = 408 + j * 30
            d.ellipse([34 * S, (y - 12) * S, 58 * S, (y + 12) * S], outline=dim(P['acc'], ee), width=4)
            d.text((46 * S, y * S), str(j + 1), font=font(self.ff, 12, 800), fill=dim(Y, ee), anchor='mm')
            d.text((70 * S + int((1 - ee) * 30 * S), y * S), it['head'], font=font(self.ff, 14.5, 600), fill=dim(P['txt'], ee), anchor='lm')
    def _rows(self, n):
        return [200 + k * (300 // n) for k in range(n)]
    def t_steps(self, d, t):
        P = self.P; its = self.s['items']; n = len(its)
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = self._rows(n)[j]; xo = int((1 - ee) * 30 * S)
            d.ellipse([34 * S, (y - 14) * S, 62 * S, (y + 14) * S], outline=dim(P['acc'], ee), width=4)
            if it.get('icon'): icon(d, it['icon'], 48, y, dim(P['acc'], ee), .6)
            else: d.text((48 * S, y * S), str(j + 1), font=font(self.ff, 13, 800), fill=dim(P['acc'], ee), anchor='mm')
            d.text((76 * S + xo, (y - 2) * S), it['head'], font=fit(d, it['head'], self.ff, 15, 700, 240), fill=dim(P['txt'], ee), anchor='ls')
            fd = font(self.ff, 10, 400)
            for q, ln in enumerate(wrap(d, it['detail'], fd, 240)[:2]): d.text((76 * S + xo, (y + 14 + q * 13) * S), ln, font=fd, fill=dim(P['sub'], ee), anchor='ls')
    def t_cards(self, d, t):
        P = self.P; its = self.s['items']; n = len(its); step = 300 // n
        for j, it in enumerate(its):
            tt = self.tl['items'][j]
            if t < tt: continue
            ee = ease((t - tt) / .33); y = 176 + j * step; xo = int((1 - ee) * 60 * S); h = step - 14
            rrect(d, (24, y, 336, y + h), 14, fill=dim(mix(P['base'], P['glow'], .7), ee)); d.rectangle([24 * S + xo, (y + 10) * S, 29 * S + xo, (y + h - 10) * S], fill=dim(P['acc'], ee))
            if it.get('icon'): icon(d, it['icon'], 312, y + h / 2, dim(P['acc'], ee), .9)
            d.text((46 * S + xo, (y + 30) * S), it['head'], font=fit(d, it['head'], self.ff, 15, 700, 235), fill=dim(P['txt'], ee), anchor='ls')
            fd = font(self.ff, 9.6, 400)
            for q, ln in enumerate(wrap(d, it['detail'], fd, 236 if it.get('icon') else 270)[:3]): d.text((46 * S + xo, (y + 48 + q * 13) * S), ln, font=fd, fill=dim(P['sub'], ee), anchor='ls')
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
            d.text((108 * S + xo, (y - 3) * S), it['head'], font=fit(d, it['head'], self.ff, 16, 700, 205), fill=dim(P['txt'], ee), anchor='ls')
            fd = font(self.ff, 9.6, 400)
            for q, ln in enumerate(wrap(d, it['detail'], fd, 200)[:2]): d.text((108 * S + xo, (y + 13 + q * 12) * S), ln, font=fd, fill=dim(P['sub'], ee), anchor='ls')

def mix(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def fx_plan(tl):
    return dict(push=(.5, tl['brk']), brk=(tl['brk'], tl['drop']), drop=tl['drop'], whips=tl['items'], pulses=[])
def frames(v):
    p = fx_plan(v.tl); n = int(round(v.tl['dur'] * FPS))
    for i in range(n): yield fx.frame(v.frame(i / FPS).convert('RGB'), i / FPS, p)
