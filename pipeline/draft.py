"""Draft new topic specs with the user's ai-provider-router (free-tier providers via secrets). UNTESTED without provider keys.
The model only proposes; the source gate (sourcecheck) decides. A quote the model invents will not be on the page, so the spec is rejected."""
import json, os, re, sys
from . import sourcecheck
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ALLOWED = ('https://aws.amazon.com/what-is/', 'https://developers.google.com/machine-learning/', 'https://help.openai.com/', 'https://www.ibm.com/think/topics/', 'https://cloud.google.com/discover/', 'https://learn.microsoft.com/')
# Probed live through the router (README usage, explicit provider+model): these answered a JSON task in 1-6 s.
# Avoided: google_gemini gemini-3.7-flash (hangs), gemini-3-flash (404), huggingface (needs pre-paid credits),
# several openrouter ':free' slugs (now paid-only) and nvidia models past end of life.
MODELS = [('google_gemini', 'gemini-3.5-flash'), ('google_gemini', 'gemini-2.5-flash'), ('openrouter', 'google/gemma-4-31b-it:free'), ('google_gemini', 'gemini-2.5-flash-lite'), ('openrouter', 'openrouter/free'), ('nvidia', 'nvidia/nemotron-3-ultra-550b-a55b')]
SYSTEM = """You design 10-second English explainer Shorts about AI for a USA/English/Europe audience. You choose the facts, the scene layout and the icons. Return ONE JSON object, nothing else.
Keys: id (kebab-case); hook (exactly 2 lines, 3-26 characters each: a curious question or claim, typed on screen); title (<=24 chars); subtitle (<=32); icon (optional hero icon name); template; items (3 or 4 objects; leave out when template is scene); closing (<=46); source_name; source_url; quote_ids (2-4 integers: the numbers of the SOURCE SENTENCES listed below that support every claim shown; do not write quotes yourself); yt_title; description (<=300 chars, no links); hashtags (exactly 3, first #AI, last #Shorts).

DEFAULT: design a fresh, bespoke scene for THIS topic (template "scene"). Do not reuse a generic layout: pick visual metaphors that explain the idea (a curve with a ball for iteration, chips for pieces, a stack of documents, a pipeline of icons, bars for amounts, a ring for a share).
Scene format: "template":"scene", "beats":3 or 4 (reveal steps, in time order), and "scene":{"camera":{"push":0.0-0.08}(optional slow zoom),"elements":[5-30 elements]}. "items" is not needed.
Canvas is 360 wide x 640 tall. Draw only in the content area x 14..346, y 158..528 (title is above, closing line below). Every element: "type", "beat" (0..beats-1, when it appears), optional "delay" (s), "anim" (fade|rise|slide-left|slide-right|pop|draw|type), "dur" (s), "loop" (pulse|float), "id".
Colors are names only: acc, acc_soft, txt, sub, glow, panel, base.
Types: text {t<=70 chars,x,y (center),size 7-30,w 400-800,color,maxw (wraps, 3 lines max),anchor "mm"|"lm"}; chip {t,x,y,size,fill,stroke}; rect {x,y,w,h,r,fill,stroke (top-left corner)}; circle {x,y,r,fill,stroke}; line {pts:[[x,y]...2-12],smooth(true = curve),sw,color,dash,arrow}; use anim draw to draw it over time; icon {name,x,y,k (scale),color}; stack {x,y,w,h,n 2-5} (stack of documents); bar {x,y,w,h,value 0-1,anim draw}; ring {x,y,r,value 0-1}; ball {pts (a path), at:[beat numbers, 2-5], r}: a ball that moves along the path, one stage per listed beat; sparks {x,y,n,spread}.
Text boxes must not overlap each other and must stay inside the content area (checked; overlapping or out-of-area text is rejected with the element number). Keep text short, plain, and backed by the source sentences. Spread elements over at least 3 beats. Include at least one non-text shape.
Composition rules: the title and subtitle occupy y<158, so nothing may start above y156; elements must span from y<=260 to y>=430; a text label never sits inside a box edge or under another shape's outline; one clear focal diagram per video using most of the content area (no empty bottom half, no cramped corner); a visible reading order over the beats (left to right or top to bottom); every shape means something (a path the ball follows, chips for real pieces, an arrow for a real flow); at most 4 text blocks of 3-7 words each; size 11-13 for labels, up to 18 for one key phrase; icons only where they name a real thing; vary the layout from previous videos (vertical flow, horizontal flow, curve, grid, radial, before/after).
Three valid example scenes (study the style, do not copy): [{"hook":["Why retrain?","It learns by trial."],"title":"Gradient descent","subtitle":"Small steps downhill","beats":4,"scene":{"camera":{"push":0.04},"elements":[{"type":"line","pts":[[40,200],[90,330],[150,430],[210,470],[270,440],[320,360]],"smooth":true,"sw":4,"color":"acc_soft","beat":0,"anim":"draw","dur":0.9},{"type":"ball","pts":[[60,230],[100,340],[160,430],[210,468]],"smooth":true,"at":[0,1,2,3],"r":9,"beat":0},{"type":"text","t":"Start: high error","x":120,"y":200,"size":11,"color":"sub","beat":0,"anim":"rise"},{"type":"text","t":"Step by step","x":250,"y":250,"size":12,"w":700,"color":"txt","beat":1,"anim":"rise"},{"type":"chip","t":"Lower loss each step","x":250,"y":295,"beat":2,"anim":"pop"},{"type":"text","t":"Minimum reached","x":210,"y":500,"size":12,"w":700,"color":"acc","beat":3,"anim":"pop"},{"type":"sparks","x":210,"y":468,"n":8,"spread":36,"beat":3}]},"closing":"Training repeats small corrections."},{"hook":["How does AI read?","It splits text."],"title":"Tokens","subtitle":"Text becomes pieces","beats":4,"scene":{"elements":[{"type":"chip","t":"Un","x":90,"y":220,"beat":0,"anim":"pop"},{"type":"chip","t":"believ","x":170,"y":220,"beat":0,"anim":"pop","delay":0.12},{"type":"chip","t":"able","x":258,"y":220,"beat":0,"anim":"pop","delay":0.24},{"type":"text","t":"One word, three tokens","x":180,"y":262,"size":12,"color":"sub","beat":1,"anim":"rise"},{"type":"line","pts":[[180,285],[180,330]],"sw":3,"color":"acc","beat":1,"anim":"draw","arrow":true},{"type":"rect","x":50,"y":340,"w":260,"h":70,"r":14,"fill":"panel","stroke":"acc","beat":2,"anim":"rise"},{"type":"icon","name":"cpu","x":88,"y":375,"k":1.1,"beat":2,"anim":"pop","color":"acc"},{"type":"text","t":"The model reads numbers, not words","x":212,"y":375,"size":11,"w":600,"maxw":150,"color":"txt","beat":2,"anim":"fade"},{"type":"bar","x":50,"y":450,"w":260,"h":10,"value":0.7,"beat":3,"anim":"draw","dur":0.8},{"type":"text","t":"Context window fills up","x":180,"y":482,"size":11,"color":"sub","beat":3,"anim":"rise"}]},"closing":"Tokens are how models count text."},{"hook":["Chat with files?","Retrieval finds them."],"title":"RAG","subtitle":"Find, then answer","beats":4,"scene":{"elements":[{"type":"stack","x":40,"y":190,"w":110,"h":90,"n":4,"beat":0},{"type":"text","t":"Your documents","x":95,"y":320,"size":11,"color":"sub","beat":0,"anim":"rise"},{"type":"line","pts":[[165,235],[205,235]],"sw":3,"color":"acc","beat":1,"anim":"draw","arrow":true},{"type":"circle","x":258,"y":235,"r":34,"stroke":"acc","fill":"panel","beat":1,"anim":"pop"},{"type":"icon","name":"search","x":258,"y":235,"k":1.1,"beat":1,"anim":"pop"},{"type":"text","t":"Retrieve the best match","x":258,"y":290,"size":11,"maxw":120,"color":"txt","beat":1,"anim":"fade"},{"type":"line","pts":[[258,330],[258,372]],"sw":3,"color":"acc","beat":2,"anim":"draw","arrow":true},{"type":"rect","x":60,"y":380,"w":240,"h":84,"r":14,"fill":"panel","stroke":"acc","beat":2,"anim":"rise"},{"type":"text","t":"Answer grounded in your files","x":180,"y":422,"size":12,"w":700,"maxw":200,"color":"txt","beat":3,"anim":"type"},{"type":"sparks","x":180,"y":422,"n":6,"spread":90,"beat":3}]},"closing":"Facts first, then the reply."}]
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
        spec.setdefault('source_name', idea.get('source_name') or 'Source')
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
    err = ''
    sents = sentences(idea['source_url'])
    listing = '\n'.join('%d. %s' % (i, x) for i, x in enumerate(sents))
    try:
        for attempt in range(int(os.environ.get('DRAFT_ATTEMPTS', '8'))):
            user = 'SOURCE SENTENCES (pick quote_ids from these, and only state facts they support):\n' + listing + '\nTopic: %s\nPreferred source page: %s\nAllowed source prefixes: %s\nAlready used ids: %s\nRecently used templates (prefer a different one): %s\n%s' % (
                idea['topic'], idea['source_url'], ', '.join(ALLOWED), ', '.join(have), ', '.join(used_t), ('Previous attempt was rejected: ' + err) if err else '')
            try:
                pv, mdl = MODELS[attempt % len(MODELS)]
                spec = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'default'), provider=pv, model=mdl, operation='reels_topic_spec',
                                            system_prompt=SYSTEM.replace('{ICONS}', icons()).replace('{EXAMPLE}', EXAMPLE), user_prompt=user)
            except AllProvidersFailed as e: print('router failed:', str(e)[:200]); err = 'provider error'; continue
            spec['id'] = idea['id']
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
                except SystemExit as e: err = 'render check: %s (shorten or move text so every beat stays inside the margins)' % e
                except Exception as e: err = 'render failed: %s: %s' % (type(e).__name__, str(e)[:150])
            if not err and spec.get('template') == 'scene' and os.environ.get('REVIEW', '1') == '1':
                from . import review
                ok, score, issues = review.review(router, spec)
                print('visual review', spec['id'], 'score', score, issues)
                if not ok: err = 'visual review score %s/10: %s' % (score, '; '.join(issues))
            if not err: q.append(spec); json.dump(q, open(ROOT + '/topics/queue.json', 'w'), indent=1); print('drafted + verified', spec['id'], spec['template'], 'by', MODELS[attempt % len(MODELS)][1]); return 0
            print('attempt', attempt + 1, MODELS[attempt % len(MODELS)][1], 'rejected:', err[:300])
    finally: router.close()
    return 2
if __name__ == '__main__': sys.exit(main())
