"""Two-stage, template-free design.
Stage 1 (script): the model writes the whole video as a script: card texts, one visual idea, a beat-by-beat hero storyboard (what appears, where, how it moves, at what second, with which sound)
and a small picture plus sound for each card. Code validates it (facts from the live quotes, text quality, timing) and a second model call judges it.
Stage 2 (compose): the model turns that script into drawing primitives (pipeline/scene2.py). Code checks the primitives (bounds, fit, overlaps) AND that every script beat is realised at its time.
The renderer only interprets primitives. Nothing here publishes or spends."""
import json, os, re
from . import brief, skiplan, skiar, scene2, sfx, skidesign as sd

def _lines(prefixes):
    return '\n'.join(l for l in sd.PROMPT.split('\n') if any(l.startswith(p) for p in prefixes))

S1_HEAD = """You are the screenwriter and art director for ONE 10-second English explainer Short about AI, for a USA/English/Europe audience. Write the SCRIPT of the whole video as ONE JSON object. A second step will turn your script into drawing primitives, so be concrete: name real objects, where they are on the panel, how they move, and when.
Fields (all validated by code):"""
S1_TAIL = """- "idea": one specific visual metaphor for THIS topic (15-160 chars), something a viewer could draw: concrete objects and what happens to them. Not "icons appear" and not a chart template.
- "metaphor": {"hero": 20-160 chars, the universally recognisable picture the big panel shows (examples of the KIND of thing: a wall between two groups of little people with an arrow breaking through it; a smooth curve versus a wiggly curve hugging noisy dots; a funnel with many dots going in and few coming out; a balance scale; a lock opening; a chain of gears), "recognise": 10-120 chars, what a viewer should understand at a glance WITHOUT reading any text}. Choose a picture people already know from daily life or school diagrams. Never abstract blocks or a generic dashboard.
- "storyboard": {"hero": 5-9 beats in time order, each {"t": seconds 0.9-6.8, at least 0.3 s after the previous beat, "show": 25-220 chars: the concrete objects that appear or change in the big panel, WHERE (left/right/top/bottom/centre), and HOW they move, "sound": 5-80 chars, the sound effect at that moment (a sound for the motion, no voice, no music tune)},
  "cards": exactly 3 items {"show": 15-140 chars, the small picture drawn at the right end of that card (a tiny recognisable pictogram of that card's idea, no text), "metaphor": 10-100 chars, the familiar thing that picture stands for, "sound": 5-80 chars},
  "mood": 10-120 chars: the colour mood and the sound mood}.
The hero beats must explain the topic visually from first to last beat, in the same order as the 3 cards tell it (start, change, result). Every beat adds something new.
Cards should tell a 3-step story (start, change, result). Keep wording simple and concrete."""
S1_LINES = ('- "quote_ids"', '- "texts"', '- TEXT QUALITY', '- "hook"', '- "yt_title"')

def stage1_prompt():
    body = _lines(S1_LINES).replace('Every on-screen claim must come from these sentences.', 'Every on-screen claim and label must come from these sentences.')
    body = body.replace('"minis": ', '')
    return S1_HEAD + '\n' + body + '\n' + S1_TAIL

JUDGE1 = """You are a strict storyboard editor for a 10-second explainer Short. Input: the topic, the 3 card texts and the storyboard (a visual idea, hero beats with times, card pictures).
Check: (1) the idea and beats are CONCRETE (named objects, where they are, how they move) and specific to the topic, not a generic chart or "icons appear"; (2) the beats, read in order, visually explain the same story as the 3 cards (start, change, result) and each beat adds something new; (3) each card picture matches ITS card text; (4) nothing shown claims more than the card texts and quotes say; (5) the sound cues fit the motions (sound effects only); (6) RECOGNISABLE: would a viewer who cannot read any text still recognise the concept from the described pictures? The hero metaphor and each card metaphor must be a familiar real-world picture or school diagram (walls, people, scales, curves with points, funnels, locks, gears, ladders), not abstract blocks, a generic dashboard or decoration. Reject if the picture would only make sense after reading the text.
Return JSON only: {"ok": true|false, "problems": [short strings, max 4, each naming the beat number or card number and what to change]}. Be strict but do not invent problems: if it is concrete and coherent, ok is true."""

