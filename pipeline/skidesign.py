"""Model-designed video for the skia renderer. The model (via ai-provider-router) chooses everything per video: facts (as quote ids from the live source),
motif, motif parameters, colours, drum groove/pitch, card texts and icons, title, closing, caption. CODE validates every field before anything is drawn:
brief.check (words/numbers must come from the quoted sentences), enum/range checks for the design, contrast-safe look, then sourcecheck against the live page.
Offline/dispatch-only: nothing here publishes or spends. Free-tier providers through the router only."""
import json, os, re
from . import brief, sourcecheck, skiplan, skiar, sfx
MOTIFS = ('funnel', 'curve', 'layers', 'flow', 'compare')
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
PROMPT = """You are the art director and fact editor for ONE 10-second English explainer Short about AI, for a USA/English/Europe audience. Return ONE JSON object only.
You decide the visual design from the topic. The renderer draws a hero animation in a panel, three cards, a closing line and a source line. Fields (all validated by code):
- "quote_ids": 2-4 integers, numbers from the SOURCE SENTENCES list. Every on-screen claim must come from these sentences.
- "motif": exactly one of compare (two bars, a before and an after, or a weak and a strong option: comparisons, improvements, differences between two approaches; the right bar is the RESULT: a higher right bar means it gets better, a LOWER right bar means it gets worse, so for a problem or failure topic make the right bar lower than the left, flow (a process passes through a chain of 3-5 connected stages, optionally looping back: pipelines, workflows, cycles, step-by-step processes), funnel (many items are filtered down to the few that matter: filtering, selection, cleaning, retrieval, ranking), curve (a value improves or falls step by step toward a goal: training, optimisation, error reduction, convergence), layers (stacked stages that pass a signal through, one after another: pipelines, networks, architectures, stacks). Pick the one that explains THIS topic best.
- "mp": funnel {"n": 14-20 items, "keep": 3-6 kept}; layers {"hi": 0-3, the stage to highlight}; curve {}; compare {"before": 10-95 (height of the left bar in %), "after": 10-95 (height of the right result bar in %); they must differ by at least 30; after > before = improves, after < before = gets worse}; flow {"n": 3-5 stages, "loop": true if the process feeds back to its start, else false}.
- "design": {"acc": hex, "acc2": hex, "bg": hex} three colours "#rrggbb" for this video: acc bright main accent, acc2 second accent, bg a very dark base. Choose a mood that fits the topic and differs from the colours of recent videos.
- "sfx": the SOUND EFFECTS palette for THIS video (no voice, no music, no drums; sounds for the motions, transitions and effects, designed from its mood and content; it must differ from recent videos): {"mood": 3-40 chars e.g. "crisp and glassy", "texture": "glass"|"soft"|"tech"|"organic" (glass = bell-like pings, soft = warm rounded, tech = digital square-wave, organic = woody and dry), "scale": "major_pent"|"minor_pent"|"lydian"|"dorian" (the notes the pinged and arriving sounds climb: major_pent bright and happy, minor_pent calm and serious, lydian dreamy and open, dorian cool and modern), "root_st": integer -7..7 (pitch shift in semitones), "bright": integer 2000..9000 (Hz, high-frequency brightness), "space": number 0..0.5 (reverb), "density": number 0.3..1.0 (share of the small pop sounds kept), "punch": number 0.3..1.0 (weight of the impacts and card hits)}.
- "texts": exactly 3 card texts, each {"t": 2-7 words, "quote_id": one of quote_ids, "beat": 0,1,2 in order}. Every word of substance must come from that quoted sentence; no number that is not in it.
- "minis": exactly 3 names, one per card, the small animated accent drawn at the right of each card, chosen to match that card's idea: "bars" (growth, amounts, comparison), "spark" (a trend or change over time), "ring" (progress, completion, a result), "dots" (a chain of steps, a flow), "wave" (a signal, continuous process), "none". Do not use the same one for all three cards, and do not default to the same combination every time: pick what fits each card's idea.
- "icons": exactly 3 different names (one per card) from this menu (name, then its meanings in brackets; answer with the name only): {ICONS}. For each card pick the icon whose picture means what THAT card says (e.g. a bug for an error, a lock for security, a clock for time, a rocket for speed), never a generic one. Do NOT default to brain, database, target, filter or chart-line: scan the whole list. Before you choose, fill "icon_why": 3 short strings, each "card idea -> what object shows it" (e.g. "slow releases -> clock"), then choose the icon that is that object.
- TEXT QUALITY (checked by code): card texts and closing are written in sentence case (capital first letter), each card is a clear short phrase of at least 3 words that does not end in a, the, of, to, in, and, or; the three cards tell a story in order (1 start/input, 2 what changes, 3 result), each starting with a DIFFERENT first word; rewrite the quoted idea into plain words, do not paste a raw fragment of the sentence. The title is the topic name only: no source or brand name (no AWS, Amazon, Google, IBM, Microsoft, OpenAI) and no "What is". The closing is one full sentence ending with a full stop and must not repeat card 3. The subtitle must not repeat the title.
- "hook": 2 lines of 3-26 characters. "title": <=24 chars. "subtitle": <=40 chars. "closing": one sentence <=85 chars supported by the quotes.
- "yt_title": <=70 chars. "description": 1-2 plain sentences (10-300 chars) supported by the quotes. "hashtags": 1-3 relevant tags, each starting with # (no #viral, no trend tags).
Cards should tell a 3-step story (start, change, result). Keep wording simple and concrete."""
BRANDS = ('aws', 'amazon', 'google', 'ibm', 'microsoft', 'openai', 'azure', 'nvidia')
FUNC_END = {'a', 'an', 'the', 'of', 'to', 'in', 'and', 'or', 'for', 'with', 'by', 'on', 'at', 'as', 'that', 'is', 'are'}
def check_text(d, sents=None, tw=skiar.TW):  # sents unused here; completeness is checked by mid_phrase() and the model judge below
    e = []; tx = [o.get('t', '') for o in d.get('texts', []) if isinstance(o, dict)]
    for k, t in enumerate(tx):
        w = t.split()
        if not w: continue
        if not t[0].isupper(): e.append('card %d %r must start with a capital letter (sentence case)' % (k + 1, t[:30]))
        if len(w) < 3: e.append('card %d %r needs at least 3 words' % (k + 1, t[:30]))
        if w[-1].lower().strip('.,') in FUNC_END: e.append('card %d %r ends in a function word: it is a cut fragment, write a complete phrase' % (k + 1, t[:30]))
    if tx and skiar.card_size(tx, tw) < 13.5: e.append('the cards are too long to share one readable text size: shorten the longest card (about 28 characters or fewer) using quote words')
    firsts = [t.split()[0].lower() for t in tx if t.split()]
    if len(firsts) > 2 and len(set(firsts)) == 1: e.append('the 3 cards must not all start with the same word')
    for f in ('title', 'subtitle', 'hook'):
        v = d.get(f); v = ' '.join(v) if isinstance(v, list) else v
        if isinstance(v, str) and f != 'hook' and any(re.search(r'\b' + b + r'\b', v.lower()) for b in BRANDS): e.append('%s must not contain a source/brand name' % f)
    if isinstance(d.get('title'), str) and re.match(r'(?i)^what (is|are)\b', d['title']): e.append('title must be the topic name, not a question')
    if isinstance(d.get('title'), str) and isinstance(d.get('subtitle'), str) and d['subtitle'].strip().lower() == d['title'].strip().lower(): e.append('subtitle repeats the title')
    c = d.get('closing')
    if isinstance(c, str):
        if not c.strip().endswith('.'): e.append('closing must be a full sentence ending with a full stop')
        if tx and c.strip().lower().rstrip('.') == tx[-1].strip().lower().rstrip('.'): e.append('closing repeats card 3')
    return e
