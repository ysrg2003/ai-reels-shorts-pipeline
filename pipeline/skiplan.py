"""Content-driven plan for the skia renderer (offline path, no model call in this file).
choose_topic -> sentences read live from the source -> pick_motif/look from the sentence content -> brief (model or human proposes, code validates)
-> build_spec (texts must come from quoted source sentences) -> source gate (sourcecheck.check on the live page) -> caption file.
Nothing here publishes or spends."""
import json, os, re, hashlib
from . import sourcecheck, brief
from .draft import sentences
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
def icon_menu():
    out = []
    for n in TABLER:
        t = open(os.path.join(ROOT, 'assets', 'tabler', n + '.svg')).read(600); m = re.search(r'tags: \[([^\]]*)\]', t)
        tags = [x.strip() for x in m.group(1).split(',') if x.strip() and x.strip() != n][:5] if m else []
        out.append(n + (' (' + ', '.join(tags) + ')' if tags else ''))
    return '; '.join(out)
TABLER = sorted(f[:-4] for f in os.listdir(os.path.join(ROOT, 'assets', 'tabler')) if f.endswith('.svg'))
KW = {
  'funnel': 'filter remov clean discard duplicat invalid noise irrelevant select narrow retriev inaccura incomplete correct fix quality relevant drop',
  'curve': 'iterat minimi reduc error converge optimi improv loss gradient adjust repeat descent step toward lowest decreas',
  'layers': 'layer stage stack pipeline hierarch level node depth tier extract transform load source target',
}
LOOK = {'funnel': 'ocean', 'curve': 'ember', 'layers': 'jade'}
def load(p, d): return json.load(open(p)) if os.path.exists(p) else d
def choose_topic(pool, used_ids, used_urls, last_motif=None):
    """First pool topic not produced before; prefer one whose scored motif differs from the previous video."""
    free = [t for t in pool if t['id'] not in used_ids and t['source_url'] not in used_urls]
    return free
def pick_motif(sents, quote_ids=None):
    text = ' '.join(sents[i] for i in (quote_ids if quote_ids else range(len(sents)))).lower()
    sc = {m: sum(len(re.findall(r'\b' + k, text)) for k in ks.split()) for m, ks in KW.items()}
    best = max(sc, key=lambda m: sc[m]); return best, sc
def check_brief(b, sents):
    b2 = dict(b); b2.setdefault('layout', 'vertical-flow'); b2['beats'] = 3
    errs = brief.check(b2, sents, set(TABLER))
    if len(b.get('icons', [])) != 3: errs.append('need exactly 3 icons (one per card)')
    if len(b.get('texts', [])) != 3: errs.append('need exactly 3 card texts')
    return errs
def build_spec(topic, b, sents):
    errs = check_brief(b, sents)
    if errs: raise ValueError('brief rejected: ' + '; '.join(errs))
    motif, sc = pick_motif(sents, b['quote_ids'])
    h = int(hashlib.sha1(topic['id'].encode()).hexdigest(), 16)
    mp = dict(n=16 + h % 5, keep=4 + h % 3) if motif == 'funnel' else dict(hi=h % 4) if motif == 'layers' else {}
    sp = dict(id=topic['id'], look=LOOK[motif], motif=motif, mp=mp, title=b['title'], subtitle=b['subtitle'], closing=b['closing'],
              cards=[dict(t=o['t'], icon=i) for o, i in zip(b['texts'], b['icons'])], source='Source: ' + topic['source_name'],
              groove='ABC'[h % 3], pitch=('low', 'mid', 'high')[(h >> 4) % 3], motif_scores=sc)
    sp['gate'] = dict(source_url=topic['source_url'], must_contain=[sents[i] for i in b['quote_ids']], items=[dict(head=o['t']) for o in b['texts']],
                      hook=b['hook'], title=b['title'], subtitle=b['subtitle'], closing=b['closing'])
    return sp
def gate(sp):
    """Live source check: every quoted sentence must be on the page and every number shown must be on it."""
    g = sp['gate']; errs = sourcecheck.check(g)
    if errs: raise ValueError('SOURCE GATE FAILED: ' + '; '.join(errs))
    return g['source_url']
def caption(sp, b, topic, tags):
    assert 1 <= len(tags) <= 3
    return '%s\n\n%s\n\nSource: %s %s\n%s\n' % (b['yt_title'], b['description'], topic['source_name'], topic['source_url'], ' '.join(tags))