def _storyboard_errors(d):
    e = []; sb = d.get('storyboard'); idea = d.get('idea')
    if not (isinstance(idea, str) and 15 <= len(idea) <= 160): e.append('idea must be 15-160 chars')
    if not isinstance(sb, dict): return e + ['storyboard must be an object with hero, cards, mood']
    hero = sb.get('hero')
    if not (isinstance(hero, list) and 5 <= len(hero) <= 9): e.append('storyboard.hero needs 5-9 beats')
    else:
        last = -1
        for i, b in enumerate(hero):
            if not isinstance(b, dict): e.append('hero beat %d must be an object' % i); continue
            bt, sh_, sn = b.get('t'), b.get('show'), b.get('sound')
            if not (isinstance(bt, (int, float)) and .9 <= bt <= 6.8): e.append('hero beat %d: t is %r, must be a number 0.9-6.8' % (i, bt)); continue
            if not (isinstance(sh_, str) and 25 <= len(sh_) <= 220): e.append('hero beat %d: show has %s chars, must be 25-220 (describe objects, place, motion)' % (i, len(sh_) if isinstance(sh_, str) else 'no')); continue
            if not (isinstance(sn, str) and 5 <= len(sn) <= 80): e.append('hero beat %d: sound has %s chars, must be 5-80 (name the sound effect)' % (i, len(sn) if isinstance(sn, str) else 'no')); continue
            if b['t'] < last + .3 - 1e-9: e.append('hero beat %d must start at least 0.3 s after the previous beat' % i)
            last = b['t']
    cs = sb.get('cards')
    if not (isinstance(cs, list) and len(cs) == 3 and all(isinstance(c, dict) and isinstance(c.get('show'), str) and 15 <= len(c['show']) <= 140 and isinstance(c.get('sound'), str) and 5 <= len(c['sound']) <= 80 for c in cs)): e.append('storyboard.cards needs exactly 3 items with show 15-140 and sound 5-80 chars')
    mt = d.get('metaphor')
    if not (isinstance(mt, dict) and isinstance(mt.get('hero'), str) and 20 <= len(mt['hero']) <= 160 and isinstance(mt.get('recognise'), str) and 10 <= len(mt['recognise']) <= 120): e.append('metaphor needs hero (20-160 chars) and recognise (10-120 chars)')
    if isinstance(cs, list) and not all(isinstance(c, dict) and isinstance(c.get('metaphor'), str) and 10 <= len(c['metaphor']) <= 100 for c in cs): e.append('each storyboard card needs metaphor (10-100 chars)')
    if not (isinstance(sb.get('mood'), str) and 10 <= len(sb['mood']) <= 120): e.append('storyboard.mood needs 10-120 chars')
    return e

def judge_script(router, d, topic, log=print):
    from ai_router import AllProvidersFailed
    try: r = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_card_judge', system_prompt=JUDGE1,
                                  user_prompt=json.dumps(dict(topic=topic['topic'], cards=[o['t'] for o in d['texts']], idea=d['idea'], metaphor=d['metaphor'], storyboard=d['storyboard'])))
    except AllProvidersFailed as ex: log('script judge router failed:', str(ex)[:200]); return ['script judge unavailable: retry']
    if not (isinstance(r, dict) and isinstance(r.get('ok'), bool)): return ['script judge gave an invalid answer: retry']
    log('script judge', r.get('ok'), '|', str(r.get('problems'))[:240])
    return [] if r['ok'] else ['storyboard judge: ' + '; '.join(str(x)[:90] for x in (r.get('problems') or ['not concrete enough'])[:4])]

