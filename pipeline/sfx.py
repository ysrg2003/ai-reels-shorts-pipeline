"""Sound effects for the skia videos: own synthesis (numpy only, no samples, no licence), one sound per visual event, placed at the event's exact time.
No voice, no music, no drum loop. The model designs a per-video sound palette (texture, scale, pitch, brightness, space, density); code validates it and synthesises.
Event times come from the same plan the renderer uses, so picture and sound share one clock."""
import math, wave, random
import numpy as np
SR = 44100
TEXTURES = ('glass', 'soft', 'tech', 'organic')
SCALES = {'major_pent': (0, 2, 4, 7, 9), 'minor_pent': (0, 3, 5, 7, 10), 'lydian': (0, 2, 4, 6, 7, 9, 11), 'dorian': (0, 2, 3, 5, 7, 9, 10)}
# texture recipes: partial ratios and gains for pitched sounds, wave for sweeps, noise colour, attack sharpness
TX = dict(glass=dict(par=((1, 1), (2.76, .5), (5.4, .25)), wave='sine', lp=9000, ndark=.0, dec=1.0),
          soft=dict(par=((1, 1), (2, .35), (3, .12)), wave='sine', lp=4500, ndark=.5, dec=.8),
          tech=dict(par=((1, 1), (2, .5), (3, .33), (4, .25)), wave='square', lp=7000, ndark=.0, dec=.55),
          organic=dict(par=((1, 1), (2.3, .4), (4.1, .15)), wave='tri', lp=3500, ndark=.7, dec=.45))
def check(a, recent=()):
    e = []
    if not isinstance(a, dict): return ['sfx must be an object']
    if not (isinstance(a.get('mood'), str) and 3 <= len(a['mood']) <= 40): e.append('sfx.mood: 3-40 chars')
    if a.get('texture') not in TEXTURES: e.append('sfx.texture must be one of %s' % (TEXTURES,))
    if a.get('scale') not in SCALES: e.append('sfx.scale must be one of %s' % (tuple(SCALES),))
    for k, lo, hi in (('root_st', -7, 7), ('bright', 2000, 9000)):
        if not (isinstance(a.get(k), int) and lo <= a[k] <= hi): e.append('sfx.%s must be an integer %d..%d' % (k, lo, hi))
    for k, lo, hi in (('space', 0.0, .5), ('density', .3, 1.0), ('punch', .3, 1.0)):
        if not (isinstance(a.get(k), (int, float)) and lo <= a[k] <= hi): e.append('sfx.%s must be a number %s..%s' % (k, lo, hi))
    if not e:
        for r in recent:
            if isinstance(r, dict) and r.get('texture') == a['texture'] and r.get('scale') == a['scale'] and abs(r.get('root_st', 99) - a['root_st']) < 3 and abs(r.get('bright', 0) - a['bright']) < 1500:
                e.append('sfx palette too close to a recent video: change texture or scale, or move root_st by 3+ or bright by 1500+')
    return e
# ---------------------------------------------------------------- primitives
def _sum(*a):
    n = max(len(x) for x in a); y = np.zeros(n)
    for x in a: y[:len(x)] += x
    return y
def _t(d): return np.arange(int(d * SR)) / SR
def _lp(x, fc):
    a = math.exp(-2 * math.pi * fc / SR); y = np.empty_like(x); acc = 0.0
    for i in range(len(x)): acc = a * acc + (1 - a) * x[i]; y[i] = acc
    return y
def _fast_lp(x, fc):  # FFT brickwall-ish smooth lowpass for long arrays
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / SR); X *= 1 / (1 + (f / fc) ** 4); return np.fft.irfft(X, len(x))
def _wave(kind, ph):
    if kind == 'sine': return np.sin(ph)
    if kind == 'square': return np.sign(np.sin(ph)) * .6 + np.sin(ph) * .4
    if kind == 'tri': return 2 / math.pi * np.arcsin(np.sin(ph))
    return np.sin(ph)
def _env(n, att, dec_tau):
    t = np.arange(n) / SR; e = np.exp(-t / dec_tau); a = int(att * SR)
    if a > 1: e[:a] *= np.linspace(0, 1, a) ** 1.5
    return e
def hz(root_st, deg_st, base=440.0): return base * 2 ** ((root_st + deg_st) / 12)
def tone(f, dur, tx, dec):
    r = TX[tx]; t = _t(dur); y = np.zeros_like(t)
    for ratio, g in r['par']: y += g * _wave(r['wave'], 2 * math.pi * f * ratio * t)
    return y * _env(len(t), .002, dec * r['dec'])
def noise_band(dur, f0, f1, att, rng, q=.25):
    """noise through a one-pole band sweep from f0 to f1 (cheap, deterministic)."""
    n = int(dur * SR); x = np.array([rng.uniform(-1, 1) for _ in range(n)]); y = np.empty(n); lo = 0.0; hi = 0.0
    for i in range(n):
        f = f0 + (f1 - f0) * i / n; a = math.exp(-2 * math.pi * f / SR); lo = a * lo + (1 - a) * x[i]; hi = a * hi + (1 - a) * lo; y[i] = lo - hi
    m = np.abs(y).max() or 1; y /= m; t = np.arange(n) / SR
    e = np.minimum(1, t / max(att, 1e-3)) * np.minimum(1, (dur - t) / .05 + .0) ; return y * e