def check_design(d, avoid_motifs=(), recent_audio=()):
    e = []
    _m = d.get('minis')
    if not (isinstance(_m, list) and len(_m) == 3 and all(m in skiar.MINIS for m in _m)) or len(set(_m)) < 2: e.append('minis must be 3 names from %s, not all the same' % ', '.join(skiar.MINIS))
    if d.get('motif') not in MOTIFS: e.append('motif must be one of %s' % (MOTIFS,))
    elif d['motif'] in avoid_motifs: e.append('motif %r was used in the last videos: choose another that still fits the topic' % d['motif'])
    mp = d.get('mp') if isinstance(d.get('mp'), dict) else {}
    if d.get('motif') == 'funnel' and not (isinstance(mp.get('n'), int) and 14 <= mp['n'] <= 20 and isinstance(mp.get('keep'), int) and 3 <= mp['keep'] <= 6): e.append('funnel mp needs n 14-20 and keep 3-6 (integers)')
    if d.get('motif') == 'compare' and not (isinstance(mp.get('before'), int) and 10 <= mp['before'] <= 95 and isinstance(mp.get('after'), int) and 10 <= mp['after'] <= 95 and abs(mp['before'] - mp['after']) >= 30): e.append('compare mp needs integer before and after, both 10-95, differing by at least 30')
    if d.get('motif') == 'flow' and not (isinstance(mp.get('n'), int) and 3 <= mp['n'] <= 5 and isinstance(mp.get('loop'), bool)): e.append('flow mp needs n 3-5 and loop true/false')
    if d.get('motif') == 'layers' and not (isinstance(mp.get('hi'), int) and 0 <= mp['hi'] <= 3): e.append('layers mp needs hi 0-3')
    ds = d.get('design')
    if not (isinstance(ds, dict) and all(isinstance(ds.get(k), str) and HEX.match(ds[k]) for k in ('acc', 'acc2', 'bg'))): e.append('design needs hex colours acc, acc2, bg like "#38d6ff"')
    e += sfx.check(d.get('sfx'), recent_audio)
    tg = d.get('hashtags')
    if not (isinstance(tg, list) and 1 <= len(tg) <= 3 and all(isinstance(x, str) and re.match(r'^#[A-Za-z0-9]{2,30}$', x) and x.lower() not in ('#viral', '#fyp', '#trending') for x in tg)): e.append('hashtags: 1-3 tags like #GradientDescent')
    return e