def script(router, topic, sents, attempts=8, log=print):
    from ai_router import AllProvidersFailed
    listing = '\n'.join('%d. %s' % (i, x) for i, x in enumerate(sents)); iset = set(skiplan.TABLER); ph = skiplan.TABLER[:3]; prev = ''; last = None; err = ''; jr = {}
    for a in range(attempts):
        try:
            d = router.complete_json(chain=os.environ.get('STAGE_CHAIN') or os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_skia_design', system_prompt=stage1_prompt(),
                                     user_prompt='SOURCE SENTENCES:\n%s\nTopic: %s\n%s' % (listing, topic['topic'], ('YOUR PREVIOUS ANSWER (keep every field that is not listed in the problems; change only what fails):\n%s\nPROBLEMS TO FIX: %s' % (json.dumps(last)[:5000], err)) if err else ''))
        except AllProvidersFailed as ex: log('router failed:', str(ex)[:300]); err = 'provider error'; continue
        if not isinstance(d, dict): err = 'answer must be a JSON object'; continue
        d.setdefault('layout', 'vertical-flow'); d['beats'] = 3; d['icons'] = ph; sd.repair_quotes(d, sents); last = json.loads(json.dumps(d))
        errs = sd.widen_subtitle(d, brief.check(d, sents, iset)) + sd.check_text(d, tw=186) + _storyboard_errors(d)
        if not errs:
            errs = sd.judge(router, d, log, sd.mid_phrase(d, sents), sents)
            kept = []
            for x in errs:  # the judge is a small model and can repeat a rejection of a card that every code check accepts: after it rejects the SAME text twice, the code checks decide
                m = re.match(r'card (\d+) ', x); tx = d['texts'][int(m.group(1)) - 1]['t'] if m and 0 < int(m.group(1)) <= len(d['texts']) else None
                if tx is not None:
                    jr[tx] = jr.get(tx, 0) + 1
                    if jr[tx] >= 2: log('judge repeated its rejection of %r: code checks decide, accepted' % tx); continue
                kept.append(x)
            errs = kept
            if errs: errs = sd.apply_fixes(d, errs, sents, iset)
        if not errs: errs = judge_script(router, d, topic, log)
        if not errs: log('script accepted on attempt', a + 1, '| answered by', d.get('provider'), d.get('model')); return d
        err = '; '.join(errs)[:900] + ((' | ALSO the previous attempt was rejected for: ' + prev) if prev else ''); prev = '; '.join(errs)[:300]; log('script attempt', a + 1, 'rejected:', err[:300])
    return None

