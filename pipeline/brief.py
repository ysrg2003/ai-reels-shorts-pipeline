"""Locked per-video brief: stage 1 of drafting. The model fills ONLY constrained fields (quote ids, layout name, beat plan, short texts tied to quotes, icon names).
Code validates the brief BEFORE any scene is drawn. Stage 2 (the scene) may then only use the brief's texts verbatim, its beats, its layout and its icons.
ENFORCED = checked by code below. Everything else in the prompts is only requested."""
import json, os, re
from . import sourcecheck

HERO = os.environ.get('HERO_ZONE', '1') == '1'   # illustration zone on top: only the row-based layouts fit under it, max 4 texts
LAYOUTS = ('vertical-flow', 'side-by-side-then-result', 'before-after') if HERO else ('vertical-flow', 'side-by-side-then-result', 'curve-with-ball', 'radial', 'stack-and-search', 'before-after')
MAXT = 4 if HERO else 5
def stem_in(w, qw):
    """A word counts as in the quote if it is there, differs by a plural s, or shares a stem (conversation / converse, increase / increasing)."""
    if w in qw or w.rstrip('s') in qw or (w + 's') in qw: return True
    for q in qw:
        k = 0
        while k < min(len(w), len(q)) and w[k] == q[k]: k += 1
        if k >= 5 and k >= .7 * min(len(w), len(q)): return True
    return False
STOP = set('the a an and or of to in on for with from is are was were be been that this it its as by at into than then can will not no more most each any all one two use used using also which their there these those have has had how what why when who you your they them our we'.split())

def words(t): return [w for w in re.findall(r"[a-z0-9']+", sourcecheck.norm(t)) if w not in STOP and len(w) > 2]
def nums(t): return re.findall(r'\d+(?:[.,]\d+)?', t)

PROMPT = """STAGE 1 of 2: write the LOCKED BRIEF for a 10-second explainer Short. You fill only the fields below. Return ONE JSON object, nothing else. No scene yet.
Fields (every one is validated by code):
- "quote_ids": 2-4 sentence numbers from the SOURCE SENTENCES list (integers).
- "layout": exactly one of %s.
- "beats": 3 or 4 (integer).
- "texts": a list of 3-4 on-screen texts, each {"t": 2-7 words, "quote_id": one of your quote_ids, "beat": integer 0..beats-1}. Every word of substance in "t" must come from that quoted sentence (paraphrase only by shortening; no new facts, no numbers that are not in the quote). At most 2 texts per beat; beat 0 must have at least 1.
- "icons": 1-3 icon names from this list only: {ICONS}.
- "hook": exactly 2 lines, each 3-26 characters (a curious question or claim).
- "title": at most 24 characters. "subtitle": at most 32 characters. "closing": a one-line takeaway, at most 70 characters, supported by a quote.
- "yt_title": at most 70 characters. "description": 1-2 plain sentences supported by the quotes.
Nothing else is allowed in the JSON.
Shape example (lengths matter, count characters): {"quote_ids":[0,2],"layout":"radial","beats":3,"texts":[{"t":"Learns from labeled data","quote_id":0,"beat":0}],"icons":["brain"],"hook":["How do machines learn?","It starts with examples."],"title":"Supervised learning","subtitle":"Learning from labels","closing":"Labeled examples teach the model.","yt_title":"How machines learn from labels","description":"Models learn patterns from labeled examples."}
Each hook line is at most 26 characters: "How do machines learn?" is 22. Keep every line short."""