def design(router, topic, sents, avoid_motifs=(), recent_colors=(), attempts=10, log=print, recent_audio=()):
    from ai_router import AllProvidersFailed
    listing = '\n'.join('%d. %s' % (i, x) for i, x in enumerate(sents)); err = ''; prev = ''; last = None; iset = set(skiplan.TABLER)
    for a in range(attempts):
        try:
            d = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_skia_design', system_prompt=PROMPT.replace('{ICONS}', skiplan.icon_menu()),
                                     user_prompt='SOURCE SENTENCES:\n%s\nTopic: %s\nMotifs you may NOT use now: %s\nColours of recent videos (do not reuse): %s\nSound palettes of recent videos (do not copy): %s\n%s' % (listing, topic['topic'], ', '.join(avoid_motifs) or 'none', ', '.join(recent_colors) or 'none', json.dumps(list(recent_audio)) or 'none', ('YOUR PREVIOUS ANSWER (keep every field that is not listed in the problems EXACTLY as it is, change only the failing fields):\n' + json.dumps({k: v for k, v in last.items() if k not in ('provider', 'model', 'route')}) + '\nPROBLEMS found by code: ' + err) if err and last else ''))
        except AllProvidersFailed as ex: log('router failed:', str(ex)[:600]); err = 'provider error'; continue
        if isinstance(d, dict): log('router answer from', d.get('provider'), d.get('model'))
        if not isinstance(d, dict): err = 'answer must be a JSON object'; continue
        d.setdefault('layout', 'vertical-flow'); d['beats'] = 3; repair_quotes(d, sents); last = json.loads(json.dumps(d))
        errs = widen_subtitle(d, brief.check(d, sents, iset)) + check_design(d, avoid_motifs, recent_audio) + check_text(d)
        if not errs:
            errs = judge(router, d, log, mid_phrase(d, sents), sents)
            if errs: errs = apply_fixes(d, errs, sents, iset)
        if len(d.get('icons') or []) != 3 or len(d.get('texts') or []) != 3: errs.append('exactly 3 texts and 3 icons')
        if len(set(d.get('icons') or [])) < len(d.get('icons') or []): errs.append('the 3 icons must be different from each other')
        if not errs: log('design accepted on attempt', a + 1, '| motif', d['motif'], '| answered by', d.get('provider'), d.get('model'), '(route %s)' % d.get('route')); return d
        err = '; '.join(errs)[:700] + ((' | ALSO the previous attempt was rejected for: ' + prev) if prev else ''); prev = '; '.join(errs)[:300]; log('attempt', a + 1, 'rejected by code:', err[:300])
    return None