S2 = """You are the motion designer. You receive a finished SCRIPT (card texts, a visual idea, a beat-by-beat hero storyboard, a picture for each card, a mood). Turn it into drawing primitives. Return ONE JSON object only. Do not change the script's words.
PRIMITIVES (all coordinates are integers in a panel; the hero panel is 316 wide and 214 high; keep every element 14 px or more from the panel edge, including its size, text width and movement):
- {"k":"shape","shape":"circle|rect|pill|triangle|diamond|ring","x":cx,"y":cy,"w":w,"h":h,"fill":"acc|acc2|sub|dim|white|none","stroke":"acc|acc2|sub|dim|white|none","glow":true|false}
- {"k":"line","pts":[[x,y],...2-8 points],"curve":true|false,"w":1.5-6,"c":token,"dash":true|false,"arrow":true|false}   (fx draw or fade; a line is a connector, path, trend or arrow)
- {"k":"text","text":"1-16 chars","x":cx,"y":cy,"size":11-16,"c":token}   (a label; its words must come from your quotes; it must sit inside, above or below the shape or icon it names, within 26 px)
- {"k":"icon","name":<menu>,"x":cx,"y":cy,"size":16-48,"c":token}
Every element also has: "beat": the index of the script beat it belongs to (hero only), "t": seconds when it appears, "fx": "fade|pop|rise|grow|draw|slide_l|slide_r" (grow: a shape grows from its bottom edge; draw: a line draws itself), optional "dur" 0.2-1.4, optional "move": {"to":[x,y],"t":seconds,"dur":0.3-2} (shapes, text, icons move to a new centre), optional "loop":"float|pulse|spin" (spin only for icons), "why": 3-70 chars, what the element means, optional "snd": the sound for its appearance: pop|tick|soft|slide|hit|ping|sparkle|icon|swish|none (follow the script's sound cues).
CRAFT: the hero must draw the script's metaphor so that a viewer recognises it without text: build pictograms from primitives (a person = a circle head over a pill body, grouped in two small crowds; a wall = a column of 3-4 stacked rects; scattered data = 8-12 small circles; a fitted curve = a smooth curved line through or beside the dots, a bad fit = a wiggly line touching every dot; a scale = a triangle with a tilted pill and two circles; a lock = a rect with a ring above; an arrow breaking through = a thick arrow line ending in a burst). Build recognisable objects from several primitives (a slider = a pill track plus a circle knob that moves; a dial = a ring plus a line; a document = a rect plus short lines; a growing stack = rects that pop one after another; a chain = circles joined by arrow lines). Use 10-14 hero elements, vary sizes (one clear hero object, supporting objects smaller), use glow on the single most important object, use both accent colours, and make things move (knobs slide, lines draw, objects grow or travel with "move"). Labels are 12-16 px, Capitalised.
RULES CHECKED BY CODE: elements must not overlap (a smaller one may sit fully inside a larger one, e.g. a label in a shape); no line may cross a text; text must fit; the scene must spread over most of the panel; at least 2 elements move, grow, draw or slide; the scene needs 1-4 text labels.
Fields:
- "scene": 9-16 hero elements (with at least one line or arrow, one icon and two different shape types). EVERY script beat i must be realised: at least one element with "beat": i and "t" within 0.3 s of that beat's t, drawing what the beat's "show" says. Compose freely from the idea; do not fall back on a generic chart.
- "mini_scenes": exactly 3 lists, one per card, in card order, each 2-5 elements in a 66 x 38 box (keep 3 px from the edge), drawing that card's "show", NO text elements, "t" is 0-1.2 s after the card appears, no "beat" field, icons size 12-30.
- "icons": exactly 3 different names, one per card, from this menu (name, then meanings; answer with the name only): {ICONS}. The icon must mean what its card says.
"""

def stage2_prompt():
    return S2.replace('{ICONS}', skiplan.icon_menu()) + _lines(('- "design"', '- "sfx"'))

def _word_ok(sents, ids):
    qw = set(); nums = set()
    for i in ids: qw |= set(brief.words(sents[i])); nums |= set(brief.nums(sents[i]))
    def bad(tx):
        b = [w for w in brief.words(tx) if not brief.stem_in(w, qw)] + [n for n in brief.nums(tx) if n not in nums]
        return b
    return bad