def check(b, sents, iconset):
    errs = []
    if not isinstance(b, dict): return ['brief must be a JSON object']
    ids = b.get('quote_ids')
    if not (isinstance(ids, list) and 2 <= len(ids) <= 4 and all(isinstance(i, int) and 0 <= i < len(sents) for i in ids)): errs.append('quote_ids must be 2-4 integers between 0 and %d' % (len(sents) - 1)); ids = []
    if b.get('layout') not in LAYOUTS: errs.append('layout must be one of %s' % (LAYOUTS,))
    if b.get('layout') == 'curve-with-ball' and isinstance(b.get('texts'), list) and len(b['texts']) < 4: errs.append('curve-with-ball needs 4 or 5 texts; with 3 texts choose another layout')
    nb = b.get('beats')
    if nb not in (3, 4): errs.append('beats must be 3 or 4'); nb = 3
    tx = b.get('texts')
    if not (isinstance(tx, list) and 3 <= len(tx) <= MAXT): errs.append('texts must be a list of 3-%d items' % MAXT); tx = []
    per = {}
    for k, o in enumerate(tx):
        if not (isinstance(o, dict) and isinstance(o.get('t'), str)): errs.append('texts[%d] must be {t, quote_id, beat}' % k); continue
        t = o['t'].strip(); n = len(t.split())
        if not 2 <= n <= 7: errs.append('texts[%d] %r must be 2-7 words (has %d)' % (k, t[:30], n))
        qi = o.get('quote_id')
        if qi not in ids: errs.append('texts[%d] quote_id must be one of quote_ids %s' % (k, ids))
        else:
            qw = set(words(sents[qi])); tw = words(t)
            miss = [w for w in tw if not stem_in(w, qw)]
            if tw and len(miss) / len(tw) > .34: errs.append('texts[%d] %r uses words not in quote %d (%s): shorten using the quote words' % (k, t[:30], qi, ', '.join(miss[:4])))
            for x in nums(t):
                if x not in sents[qi]: errs.append('texts[%d] number %s is not in quote %d' % (k, x, qi))
        bt = o.get('beat')
        if not (isinstance(bt, int) and 0 <= bt < nb): errs.append('texts[%d] beat must be 0..%d' % (k, nb - 1))
        else: per[bt] = per.get(bt, 0) + 1
    if per and (any(per.get(i, 0) < 1 for i in range(nb)) or max(per.values()) > 2): errs.append('every beat 0..%d needs at least 1 text and no beat may have more than 2 (so use at least %d texts)' % (nb - 1, nb))
    ic = b.get('icons')
    if not (isinstance(ic, list) and 1 <= len(ic) <= 3 and all(i in iconset for i in ic)): errs.append('icons must be 1-3 names from the icon list')
    h = b.get('hook')
    if not (isinstance(h, list) and len(h) == 2 and all(isinstance(x, str) and 3 <= len(x) <= 26 for x in h)): errs.append('hook must be a JSON list of exactly 2 strings, each 3-26 characters; you gave %s' % (json.dumps(h)[:90],))
    for k, lim in (('title', 24), ('subtitle', 32), ('closing', 70), ('yt_title', 70)):
        if not (isinstance(b.get(k), str) and 1 <= len(b[k]) <= lim): errs.append('%s must be a string of 1-%d characters; you gave %s (%s chars)' % (k, lim, json.dumps(b.get(k))[:90], len(b.get(k)) if isinstance(b.get(k), str) else 'not a string'))
    if not (isinstance(b.get('description'), str) and 10 <= len(b['description']) <= 300): errs.append('description must be 10-300 characters')
    if isinstance(b.get('closing'), str) and ids:
        cw = words(b['closing']); qw = set(sum((words(sents[i]) for i in ids), []))
        miss = [w for w in cw if not stem_in(w, qw)]
        if cw and len(miss) / len(cw) > .4: errs.append('closing uses words not in your quotes (%s)' % ', '.join(miss[:4]))
        for x in nums(b['closing']):
            if not any(x in sents[i] for i in ids): errs.append('closing number %s is not in the quotes' % x)
    return errs

def lock_prompt(b):
    return ('LOCKED BRIEF (stage 2 of 2). Draw the scene for exactly this brief. Rules enforced by code: the scene layout is "%s"; "beats" is %d; the ONLY text and chip elements allowed are these texts, used verbatim (every one used once, on its beat): %s; the ONLY icons allowed are %s; do not output hook/title/subtitle/closing/quote_ids (they are locked). Return the JSON with "template":"scene", "beats", "scene" (and "camera" inside scene if wanted).\n'
            % (b['layout'], b['beats'], json.dumps([{'t': o['t'], 'beat': o['beat']} for o in b['texts']]), json.dumps(b['icons'])))

def conform(spec, b):
    """Errors if the drawn scene departs from the locked brief."""
    errs = []; sc = spec.get('scene') or {}
    if spec.get('beats') != b['beats']: errs.append('beats must equal the brief (%d)' % b['beats'])
    allowed = {o['t'].strip().lower(): o['beat'] for o in b['texts']}; seen = set()
    for e in sc.get('elements', []):
        if not isinstance(e, dict): continue
        if e.get('type') in ('text', 'chip'):
            k = str(e.get('t', '')).strip().lower()
            if k not in allowed: errs.append('text %r is not in the locked brief: use only the brief texts, verbatim' % str(e.get('t'))[:30])
            else:
                seen.add(k)
                if e.get('beat', 0) != allowed[k]: errs.append('text %r must be on beat %d' % (e['t'][:30], allowed[k]))
        if e.get('type') == 'icon' and e.get('name') not in b['icons']: errs.append('icon %r is not in the brief icons %s' % (e.get('name'), b['icons']))
    for k in allowed:
        if k not in seen: errs.append('brief text %r is missing from the scene' % k[:30])
    return errs[:6]