# ---------------------------------------------------------------- one recipe per sound class
def make(cls, P, rng, k=0, n=1):
    """Return the waveform of one sound of class cls. P = validated palette; k = index of the event inside its group (pitches climb the scale)."""
    tx = P['texture']; sc = SCALES[P['scale']]; rs = P['root_st']; pu = P['punch']; br = P['bright']
    deg = sc[k % len(sc)] + 12 * (k // len(sc))
    if cls == 'whoosh':   y = noise_band(.45, br * .15, br * .6, .12, rng) * .5
    elif cls == 'swell':  y = noise_band(.7, br * .08, br * .3, .45, rng) * .3
    elif cls == 'pop':    f = hz(rs, deg - 5, 330); t = _t(.09); y = np.sin(2 * math.pi * f * (1 + 1.2 * np.exp(-t / .012)) * t) * _env(len(t), .001, .03) * .6
    elif cls == 'tick':   y = noise_band(.025, br * .9, br * .8, .001, rng) * _env(int(.025 * SR), .0005, .008) * .5
    elif cls == 'swish':  y = _sum(noise_band(.22, br * .3, br * .9, .06, rng) * .45, tone(hz(rs, sc[0] - 12, 440), .12, tx, .05) * .15 * pu)
    elif cls == 'card':   y = _sum(noise_band(.2, br * .25, br * .8, .05, rng) * .35, tone(hz(rs, sc[(k * 2) % len(sc)], 330), .35, tx, .12) * .55 * pu)
    elif cls == 'ping':   y = tone(hz(rs, deg + 12, 440), .8, tx, .22) * .7
    elif cls == 'arrive': y = tone(hz(rs, deg + 12, 440), .7, tx, .2) * .65
    elif cls == 'sparkle':
        y = np.zeros(int(.5 * SR))
        for j in range(5):
            o = int(j * .045 * SR); s = tone(hz(rs, sc[(j * 2 + k) % len(sc)] + 24, 440), .25, tx, .08) * (.5 - j * .06); y[o:o + len(s)] += s[:len(y) - o]
    elif cls == 'icon':   y = _sum(tone(hz(rs, sc[2 % len(sc)] + 12, 440), .3, tx, .09) * .5, tone(hz(rs, sc[0] + 24, 440), .2, tx, .05) * .25)
    elif cls == 'rise':   d = 1.0; t = _t(d); f = hz(rs, -12, 440) * (1 + 3 * (t / d) ** 2); ph = 2 * math.pi * np.cumsum(f) / SR; y = _sum(_wave(TX[tx]['wave'], ph) * (t / d) ** 2 * .35, noise_band(d, br * .1, br * .6, .3, rng) * .15 * (t / d))
    elif cls == 'sweep':  d = .7; t = _t(d); f = hz(rs, 0, 440) * (1 + 1.5 * t / d); ph = 2 * math.pi * np.cumsum(f) / SR; y = _wave(TX[tx]['wave'], ph) * np.sin(math.pi * t / d) * .3
    elif cls == 'zap':    d = .16; t = _t(d); f = 2400 * np.exp(-t / .05) + 180 * 2 ** (rs / 12); ph = 2 * math.pi * np.cumsum(f) / SR; y = _wave('square' if tx == 'tech' else 'sine', ph) * _env(len(t), .001, .06) * .5
    elif cls == 'hit':    d = .35; t = _t(d); f = hz(rs, deg - 12, 220) * (1 + 1.5 * np.exp(-t / .03)); y = _sum(np.sin(2 * math.pi * np.cumsum(f) / SR) * _env(len(t), .001, .1) * .7 * pu, noise_band(.05, br * .6, br * .4, .001, rng) * .3)
    elif cls == 'slide':  y = noise_band(.3, br * .12, br * .45, .1, rng) * .4
    elif cls == 'close':  y = _sum(tone(hz(rs, sc[0], 330), 1.0, tx, .3) * .6 * pu, tone(hz(rs, sc[2 % len(sc)] + 7, 330), 1.0, tx, .3) * .35)
    elif cls == 'soft':   y = tone(hz(rs, deg - 12, 330), .15, tx, .05) * .2
    else: raise KeyError(cls)
    return y
DUR = {'rise': 1.0, 'sweep': .7}
def reverb(x, amt, rng):
    if amt <= 0: return x
    ir = np.zeros(int(.5 * SR)); t = np.arange(len(ir)) / SR
    for i in range(1, 60): ir[int(rng.uniform(.01, .48) * SR)] += rng.uniform(.3, 1) * math.exp(-t[int(rng.uniform(.01, .48) * SR) if False else 0])
    n = len(ir); ir = np.array([rng.uniform(-1, 1) for _ in range(n)]) * np.exp(-t / .13); ir[0] = 0
    wet = np.fft.irfft(np.fft.rfft(x, len(x) + n) * np.fft.rfft(ir, len(x) + n), len(x) + n)[:len(x)]
    return x + amt * wet * (np.abs(x).max() / (np.abs(wet).max() + 1e-9)) * .6
def build(events, P, path, dur=10.0, seed=1):
    """events: list of (t, class, index_in_group). Writes a mono wav. Returns stats incl. the placed onset times."""
    rng = random.Random(seed); N = int(dur * SR); mix = np.zeros(N); placed = []
    for t0, cls, k in events:
        if cls in ('pop', 'soft', 'tick') and rng.random() > P['density'] and cls != 'tick': continue
        y = make(cls, P, rng, k); i = int(round(t0 * SR))
        if i >= N: continue
        n = min(len(y), N - i); mix[i:i + n] += y[:n]; placed.append((round(t0, 3), cls))
    mix = reverb(mix, P['space'], rng); mix = _fast_lp(mix, P['bright'] + 3000)
    m = np.abs(mix).max() or 1; mix = np.tanh(mix / m * .85 * 1.3) / math.tanh(1.3) * .85
    w = wave.open(path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.int16(np.clip(mix, -1, 1) * 32767).tobytes()); w.close()
    return dict(sfx_events=len(placed), peak_db=round(20 * math.log10(np.abs(mix).max() + 1e-9), 1), placed=placed)
