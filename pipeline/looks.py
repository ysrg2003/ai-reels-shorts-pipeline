"""Pick a look + sound combination that has not been used yet (history is manifest.json)."""
import itertools, json, os, random, zlib
from .render import PALETTES, BGS, FONTS, MOTIFS
from .audio import GROOVES, PITCHES
BPMS = (96, 104, 112, 120, 128)
def all_looks():
    return [dict(palette=p, bg=b, font=f, groove=g, pitch=pt) for p, b, f, g, pt in itertools.product(PALETTES, BGS, FONTS, GROOVES, PITCHES)]
def pick(topic_id, used):
    cands = all_looks(); rnd = random.Random(zlib.crc32(topic_id.encode())); rnd.shuffle(cands)
    usedp = {(u['palette'], u['bg'], u['font']) for u in used}; usedg = {(u['groove'], u['pitch']) for u in used}
    for c in cands:
        if (c['palette'], c['bg'], c['font']) not in usedp and (c['groove'], c['pitch']) not in usedg:
            c['bpm'] = rnd.choice(BPMS); c['motif'] = rnd.choice(MOTIFS); return c
    for c in cands:  # all visual/sound pairs used: still avoid repeating the visual triple
        if (c['palette'], c['bg'], c['font']) not in usedp: c['bpm'] = rnd.choice(BPMS); c['motif'] = rnd.choice(MOTIFS); return c
    raise SystemExit('all looks used; extend palettes')