def check2(c, scr, sents, recent_audio=()):
    e = []
    ids = [i for i in scr['quote_ids'] if isinstance(i, int) and 0 <= i < len(sents)]
    iset = set(skiplan.TABLER)
    ic = c.get('icons')
    if not (isinstance(ic, list) and len(ic) == 3 and all(i in iset for i in ic) and len(set(ic)) == 3): e.append('icons: exactly 3 different names from the menu')
    ds = c.get('design')
    if not (isinstance(ds, dict) and all(isinstance(ds.get(k), str) and sd.HEX.match(ds[k]) for k in ('acc', 'acc2', 'bg'))): e.append('design needs hex colours acc, acc2, bg like "#38d6ff"')
    e += sfx.check(c.get('sfx'), recent_audio)
    sc = c.get('scene'); hero = scr['storyboard']['hero']
    if isinstance(sc, list):
        # beat/time coverage first so the model sees it with the geometry errors
        cov = []
        for i, b in enumerate(hero):
            if not any(isinstance(x, dict) and x.get('beat') == i and isinstance(x.get('t'), (int, float)) and abs(x['t'] - b['t']) <= .3 for x in sc): cov.append(i)
        if cov: e.append('script beats %s have no element with "beat": i and "t" within 0.3 s of the beat time (beat times: %s)' % (cov, [b['t'] for b in hero]))
        e += scene2.check(sc, 'hero', _word_ok(sents, ids), iset)
    else: e.append('scene must be a list of elements')
    ms = c.get('mini_scenes')
    if not (isinstance(ms, list) and len(ms) == 3): e.append('mini_scenes must be a list of exactly 3 scenes')
    else:
        for k, m in enumerate(ms):
            for x in scene2.check(m, 'mini', None, iset): e.append('mini_scene %d: %s' % (k + 1, x))
        if skiar.card_size([o['t'] for o in scr['texts']], 186) < 13: e.append('card texts are too wide to leave room for the small pictures: the script must be shortened (stage 1)')
    return e[:10]

def compose(router, scr, topic, sents, attempts=10, log=print, recent_audio=(), recent_colors=(), last=None, feedback=''):
    from ai_router import AllProvidersFailed
    err = feedback; prev = ''
    for a in range(attempts):
        try:
            c = router.complete_json(chain=os.environ.get('STAGE_CHAIN') or os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_skia_design', system_prompt=stage2_prompt(),
                                     user_prompt='SCRIPT:\n%s\nQuote sentences you may take label words from: %s\nColours of recent videos (do not reuse): %s\nSound palettes of recent videos (do not copy): %s\n%s' % (
                                         json.dumps(dict(idea=scr['idea'], metaphor=scr['metaphor'], card_texts=[o['t'] for o in scr['texts']], storyboard=scr['storyboard']), indent=1), json.dumps([sents[i] for i in scr['quote_ids']]),
                                         ', '.join(recent_colors) or 'none', json.dumps(list(recent_audio)) or 'none',
                                         ('YOUR PREVIOUS ANSWER (keep every part that is not listed in the problems; change only what fails):\n%s\nPROBLEMS TO FIX: %s' % (json.dumps(last)[:7000], err)) if err else ''))
        except AllProvidersFailed as ex: log('router failed:', str(ex)[:300]); err = 'provider error'; continue
        if not isinstance(c, dict): err = 'answer must be a JSON object'; continue
        last = {k: v for k, v in c.items() if k not in ('provider', 'model', 'route')}
        errs = check2(c, scr, sents, recent_audio)
        if not errs: log('composition accepted on attempt', a + 1, '| answered by', c.get('provider'), c.get('model')); return c
        err = '; '.join(errs)[:1100] + ((' | ALSO the previous attempt was rejected for: ' + prev) if prev else ''); prev = '; '.join(errs)[:300]; log('compose attempt', a + 1, 'rejected:', err[:300])
    return None

CRITIC = '''You are a strict viewer looking at ONE frame of a short explainer video (the big picture panel in the middle, the title above it, three cards below). Judge ONLY the big picture panel. Reply with JSON only: {"sees": "what you literally see in the panel, 10-40 words", "recognisable": true or false, "problems": "if false: 2-4 concrete, fixable changes to the drawing, naming shapes, positions and what each should look like so that a person recognises the intended picture, 20-400 chars; else empty"}.
recognisable is true only if someone who cannot read the text would recognise the intended concept from the picture alone (not abstract blocks, not a bare arrow between squares).'''

def _frame_b64(topic, scr, c, sents):
    import base64
    d = dict(scr); d.update(scene=c['scene'], mini_scenes=c['mini_scenes'], icons=c['icons'], design=c['design'], sfx=c['sfx'], motif='scene')
    sp = build2(topic, d, sents); img = skiar.frame(sp, 6.5)
    return base64.b64encode(bytes(img.encodeToData(skiar.skia.kPNG, 90))).decode()

