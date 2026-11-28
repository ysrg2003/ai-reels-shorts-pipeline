"""Daf-only audio (VCSL Frame Drum, CC0, fetched at run time). Silence-then-rise typing taps, break, drop, per-video groove and pitch.
Every onset sits on the 16th grid. Ported from the stock method (gen2/build11)."""
import os, wave
import numpy as np
SR = 44100
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets', 'fd')

def rd(n):
    w = wave.open('%s/%s.wav' % (D, n))
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(float) / 32768
    return a.reshape(-1, w.getnchannels()).mean(1)
def rs(x, r): return np.interp(np.arange(0, len(x) - 1, r), np.arange(len(x)), x)
def lp(x, fc):
    a = np.exp(-2 * np.pi * fc / SR); y = np.empty_like(x); acc = 0.0
    for i in range(len(x)):
        acc = a * acc + (1 - a) * x[i]; y[i] = acc
    return y
def hp(x, fc): return x - lp(x, fc)
def shape(x, trim, fade, lpf=None, peak=.9):
    i = int(.004 * SR); x = x[i:i + int(trim * SR)].copy()
    if lpf: x = lp(x, lpf)
    n = min(len(x), int(fade * SR))
    if n > 1: x[-n:] *= np.linspace(1, 0, n) ** 1.6
    if len(x) > 64: x -= x[:64].mean()
    m = np.abs(x).max()
    if m > 0: x *= peak / m
    n = int(.001 * SR); x[:n] *= np.linspace(0, 1, n) ** 1.2
    return x
def voice(name, r, trim, fade, lpf=None, peak=.9): return shape(rs(rd(name), r), trim, fade, lpf, peak)
def kit(r_dum, r_tak, r_fing, lpd):
    k = dict(
      dum=voice('HDrumS_Hit_v3_rr1', r_dum, .45, .20, lpd, .95), dum2=voice('HDrumS_Hit_v2_rr2', r_dum * .9, .40, .18, lpd, .85),
      tak=voice('HDrumS_HitMuted_v3_rr1', r_tak, .17, .08, 7000, .8), tak2=voice('HDrumS_HitMuted_v2_rr1', r_tak * 1.15, .14, .07, 7500, .75),
      g1=voice('HDrumS_HitMuted_v2_rr1', r_fing * 1.3, .09, .05, 7000, .6), g2=voice('HDrumS_HitMuted_v3_rr1', r_fing * 1.45, .09, .05, 7000, .5),
      boomd=voice('HDrumS_Hit_v2_rr2', .7, .8, .4, 1600, .95))
    return k
# grooves: daf language only (dum centre, tak rim, g finger taps). f(bar n, 16th k) -> [(voice, gain)]
def gA(n, k):
    o = []
    if k == 0 and n % 4 in (0, 2): o.append(('dum', .85 if n % 4 == 0 else .6))
    if k == 0 and n % 4 == 3: o.append(('tak', .6))
    if k == 2 and n % 4 == 1: o.append(('tak2', .5))
    o.append(('g1' if k % 2 == 0 else 'g2', (.8, .35, .55, .35)[k] * .9))
    if n % 8 == 7 and k in (2, 3): o.append(('tak', .45))
    return o
def gB(n, k):
    o = []
    if k == 0: o.append(('dum' if n % 2 == 0 else 'dum2', .7))
    if k == 2 and n % 2 == 1: o.append(('tak', .5))
    if k == 3 and n % 4 == 3: o.append(('tak2', .4))
    o.append(('g1' if (n * 4 + k) % 2 == 0 else 'g2', (.9, .4, .6, .4)[k] * .9))
    return o
def gC(n, k):
    o = []
    if k == 0 and n % 4 == 0: o.append(('dum', .9))
    if k == 3 and n % 4 == 1: o.append(('dum2', .6))
    if k == 0 and n % 4 == 2: o.append(('tak', .65))
    if k == 2 and n % 4 == 3: o.append(('tak2', .5))
    o.append(('g1' if k % 2 == 0 else 'g2', (.8, .38, .6, .38)[k] * .9))
    return o
