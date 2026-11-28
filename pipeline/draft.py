"""Draft new topic specs with the user's ai-provider-router (free-tier providers via secrets). UNTESTED without provider keys.
The model only proposes; the source gate (sourcecheck) decides. A quote the model invents will not be on the page, so the spec is rejected."""
import json, os, re, sys
from . import sourcecheck, brief
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ALLOWED = ('https://aws.amazon.com/what-is/', 'https://developers.google.com/machine-learning/', 'https://help.openai.com/', 'https://www.ibm.com/think/topics/', 'https://cloud.google.com/discover/', 'https://learn.microsoft.com/')
# Probed live through the router (README usage, explicit provider+model): these answered a JSON task in 1-6 s.
# Avoided: google_gemini gemini-3.7-flash (hangs), gemini-3-flash (404), huggingface (needs pre-paid credits),
# several openrouter ':free' slugs (now paid-only) and nvidia models past end of life.
BRIEF = os.environ.get('LOCKED_BRIEF', '1') == '1'
SK = os.environ.get('SKELETON', '1') == '1'  # code-built layout skeleton; the model only picks style inside it
MODELS_ENV = os.environ.get('DRAFT_MODELS')
CHAIN_MODE = os.environ.get('DRAFT_USE_CHAIN', '1') == '1'  # default: the router's own multi-key/model failover; no hand-rolled model list
TARGET = int(os.environ.get('REVIEW_TARGET', '7')); FLOOR = int(os.environ.get('REVIEW_FLOOR', '6'))
MODELS = [('google_gemini', 'gemini-3.5-flash'), ('google_gemini', 'gemini-2.5-flash'), ('openrouter', 'google/gemma-4-31b-it:free'), ('google_gemini', 'gemini-2.5-flash-lite'), ('openrouter', 'openrouter/free'), ('nvidia', 'nvidia/nemotron-3-ultra-550b-a55b')]
if MODELS_ENV: MODELS = [tuple(x) for x in json.loads(MODELS_ENV)]
def scene_examples():
    L = json.load(open(ROOT + '/topics/scene_examples.json'))
    return json.dumps([{k: e[k] for k in ('hook', 'title', 'subtitle', 'beats', 'scene')} for e in L], separators=(',', ':'))