def build(topic, d, sents):
    h = abs(hash(topic['id'])) % 97
    sp = dict(id=topic['id'], look=skiar.make_look(d['design']['acc'], d['design']['acc2'], d['design']['bg']), motif=d['motif'], mp=d.get('mp') or {}, title=d['title'], subtitle=d['subtitle'], closing=d['closing'],
              cards=[dict(t=o['t'], icon=i, mini=m) for o, i, m in zip(d['texts'], d['icons'], d['minis'])], source='Source: ' + topic['source_name'], sfx=d['sfx'])
    sp['gate'] = dict(source_url=topic['source_url'], must_contain=[sents[i] for i in d['quote_ids']], items=[dict(head=o['t']) for o in d['texts']], hook=d['hook'], title=d['title'], subtitle=d['subtitle'], closing=d['closing'])
    return sp

def repair_quotes(d, sents):
    """Deterministic repair: when a card's words are not in the quote the model named but ARE in another source sentence, point the card at that sentence (the source gate still verifies it). Never rewrites text."""
    tx = d.get('texts')
    if not isinstance(tx, list): return d
    ids = [i for i in (d.get('quote_ids') or []) if isinstance(i, int)]
    for o in tx:
        if not (isinstance(o, dict) and isinstance(o.get('t'), str)): continue
        tw = brief.words(o['t'])
        if not tw: continue
        def ratio(i): qw = set(brief.words(sents[i])); return len([w for w in tw if not brief.stem_in(w, qw)]) / len(tw)
        cur = o.get('quote_id')
        if isinstance(cur, int) and 0 <= cur < len(sents) and ratio(cur) <= .34: continue
        best = min(range(len(sents)), key=ratio)
        if ratio(best) <= .34 and all(x in sents[best] for x in brief.nums(o['t'])): o['quote_id'] = best
    for o in tx:
        if isinstance(o, dict) and isinstance(o.get('quote_id'), int) and o['quote_id'] not in ids: ids.append(o['quote_id'])
    if isinstance(d.get('quote_ids'), list) or ids: d['quote_ids'] = ids[:4]
    return d
def apply_fixes(d, errs, sents, iset):
    """If the judge rejected cards but gave a replacement for each rejected card, use the replacement only when code accepts it (3-7 words, <=32 chars, words from the same source sentence) and every other check still passes. Otherwise keep the errors."""
    fx = d.pop('_fixes', {})
    bad = [i for i in range(len(d['texts'])) if any(e.startswith('card %d ' % (i + 1)) for e in errs)]
    if not bad or any(i not in fx for i in bad) or len(bad) != len(errs): return errs
    new = json.loads(json.dumps(d))
    for i in bad: new['texts'][i]['t'] = fx[i].rstrip('.')
    if any(not (3 <= len(new['texts'][i]['t'].split()) <= 7 and len(new['texts'][i]['t']) <= 32) for i in bad): return errs
    if widen_subtitle(new, brief.check(new, sents, iset)) or check_text(new): return errs
    d['texts'] = new['texts']; return []
def widen_subtitle(d, errs):
    """The shared brief check caps the subtitle at 32 characters; this layout draws it in one line of 316 px, so the limit here is what MEASURES as fitting (code-computed), max 40 chars."""
    c = d.get('closing')
    if isinstance(c, str) and 70 < len(c.strip()) <= 90:
        w = c.split(); f = skiar.skia.Font(skiar.FB, 13.5)
        if any(max(f.measureText(' '.join(w[:k])), f.measureText(' '.join(w[k:]))) <= 300 for k in range(1, len(w))):
            errs = [x for x in errs if not x.startswith('closing must be a string of 1-70')]
    v = d.get('subtitle')
    if isinstance(v, str) and 32 < len(v.strip()) <= 40 and skiar.skia.Font(skiar.FR, 12.5).measureText(v) <= 316:
        return [x for x in errs if not x.startswith('subtitle must be a string of 1-32')]
    return errs