def gD(n, k):
    o = []
    if k == 0 and n % 4 == 0: o.append(('dum', 1.0))
    if k == 2 and n % 4 == 2: o.append(('dum', .6))
    if k == 0 and n % 2 == 1: o.append(('tak', .6))
    o.append(('g1' if k % 2 == 0 else 'g2', (.85, .4, .62, .4)[k] * .9))
    return o
GROOVES = dict(A=gA, B=gB, C=gC, D=gD)
PITCHES = dict(low=(.8, .82, .85, 2800), mid=(1.0, 1.0, 1.0, 3500), high=(1.12, 1.1, 1.15, 5000))

def render(V, events, dur):
    N = int(round(dur * SR)); b = np.zeros(N)
    for t0, nm, g in events:
        s = V[nm] * g; i = int(round(t0 * SR))
        if i >= N: continue
        n = min(len(s), N - i); b[i:i + n] += s[:n]
    return b
def sidechain(times, dur, depth=.30, att=.004, rel=.115):
    N = int(round(dur * SR)); g = np.ones(N); nr = int(rel * SR * 4); sh = np.exp(-np.arange(nr) / (rel * SR))
    for t in times:
        i = int(round(t * SR))
        if i >= N: continue
        n = min(nr, N - i); g[i:i + n] = np.minimum(g[i:i + n], 1 - depth * sh[:n])
    return g
def limit(x, ceil=.89):
    return np.tanh(x / ceil * 1.0) * ceil if np.abs(x).max() > ceil else x

def build(tl, groove, pitch, dur_wav_path):
    """tl: timeline dict from layout.timeline(). Returns events (for grid check) after writing wav."""
    beat, g16, drop, brk, items, dur = tl['beat'], tl['g16'], tl['drop'], tl['brk'], tl['items'], tl['dur']
    p = PITCHES[pitch]; V = kit(*p); G = GROOVES[groove]
    ev = []
    # silence-then-rise: finger taps tied to each typed character, gain rising to the break
    for i, t in enumerate(tl['char_times']):
        if t >= brk - 1e-6: break
        ev.append((round(t, 4), 'g1' if i % 2 == 0 else 'g2', .25 + .55 * t / max(brk, .1)))
    # crescendo roll of taps through the break, into the drop
    nroll = int(round((drop - brk) / g16))
    for k in range(nroll): ev.append((round(drop - (nroll - k) * g16, 4), ('tak', 'tak2')[k % 2], .25 + .65 * (k + 1) / nroll))
    acc = [drop] + items
    # groove after the drop, one subdivision, constant
    n = 0; t = drop
    while t < dur - .02:
        for k in range(4):
            tt = round(t + g16 * k, 4)
            if tt in {round(a, 4) for a in acc}: continue
            ev += [(tt, a, g * .9) for a, g in G(n, k)]
        t += beat; n += 1
    bed = render(V, [e for e in ev if e[0] >= drop - 1e-6], dur) * sidechain(acc, dur)
    pre = render(V, [e for e in ev if e[0] < drop - 1e-6], dur)
    hits = render(V, [(a, 'dum', .85) for a in acc] + [(a, 'tak', .3) for a in acc] + [(drop, 'boomd', .9)], dur)
    mix = bed + pre + hits
    mix = hp(mix, 45) ; mix = mix + 6.0 * hp(mix, 2500); mix = lp(mix, 11000)
    mix *= 10 ** ((-16.5 - 20 * np.log10(np.sqrt((mix ** 2).mean()) + 1e-12)) / 20)
    mix = limit(mix)
    w = wave.open(dur_wav_path, 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(np.int16(np.clip(mix, -1, 1) * 32767).tobytes()); w.close()
    dev = max(abs(e[0] - round(e[0] / g16) * g16) for e in ev + [(a, 0, 0) for a in acc])
    return dict(events=len(ev), grid_dev_ms=round(dev * 1000, 3), peak_db=round(20 * np.log10(np.abs(mix).max()), 1))
