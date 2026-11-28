"""Per-video drum audio design on top of the unchanged pipeline/audio.py (same CC0 frame-drum samples, same 16th grid, same silence-rise-break-drop shape).
The model designs: tuning (semitones), brightness, and a one-bar rhythm per voice (dum / tak / finger taps), validated here. Tempo stays tied to the visual
grid (150 BPM) so every hit keeps its sync with the picture; the feel (half-time, driving, sparse, busy) comes from the pattern."""
import re
PAT = re.compile(r'^[.xo]{16}$')
VOICES = ('dum', 'tak', 'tap')
def check(a, recent=()):
    e = []
    if not isinstance(a, dict): return ['audio must be an object']
    if not (isinstance(a.get('mood'), str) and 3 <= len(a['mood']) <= 40): e.append('audio.mood: 3-40 chars')
    if not (isinstance(a.get('pitch_st'), int) and -6 <= a['pitch_st'] <= 6): e.append('audio.pitch_st must be an integer -6..6 (semitones)')
    if not (isinstance(a.get('bright'), int) and 2000 <= a['bright'] <= 7000): e.append('audio.bright must be an integer 2000..7000 (Hz)')
    p = a.get('pattern')
    if not (isinstance(p, dict) and all(isinstance(p.get(v), str) and PAT.match(p[v]) for v in VOICES)): return e + ['audio.pattern needs dum, tak, tap: each exactly 16 characters of . x o (x loud, o soft, . rest); the 16 steps are 4 beats x 4 sixteenths']
    n = {v: sum(c != '.' for c in p[v]) for v in VOICES}
    if p['dum'][0] != 'x': e.append('pattern.dum must start with x (the downbeat)')
    if not 2 <= n['dum'] <= 7: e.append('pattern.dum needs 2-7 hits (has %d)' % n['dum'])
    if not 1 <= n['tak'] <= 7: e.append('pattern.tak needs 1-7 hits (has %d)' % n['tak'])
    if not 4 <= n['tap'] <= 16: e.append('pattern.tap needs 4-16 hits (has %d)' % n['tap'])
    if sum(n.values()) > 24: e.append('pattern has too many hits in total (max 24)')
    key = ''.join(p[v] for v in VOICES)
    for r in recent:
        rk = ''.join(r['pattern'][v] for v in VOICES) if isinstance(r, dict) and 'pattern' in r else ''
        if rk and sum(a != b for a, b in zip(key, rk)) < 8: e.append('pattern is too close to a recent video (change at least 8 of 48 steps) and pitch/brightness must differ too')
        if rk and abs(r.get('pitch_st', 99) - a.get('pitch_st', 0)) < 2 and abs(r.get('bright', 0) - a.get('bright', 0)) < 800: e.append('tuning too close to a recent video: move pitch_st by 2+ or bright by 800+')
    return e
def apply(au, a):
    """Register this video's groove and tuning in the audio module (no change to audio.py). Returns (groove_key, pitch_key)."""
    p = a['pattern']; g = {'x': .9, 'o': .5}
    def groove(n, k):
        i = (n % 4) * 4 + k; o = []
        c = p['dum'][i]
        if c != '.': o.append(('dum' if n % 2 == 0 else 'dum2', g[c]))
        c = p['tak'][i]
        if c != '.': o.append(('tak' if n % 2 == 0 else 'tak2', g[c] * .8))
        c = p['tap'][i]
        if c != '.': o.append(('g1' if (n * 4 + k) % 2 == 0 else 'g2', g[c] * .7))
        return o
    r = 2 ** (a['pitch_st'] / 12)
    au.GROOVES['M'] = groove; au.PITCHES['M'] = (r, r * 1.0, r * 1.05, a['bright'])
    return 'M', 'M'