SYSTEM = """You design 10-second English explainer Shorts about AI for a USA/English/Europe audience. You choose the facts, the scene layout and the icons. Return ONE JSON object, nothing else.
Keys: id (kebab-case); hook (exactly 2 lines, 3-26 characters each: a curious question or claim, typed on screen); title (<=24 chars); subtitle (<=32); icon (optional hero icon name); template; items (3 or 4 objects; leave out when template is scene); closing (<=46); source_name; source_url; quote_ids (2-4 integers: the numbers of the SOURCE SENTENCES listed below that support every claim shown; do not write quotes yourself); yt_title; description (<=300 chars, no links); hashtags (exactly 3, first #AI, last #Shorts).

DEFAULT: design a fresh, bespoke scene for THIS topic (template "scene"). Do not reuse a generic layout: pick visual metaphors that explain the idea (a curve with a ball for iteration, chips for pieces, a stack of documents, a pipeline of icons, bars for amounts, a ring for a share).
Scene format: "template":"scene", "beats":3 or 4 (reveal steps, in time order), and "scene":{"camera":{"push":0.0-0.08}(optional slow zoom),"elements":[5-30 elements]}. "items" is not needed.
Canvas is 360 wide x 640 tall. Draw only in the content area x 14..346, y 158..528 (title is above, closing line below). Every element: "type", "beat" (0..beats-1, when it appears), optional "delay" (s), "anim" (fade|rise|slide-left|slide-right|pop|draw|type), "dur" (s), "loop" (pulse|float), "id".
Colors are names only: acc, acc_soft, txt, sub, glow, panel, base.
Types: text {t<=70 chars,x,y (center),size 7-30,w 400-800,color,maxw (wraps, 3 lines max),anchor "mm"|"lm"}; chip {t,x,y,size,fill,stroke}; rect {x,y,w,h,r,fill,stroke (top-left corner)}; circle {x,y,r,fill,stroke}; line {pts:[[x,y]...2-12],smooth(true = curve),sw,color,dash,arrow}; use anim draw to draw it over time; icon {name,x,y,k (scale),color}; stack {x,y,w,h,n 2-5} (stack of documents); bar {x,y,w,h,value 0-1,anim draw}; ring {x,y,r,value 0-1}; ball {pts (a path), at:[beat numbers, 2-5], r}: a ball that moves along the path, one stage per listed beat; sparks {x,y,n,spread}.
Text boxes must not overlap each other and must stay inside the content area (checked; overlapping or out-of-area text is rejected with the element number). Keep text short, plain, and backed by the source sentences. Spread elements over at least 3 beats. Include at least one non-text shape.
SCENE CONTRACT (every point is checked by code; a scene that breaks one is rejected and you get the exact failure back):
1. BEATS: "beats" is 3 or 4 and must equal (highest "beat" used by any element) + 1. Every beat from 0 to beats-1 must introduce at least 2 elements. Beat 0 shows the first idea, the last beat shows the result.
2. ZONES (y from top, canvas 360x640): y<158 is the title and subtitle: put NOTHING there (no element may start above y156). y158-270 = zone A (start of the story). y270-400 = zone B (the middle / focal object). y400-528 = zone C (the result). The final frame must have ink in all three zones: at least one element reaching y<=260 and one reaching y>=430. Never leave the bottom third empty and never leave the top of the content area empty.
3. LAYOUT: choose exactly ONE layout and use it consistently: (a) vertical flow: 3-4 stages stacked top to bottom joined by arrow lines; (b) horizontal-then-down: two items side by side in zone A joined to one result in zone B and a conclusion in zone C; (c) curve with a ball: a smooth drawn line across zones A-C with a ball that steps down it, labels at the points; (d) radial: a ring or circle in zone B with 3-4 chips around it; (e) stack and search: a document stack, an arrow, a processing box, an output chip; (f) before/after: two panels side by side, then an arrow and a result bar. Vary the layout from the previous videos.
4. RICHNESS (measured on the render): at least 8 non-text elements, at least 5 different non-text types (e.g. rect, chip, line with arrow, icon, ball, stack, bar, ring, circle, sparks), at least 1 icon naming a real thing, at least 2 motion devices (anim draw on a line, a ball, a loop pulse/float, camera push). Text: at most 4 text blocks, each 2-7 words, size 11-13 (one key phrase up to 18).
5. TEXT PLACEMENT: a text box never overlaps another text box, never touches an icon, a stack or a shape edge. Put a label 8 px or more away from every outline: inside a rect, centre it with at least 10 px padding; outside, leave a gap. Keep every text box inside x14-346, y158-528.
6. FORBIDDEN: elements that start above y156; boxes whose edge runs through text; a rect or circle whose position or size leaves the canvas; empty placeholder shapes; a scene that is only boxes with text and arrows (use a ball, a drawn curve, a stack, chips or a ring); decorative sparks or icons with no meaning; the same layout as the last video; any number or claim that is not in the quoted source sentences.
7. CHECK YOURSELF before answering: count beats, zones used, non-text elements, types, icons, motion devices, text blocks and that no two boxes overlap. Fix the JSON, then answer with the JSON only.
Five valid example scenes (study the style: moving ball on a path, chips, stacked documents, a ring, flow arrows; do not copy): {SCENES}
Fallback only if a scene keeps failing: template picks a stock layout. Choose the one that fits the idea (do not always use steps):
- steps: numbered list. item {head<=24, detail<=78, icon?}
- cards: stacked cards. item {head, detail, icon?}
- flow: connected pipeline, 3-4 stages. item {head, detail, icon?}
- loop: cycle diagram, 3-4 nodes, optional top-level "center" (<=12 chars). item {head<=14, detail<=34, icon?}
- bars: horizontal bars; every number must be in a must_contain quote. item {head, value (number), detail (value text)}
- chips: pieces of text as chips, e.g. tokens. item {head (the piece), detail (caption shown after the piece appears)}
- compare: two columns, top-level "columns": [A, B]. item {head (row label), left, right (<=78)}
- bubbles: chat. item {side: "user"|"ai", detail}
- curve: a curve with a ball stepping down it, one step per item; for processes that iterate toward a better result. optional top-level "curve_label" (<=10 chars). item {head<=30, detail}
- bignum: item 0 = {head: the big figure, detail: what it measures}, other items = {head, detail}. The figure must be in a must_contain quote.
Icons (optional, vary them): {ICONS}.
Rules: every claim on screen must be backed by a must_contain quote from the page; no figure that is not in a quote; no medical, legal or financial advice; no brand rankings. source_url must start with one of the allowed prefixes. Keep wording simple, concrete, factual.
HARD LIMITS (specs over a limit are rejected and wasted): hook = JSON array of 2 strings, each 3-18 chars, e.g. ["Bad answer?", "Fix the prompt."]; closing <=46 chars (hard max 80), one short sentence, e.g. "Clear instructions get better output."; each item head <=24 chars and detail <=78 chars. Count characters; too-long text is rejected, never shortened for you.
Example of a valid spec: {EXAMPLE}"""
EXAMPLE = json.dumps(json.load(open(ROOT + '/topics/queue.json'))[0] if False else {'id': 'prompt-basics', 'hook': ['Bad answer?', 'Fix the prompt.'], 'title': 'Better prompts', 'subtitle': '3 habits that help', 'icon': 'wand-sparkles', 'template': 'steps', 'items': [{'head': 'Be unambiguous', 'detail': 'Say exactly what you want back.', 'icon': 'target'}, {'head': 'Add context', 'detail': 'Include the output format you need.', 'icon': 'layers'}, {'head': 'Refine and retry', 'detail': 'Prompt engineering is iterative.', 'icon': 'refresh-cw'}], 'closing': 'Clear instructions get better output.', 'source_name': 'AWS, What is Prompt Engineering?', 'source_url': 'https://aws.amazon.com/what-is/prompt-engineering/', 'must_contain': ['Prompt engineering is an iterative process'], 'yt_title': '3 habits for better AI prompts', 'description': 'Short plain description.', 'hashtags': ['#AI', '#PromptEngineering', '#Shorts']})
def norm(spec, idea=None):
    """Fix harmless shape slips only (hook given as one string). Never edits claims."""
    h = spec.get('hook')
    if isinstance(h, str):
        parts = [x.strip() for x in h.replace('\\n', '|').split('|') if x.strip()]
        if len(parts) == 2: spec['hook'] = parts
    lim = dict(title=32, subtitle=52, closing=100, head=30, detail=100)
    def cut(t, n):
        t = str(t).strip()
        return t
        t = t[:n].rsplit(' ', 1)[0].rstrip(',;:-')
        return t
    for k in ('title', 'subtitle', 'closing'):
        if isinstance(spec.get(k), str): spec[k] = cut(spec[k], lim[k])
    for it in spec.get('items', []):
        if isinstance(it, dict):
            for k in ('head', 'detail'):
                if isinstance(it.get(k), str): it[k] = cut(it[k], lim[k])
    if isinstance(spec.get('hook'), list): spec['hook'] = [cut(x, 28) for x in spec['hook']]
    if isinstance(spec.get('items'), list) and len(spec['items']) > 4: spec['items'] = spec['items'][:4]
    if idea:
        spec['source_url'] = idea['source_url']
        spec.setdefault('source_name', idea.get('source_name') or ((('AWS' if 'aws.amazon.com' in idea['source_url'] else 'Source') + ', ' + idea['topic']) if idea.get('topic') else 'Source'))
    sc = spec.get('scene')
    if isinstance(sc, dict) and isinstance(sc.get('elements'), list):
        try:  # harmless shape slip: the beat count must match the beats the elements use (3 or 4); never touches claims
            mb = max(int(e.get('beat', 0)) for e in sc['elements'] if isinstance(e, dict))
            nb = min(4, max(3, mb + 1)); spec['beats'] = nb
            for e in sc['elements']:
                if isinstance(e, dict) and int(e.get('beat', 0)) > nb - 1: e['beat'] = nb - 1
        except Exception: pass
    spec.setdefault('yt_title', spec.get('title', ''))
    spec.setdefault('description', spec.get('subtitle', ''))
    spec.setdefault('hashtags', ['#AI', '#Explained', '#Shorts'])
    try:
        from . import make
        ok = make.ICONSET(); d = 'sparkles' if 'sparkles' in ok else None
        for o in [spec] + list(spec.get('items', [])) + [e for e in (spec.get('scene') or {}).get('elements', []) if isinstance(e, dict) and e.get('type') == 'icon']:
            k = 'name' if o.get('type') == 'icon' else 'icon'
            if isinstance(o, dict) and o.get(k) and o[k] not in ok:
                if d: o[k] = d
                else: o.pop(k)
    except Exception: pass
    if idea and not spec.get('source_url'): spec['source_url'] = idea['source_url']
    return spec