def critic(router, topic, sents, scr, c, log):
    try:
        b = _frame_b64(topic, scr, c, sents)
        r = router.complete_auto(system_prompt=CRITIC, user_prompt='Intended picture: %s | the viewer should recognise: %s' % (scr['metaphor']['hero'], scr['metaphor']['recognise']),
                                 output_type='text', image_data=b, image_mime_type='image/png', chain=os.environ.get('CRITIC_CHAIN', 'creative'), operation='reels_frame_critic')
        t = r.get('text') or r.get('provider_text') or r.get('content') or ''
        if not isinstance(t, str): t = json.dumps(t)
        if '{' not in t: log('critic payload keys', list(r.keys()), '| head', json.dumps({k: str(x)[:160] for k, x in r.items() if k not in ('image', 'audio')})[:500]); t = json.dumps(r, default=str)
        v = json.loads(t[t.index('{'):t.rindex('}') + 1])
        if 'recognisable' not in v and isinstance(v.get('text'), str) and '{' in v['text']: v = json.loads(v['text'][v['text'].index('{'):v['text'].rindex('}') + 1])
        log('critic', r.get('provider'), r.get('model'), '|', str(v)[:400]); return v
    except Exception as ex:
        log('critic unavailable:', str(ex)[:200]); return None

def refine(router, topic, sents, scr, c, recent_audio, recent_colors, log, rounds=int(os.environ.get('REFINE_ROUNDS', '2'))):
    """Render the hero frame, let a vision model judge whether the picture is recognisable, recompose with its concrete fixes. A new composition replaces the old one only if it passes every validator."""
    for r in range(rounds):
        v = critic(router, topic, sents, scr, c, log)
        if not v or v.get('recognisable') is True or not isinstance(v.get('problems'), str) or not v['problems'].strip(): return c
        fb = 'A VIEWER LOOKING AT THE RENDERED FRAME SAYS the picture is not recognisable. They see: %s. Fix: %s' % (str(v.get('sees'))[:300], v['problems'][:500])
        last = {k: x for k, x in c.items() if k not in ('provider', 'model', 'route')}
        n = compose(router, scr, topic, sents, attempts=5, log=log, recent_audio=recent_audio, recent_colors=recent_colors, last=last, feedback=fb)
        if not n: log('refine round', r + 1, 'produced no valid scene, keeping previous'); return c
        c = n; log('refine round', r + 1, 'accepted new composition')
    return c

def design2(router, topic, sents, recent_colors=(), recent_audio=(), log=print):
    scr = script(router, topic, sents, log=log)
    if not scr: return None
    c = compose(router, scr, topic, sents, log=log, recent_audio=recent_audio, recent_colors=recent_colors)
    if not c: return None
    c = refine(router, topic, sents, scr, c, recent_audio, recent_colors, log)
    d = dict(scr); d.update(scene=c['scene'], mini_scenes=c['mini_scenes'], icons=c['icons'], design=c['design'], sfx=c['sfx'], motif='scene', provider=c.get('provider'), model=c.get('model'))
    return d

def build2(topic, d, sents):
    sp = dict(id=topic['id'], look=skiar.make_look(d['design']['acc'], d['design']['acc2'], d['design']['bg']), motif='scene', mp={}, scene=d['scene'], title=d['title'], subtitle=d['subtitle'], closing=d['closing'],
              cards=[dict(t=o['t'], icon=i, scene=m) for o, i, m in zip(d['texts'], d['icons'], d['mini_scenes'])], source='Source: ' + topic['source_name'], sfx=d['sfx'])
    sp['gate'] = dict(source_url=topic['source_url'], must_contain=[sents[i] for i in d['quote_ids']], items=[dict(head=o['t']) for o in d['texts']], hook=d['hook'], title=d['title'], subtitle=d['subtitle'], closing=d['closing'])
    return sp
