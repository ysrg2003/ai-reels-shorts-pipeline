"""Offline: per-video audio designs (hand-set stubs, NOT model output) vs the old groove/pitch choice. Prints measured differences. python3 tests/skiaudio_test.py"""
import sys, os, wave, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
from pipeline import skiar, skiaudio
base = dict(id='x', look='ember', motif='curve', mp={}, title='t', subtitle='s', cards=[], closing='c', source='s')
OLD = [dict(base, groove='A', pitch='mid'), dict(base, groove='B', pitch='mid'), dict(base, groove='A', pitch='mid')]
def A(m, st, br, d, t, p): return dict(mood=m, pitch_st=st, bright=br, pattern=dict(dum=d, tak=t, tap=p))
NEW = [dict(base, audio=A('calm and steady', -4, 2600, 'x.......x.......', '....o.......o...', 'o.o.o.o.o.o.o.o.')),
       dict(base, audio=A('urgent and busy', 3, 6200, 'x..ox..ox..ox...', 'x..x..x..x..x.xx', 'xoxoxoxoxoxoxoxo')),
       dict(base, audio=A('heavy and serious', -6, 3000, 'x...x...x..x....', '..o...o...o...o.', '.o..o..o..o..o..')),
       dict(base, audio=A('playful', 1, 4800, 'x.....x.x.....x.', '..x...x...x...x.', '.o.o.o.o.o.o.o.o'))]
print('check on stubs:', [skiaudio.check(s['audio'], [s2['audio'] for s2 in NEW if s2 is not s]) for s in NEW])
assert skiaudio.check(dict(NEW[0]['audio'], pattern=dict(dum='.' * 16, tak='x' * 16, tap='x' * 16))), 'bad pattern must be rejected'
def wav(sp, p):
    skiar.audio_wav(sp, p); w = wave.open(p); x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768; return x
def feats(x):
    SR = 44100; y = x[int(4.2 * SR):int(10 * SR)]; sp = np.abs(np.fft.rfft(y * np.hanning(len(y)))); f = np.fft.rfftfreq(len(y), 1 / SR)
    cen = (sp * f).sum() / sp.sum(); low = sp[f < 400].sum() / sp.sum()
    e = np.abs(x); env = np.convolve(e, np.ones(441) / 441, 'same'); d = np.diff(env, prepend=0); on = np.where((d[1:] > .0015) & (d[:-1] <= .0015))[0]
    on = on[on > 4.2 * SR]; keep = []; last = -9999
    for i in on:
        if i - last > 0.04 * SR: keep.append(i)
        last = i
    S = np.log1p(np.abs(np.fft.rfft(y.reshape(-1)[:SR * 5]))[:int(8000 * 5)].reshape(-1, 25).mean(1))
    return dict(centroid_hz=round(cen), low_share=round(low, 2), onsets_per_s=round(len(keep) / 5.8, 1)), S
os.makedirs('/tmp/sau', exist_ok=True)
def run(name, L):
    F = []; S = []
    for i, sp in enumerate(L):
        f, s = feats(wav(sp, f'/tmp/sau/{name}{i}.wav')); F.append(f); S.append(s)
    D = [[round(1 - float(np.dot(a, b) / np.linalg.norm(a) / np.linalg.norm(b)), 4) for b in S] for a in S]
    print(name, json.dumps(F)); print(' spectral distance matrix (0 = identical):', D)
run('old', OLD); run('new', NEW)
ev = [skiar.events(dict(sp, **{})) for sp in NEW]; print('accent/tap times independent of audio design:', all(e == ev[0] for e in ev))