def used_layouts(q): return [x.get('layout', '') for x in q[-(2 if brief.HERO else 3):] if isinstance(x, dict)] or ['none']
def icons():
    try:
        from . import render
        return ', '.join(render.lucide_names())
    except Exception: return ''
def sentences(url, n=60):
    t = sourcecheck.page_text(url)
    out = []
    for x in re.split(r'(?<=[.!?])\s+', t):
        if 45 <= len(x) <= 230 and len(x.split()) >= 8 and x not in out and not re.search(r'account|pricing|sign in|cookie|subscribe|contact us|learn more|get started|resources|hub', x): out.append(x)
    return out[:n]
def main():
    from ai_router import AIRouter, AllProvidersFailed
    from . import make
    q = json.load(open(ROOT + '/topics/queue.json')); mp = ROOT + '/manifest.json'
    mani = json.load(open(mp)) if os.path.exists(mp) else []
    have = [x['id'] for x in q] + [x['id'] for x in mani]
    ideas = json.load(open(ROOT + '/topics/ideas.json'))
    todo = [i for i in ideas if i['id'] not in have]
    if not todo: print('no ideas left: extend topics/ideas.json'); return 3
    import random; idea = random.choice(todo); used_t = [x['template'] for x in q[-3:]] + []
    router = AIRouter(config_dir=os.environ.get('AI_ROUTER_CONFIG_DIR', 'ai-provider-router/config'), state_db=os.environ.get('AI_ROUTER_STATE_DB', '/tmp/ai_router.db'))
    providers = os.environ.get('AI_ROUTER_PROVIDERS', 'nvidia')
    err = ''; best = (-1, None)
    sents = sentences(idea['source_url'])
    listing = '\n'.join('%d. %s' % (i, x) for i, x in enumerate(sents))
    bf = None
    if BRIEF:
        from . import brief
        iset = make.ICONSET()
        def get_brief(avoid):
            """Stage 1. A layout in `avoid` (used in the last 3 videos, or one that just failed review) is rejected by code, not just discouraged."""
            berr = ''
            for ba in range(int(os.environ.get('BRIEF_ATTEMPTS', '6'))):
                try:
                    b = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_brief', system_prompt=brief.PROMPT.replace('{ICONS}', icons()) % (brief.LAYOUTS,),
                                             user_prompt='SOURCE SENTENCES:\n' + listing + '\nTopic: %s\nLayouts you may NOT use now (code rejects them): %s\n%s' % (idea['topic'], ', '.join(avoid) or 'none', ('Previous brief was rejected by code: ' + berr) if berr else ''))
                except AllProvidersFailed as e: print('router failed (brief):', str(e)[:160]); berr = 'provider error'; continue
                berrs = brief.check(b, sents, iset)
                if isinstance(b, dict) and b.get('layout') in avoid: berrs.append('layout %r is not allowed now (used in the last 3 videos or it just failed): choose one of %s' % (b.get('layout'), [x for x in brief.LAYOUTS if x not in avoid]))
                if not berrs: print('brief locked:', json.dumps({k: b[k] for k in ('layout', 'beats', 'quote_ids')}), [o['t'] for o in b['texts']]); return b
                berr = '; '.join(berrs)[:600]; print('brief attempt', ba + 1, 'rejected:', berr[:300])
            return None
        recent = [x for x in used_layouts(q) if x and x != 'none']
        bf = get_brief(recent)
        if bf is None: print('no valid brief: nothing drawn'); router.close(); return 2
    try:
        for attempt in range(int(os.environ.get('DRAFT_ATTEMPTS', '10'))):
            if bf and SK and attempt == int(os.environ.get('REROLL_AT', '5')):
                nb2 = get_brief(recent + [bf['layout']])  # same facts, new layout: five attempts on one layout were not enough
                if nb2: bf = nb2; best = (-1, None); err = ''; print('layout re-rolled to', bf['layout'])
            user = (brief.lock_prompt(bf) if bf else '') + 'SOURCE SENTENCES (pick quote_ids from these, and only state facts they support):\n' + listing + '\nTopic: %s\nPreferred source page: %s\nAllowed source prefixes: %s\nAlready used ids: %s\nRecently used templates (prefer a different one): %s\n%s' % (
                idea['topic'], idea['source_url'], ', '.join(ALLOWED), ', '.join(have), ', '.join(used_t), ('Previous attempt was rejected: ' + err) if err else '')
            if bf and SK:
                from . import skeleton
                skeleton.RECENT_MOTIFS[:] = [x.get('hero_motif') for x in q[-3:] if isinstance(x, dict) and x.get('hero_motif')]
                try:
                    st = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_style', system_prompt=skeleton.style_system(),
                                              user_prompt=skeleton.style_prompt(bf) + 'Motifs you may NOT use now: %s.\n' % (', '.join(skeleton.RECENT_MOTIFS) or 'none') + (('Previous style was rejected by code: ' + err) if err else ''))
                except AllProvidersFailed as e: print('router failed (style):', str(e)[:160]); err = 'provider error'; continue
                se = skeleton.check_style(st, bf)
                if se: err = 'style rejected: ' + '; '.join(se)[:400]; print('attempt', attempt + 1, 'rejected:', err[:300]); continue
                spec = {'template': 'scene', 'beats': bf['beats'], 'scene': skeleton.build(dict(bf, id=idea['id']), st, idea['id'] + str(attempt)), 'hero_motif': (st.get('hero') or {}).get('motif')}
            else:
              try:
                  pv, mdl = MODELS[attempt % len(MODELS)]
                  kw = {} if (CHAIN_MODE and not MODELS_ENV) else dict(provider=pv, model=mdl)
                  spec = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative' if CHAIN_MODE else 'default'), **kw, operation='reels_topic_spec',
                                              system_prompt=SYSTEM.replace('{SCENES}', scene_examples()).replace('{ICONS}', icons()).replace('{EXAMPLE}', EXAMPLE), user_prompt=user)
              except AllProvidersFailed as e: print('router failed:', str(e)[:200]); err = 'provider error'; continue
            spec['id'] = idea['id']
            if bf:
                for k in ('hook', 'title', 'subtitle', 'closing', 'yt_title', 'description', 'quote_ids'): spec[k] = bf[k]
                spec['template'] = 'scene'; spec['layout'] = bf['layout']; spec.pop('items', None)
            try:
                raw_ids = None
                raw_ids = spec.get('quote_ids', spec.get('quote_id', spec.get('must_contain')))
                ids = spec.pop('quote_ids', None) or spec.pop('quote_id', None)
                if not ids and spec.get('must_contain'):
                    ids = []
                    for ph in spec.pop('must_contain'):
                        n = sourcecheck.norm(str(ph))
                        hit = [i for i, x in enumerate(sents) if n and (n in x or x in n)]
                        if hit: ids.append(hit[0])
                if isinstance(ids, list): ids = [i.get('id', i.get('n')) if isinstance(i, dict) else i for i in ids]
                if isinstance(ids, (int, str)): ids = re.findall(r'\d+', str(ids))
                spec['must_contain'] = [sents[int(i)] for i in ids if 0 <= int(i) < len(sents)][:4]
                assert len(spec['must_contain']) >= 2
            except Exception as e: err = 'quote_ids must be a JSON array of 2-4 sentence numbers from 0 to %d (got %r)' % (len(sents) - 1, str(raw_ids)[:80]); print('attempt', attempt + 1, 'rejected:', err[:150]); continue
            spec = norm(spec, idea)
            if bf:
                spec['beats'] = spec.get('beats') if isinstance(spec.get('beats'), int) else bf['beats']
                ce = brief.conform(spec, bf)
                if ce: err = 'scene departs from the locked brief: ' + '; '.join(ce); print('attempt', attempt + 1, 'rejected:', err[:300]); continue
            try:
                assert spec['source_url'].startswith(ALLOWED), 'source not on allowlist'
                make.validate(spec); err = '; '.join(sourcecheck.check(spec))
            except Exception as e:
                err = 'invalid spec: %s: %s' % (type(e).__name__, e)
                if 'HTTPError' in err: err += ' (source_url does not load; use the preferred source page)'
            if not err:
                try:
                    from . import render, looks
                    lk = looks.pick(spec['id'], []); tl0 = render.timeline(lk['bpm'], spec['hook'], spec.get('beats') or len(spec.get('items', [])))
                    make.overflow_check(render.Video(spec, lk, tl0))
                    if spec.get('template') == 'scene':
                        from . import richness
                        rm = richness.measure(spec, lk, tl0); rs = richness.score(rm); print('richness', spec['id'], rs, rm)
                        if rs < float(os.environ.get('RICHNESS_MIN', '7')): err = 'scene too sparse (richness %.1f/10, need 7+): draw more distinct shapes (path + ball, stacks, chips, icons, bars), use motion (draw, ball, loop) and fill the content area. Measured: %s' % (rs, rm)
                except SystemExit as e: err = 'render check: %s (shorten or move text so every beat stays inside the margins)' % e
                except Exception as e: err = 'render failed: %s: %s' % (type(e).__name__, str(e)[:150])
            if not err and spec.get('template') == 'scene' and os.environ.get('REVIEW', '1') == '1':
                from . import review
                ok, score, issues = review.review(router, spec, min_score=0, avoid=(MODELS[attempt % len(MODELS)] if (MODELS_ENV or not CHAIN_MODE) else None))
                print('visual review', spec['id'], 'score', score, issues)
                if score is None: err = 'visual review unavailable (not accepting an unreviewed video)'; print('attempt', attempt + 1, 'rejected:', err); continue
                if score is not None and score > best[0]: best = (score, spec)
                if score is not None and score < TARGET and attempt < int(os.environ.get('DRAFT_ATTEMPTS', '10')) - 1:
                    err = 'visual review score %s/10 (need %d+): %s' % (score, TARGET, '; '.join(issues))
                elif best[1] is not None and best[0] >= FLOOR: spec = best[1]; print('accepting best candidate, score', best[0])
                elif score is not None: err = 'best visual review score %s below floor %d' % (best[0], FLOOR)
            if not err: q.append(spec); json.dump(q, open(ROOT + '/topics/queue.json', 'w'), indent=1); print('drafted + verified', spec['id'], spec['template'], 'by', MODELS[attempt % len(MODELS)][1]); return 0
            print('attempt', attempt + 1, MODELS[attempt % len(MODELS)][1], 'rejected:', err[:300])
        if best[1] is not None and best[0] >= FLOOR:
            q.append(best[1]); json.dump(q, open(ROOT + '/topics/queue.json', 'w'), indent=1); print('drafted + verified (best candidate, score %d)' % best[0], best[1]['id'], best[1]['template']); return 0
    finally: router.close()
    return 2
if __name__ == '__main__': sys.exit(main())
