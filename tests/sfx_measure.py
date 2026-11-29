"""Sync measurement for the SFX videos: video onset = frame-difference rise in the event's screen region; audio onset = first envelope rise (20% of local peak) in the muxed audio near the event.
Offset = audio - video, ms. Positive = sound after picture. Both measured from the final mp4, nothing listened. python3 tests/sfx_measure.py <video> <motif>"""
import sys, subprocess, numpy as np, json
f, motif = sys.argv[1], sys.argv[2]; SR = 44100
def frames(f):
    out = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f, '-vf', 'scale=360:640,format=gray', '-f', 'rawvideo', '-'], capture_output=True).stdout
    return np.frombuffer(out, np.uint8).reshape(-1, 640, 360).astype(float)
def audio(f):
    out = subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', f, '-vn', '-ac', '1', '-ar', str(SR), '-f', 's16le', '-'], capture_output=True).stdout
    return np.frombuffer(out, np.int16).astype(float) / 32768
F = frames(f); x = audio(f)
a = np.exp(-2 * np.pi * 1500 / SR); y = np.empty_like(x); acc = 0.0
for i in range(len(x)): acc = a * acc + (1 - a) * x[i]; y[i] = x[i] - acc
env = np.convolve(np.abs(y), np.ones(110) / 110, 'same')
def a_on(t):
    i0, i1 = int((t - .03) * SR), int((t + .16) * SR); seg = env[i0:i1]; m = seg.max()
    if m < 2e-3: return None
    return (i0 + int(np.argmax(seg > .2 * m))) / SR
def v_on(box, t):
    x0, y0, x1, y1 = box; R = F[:, y0:y1, x0:x1]; f0 = int((t - .07) * 30); f1 = int((t + .3) * 30); ref = R[f0]
    d = np.array([np.abs(R[i] - ref).mean() for i in range(f0, f1)]); m = d.max()
    if m < 1: return None
    return (f0 + int(np.argmax(d > .15 * m))) / 30
CARD = [(22, 354, 338, 402), (22, 410, 338, 458), (22, 466, 338, 514)]
ev = [('card%d' % (k + 1), t, CARD[k]) for k, t in enumerate((2.0, 4.2, 6.6))] + [('closing', 8.4, (40, 540, 320, 585))]
HX, HY = 22, 124
import os; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skiar
if motif == 'curve':
    main = skiar.curve_pts({}); 
    for i, (t, uc) in enumerate(zip(skiar.CKT, skiar.CK)):
        mx, my = skiar.at(main, uc); ev.append(('checkpoint%d' % (i + 1), t, (int(HX + mx - 9), int(HY + my - 9), int(HX + mx + 9), int(HY + my + 9))))
if motif == 'layers':
    for i, t in enumerate(skiar.LH): yy = skiar.LY[i]; ev.append(('layer-hit%d' % (i + 1), t, (HX + 150 + 30, HY + yy - 12, HX + 150 + 62, HY + yy + 12)))
if motif == 'funnel':
    sp = dict(id='demo-filter', mp=dict(n=18, keep=5)); ds = [d for d in skiar.funnel_geom(sp) if d['keep']]; ta = min(d['go'] for d in ds) + skiar.DUR_TRAVEL
    ev.append(('first-arrival', ta, (HX + 236, HY + 58, HX + 304, HY + 156)))
if motif == 'flow':
    g = skiar.flow_geom(dict(mp=dict(n=4, loop=True)))
    for i, (px, py) in enumerate(g['pts']): ev.append(('node%d-pop' % (i + 1), g['nt'][i], (int(HX + px - 24), int(HY + py - 24), int(HX + px + 24), int(HY + py + 24))))
if motif == 'compare':
    for nm, cx, tt in (('bar1', 100, skiar.CMP_T['b1']), ('bar2', 230, skiar.CMP_T['b2'])): ev.append((nm, tt, (HX + cx - 34, HY + 60, HX + cx + 34, HY + 188)))
    ev.append(('arrow', skiar.CMP_T['ar'], (HX + 100, HY + 40, HX + 235, HY + 130)))
if motif == 'scene':
    from pipeline import scene2
    sp = json.load(open(sys.argv[3]))['spec']
    for i, e in enumerate(sp['scene']):
        if e.get('snd') == 'none': continue
        b = scene2.bbox(scene2._tb(e)); box = (max(0, int(HX + b[0]) - 2), max(0, int(HY + b[1]) - 2), min(359, int(HX + b[2]) + 2), min(639, int(HY + b[3]) + 2))
        ev.append(('el%d-%s-%s' % (i, e['k'], e.get('fx', 'fade')), e['t'], box))
rows = []
for name, t, box in ev:
    vo, ao = v_on(box, t), a_on(t); rows.append((name, t, None if vo is None else round(vo, 3), None if ao is None else round(ao, 3), None if vo is None or ao is None else round((ao - vo) * 1000)))
    print('  %-16s spec %.2f video %s audio %s offset %s ms' % (name, t, rows[-1][2], rows[-1][3], rows[-1][4]))
v = [r[4] for r in rows if r[4] is not None]; print(' n=%d  median %s ms  range %s..%s ms' % (len(v), int(np.median(v)) if v else None, min(v) if v else None, max(v) if v else None))