def mid_phrase(d, raw_sents):
    """Structural, language-agnostic: a card whose last 2 words sit inside a quoted sentence and are followed there by another word with NO punctuation in between
    stops in the middle of the source's phrase. No word lists. Limit: it also flags a legitimate card that happens to end where the source phrase goes on."""
    e = []
    for k, o in enumerate(d.get('texts', [])):
        if not isinstance(o, dict) or not isinstance(o.get('quote_id'), int) or not 0 <= o['quote_id'] < len(raw_sents): continue
        tail = re.findall(r"[A-Za-z0-9']+", o.get('t', ''))[-2:]
        if len(tail) < 2: continue
        m = re.search(r"\b" + r"\W+".join(re.escape(x) for x in tail) + r"\b(\W*)([A-Za-z0-9']+)", raw_sents[o['quote_id']], re.I)
        if m and re.fullmatch(r"[ ]+", m.group(1) or ' ') :
            e.append('card %d %r stops in the middle of a phrase of the source (it goes on with %r): finish the phrase or end the card where a phrase ends' % (k + 1, o['t'][:34], m.group(2)))
    return e
JUDGE = """You are a strict English copy editor. For each on-screen card below, decide if it is a COMPLETE, natural, grammatical short phrase that a viewer understands on its own (a full idea, not cut off, not a dangling modifier, not ending in the middle of a noun phrase or after a preposition). Also check FAITHFUL: the card must not say anything the quoted source sentence (given with each card) does not say, and must not change its meaning. Also mark a card vague when it has no clear idea of its own (for example only a noun phrase with a dangling verb form such as 'Bringing the gradient value'). Mark complete=false for a card that is cut off, vague OR unfaithful (say which in why). Return ONE JSON object: {"cards": [{"i": 1, "complete": true|false, "why": "<=12 words if not complete", "fix": "a complete 3-7 word replacement using only words from the same source sentence, or empty if complete"}, ...]} with one entry per card, in order.
LENIENCY: a card is complete if it is a grammatical clause or noun phrase that makes sense alone, even when the source sentence goes on after it; do not reject a card only because the source says more. Any replacement you suggest must be at most 28 characters (a short phrase, 3-5 words) and use only words that appear in the quote."""
def judge(router, d, log=print, suspects=(), sents=None):
    """Second model call: is every card a complete phrase? Returns a list of error strings (empty = all complete). A failed or malformed judge call is an error, never a pass."""
    try: from ai_router import AllProvidersFailed
    except ImportError: AllProvidersFailed = RuntimeError
    cards = [o['t'] for o in d['texts']]
    try: r = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_card_judge', system_prompt=JUDGE, user_prompt=json.dumps([dict(card=o['t'], quote=(sents[o['quote_id']] if sents and isinstance(o.get('quote_id'), int) and 0 <= o['quote_id'] < len(sents) else '')) for o in d['texts']]) + ('\nA structural check suspects these cards may stop where the source phrase goes on (it can be wrong; decide yourself): ' + ' | '.join(suspects) if suspects else ''))
    except AllProvidersFailed as ex: log('judge router failed:', str(ex)[:300]); return ['completeness judge unavailable: retry']
    log('judge answered by', r.get('provider') if isinstance(r, dict) else None, r.get('model') if isinstance(r, dict) else None)
    c = r.get('cards') if isinstance(r, dict) else None
    if not (isinstance(c, list) and len(c) == len(cards) and all(isinstance(x, dict) and isinstance(x.get('complete'), bool) for x in c)): return ['completeness judge gave an invalid answer: retry']
    norm = lambda z: re.sub(r'[^a-z0-9 ]', '', str(z).lower()).split()
    for i, x in enumerate(c):  # a rejection whose own suggestion is the same words is self-contradictory: treat the card as complete
        if x['complete'] is False and x.get('fix') and norm(x['fix']) == norm(cards[i]): x['complete'] = True
    d['_fixes'] = {i: str(x['fix']).strip() for i, x in enumerate(c) if not x['complete'] and x.get('fix')}
    return ['card %d %r is not a complete phrase (%s)%s' % (i + 1, cards[i][:34], str(x.get('why', ''))[:60], (' suggestion: ' + str(x['fix'])[:50]) if x.get('fix') else '') for i, x in enumerate(c) if not x['complete']]
