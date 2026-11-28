"""Visual review: render sample frames of a scene video and have a vision model (via ai-provider-router) score them.
Geometric gates catch overlap and overflow; this catches 'legal but ugly or meaningless'. A failed review is fed back to the drafter."""
import base64, io, json, os, re
from PIL import Image
from . import render, looks

PROMPT = """You are a strict art director reviewing frame samples (left to right, in time order) of a 10-second vertical explainer Short titled %r about: %s.
Rate ONLY the diagram in the middle. The title, subtitle, watermark, source line and closing caption are fixed by the system: never comment on them or on safe zones.
Calibration (be harsh, most videos are 5-7): 5 = plain boxes and text, something faint, empty or unclear. 7 = clean and readable but sparse or generic. 8 = clear focal diagram that explains the idea, balanced, good use of the space. 9 = 8 plus secondary detail that carries meaning (a path with a moving ball, token chips, stacked documents, a drawn curve), visible build-up across the frames and nothing faint or decorative. 10 = polished like a motion-design reel: strong focal object, layered detail, clear reading order, every element earns its place.
Penalise: large empty areas, faint or low-contrast elements, text touching a shape edge, icons that name nothing, identical-looking boxes with arrows only, nothing that moves or builds.
Return ONE JSON object only: {"score": <int>, "issues": ["short concrete fix naming the element and the change", ...]} with at most 3 issues."""

def sheet(spec, look_used=None):
    look = look_used or looks.pick(spec['id'], [])
    tl = render.timeline(look['bpm'], spec['hook'], spec['beats']); v = render.Video(spec, look, tl)
    ts = [x + .9 for x in tl['items'][:-1]][:4] + [tl['dur'] - .05]
    ims = [v.frame(t).resize((216, 384)) for t in ts]
    out = Image.new('RGB', (len(ims) * 222, 390), 'white')
    for i, im in enumerate(ims): out.paste(im, (3 + i * 222, 3))
    b = io.BytesIO(); out.save(b, 'PNG'); return base64.b64encode(b.getvalue()).decode(), out

REVIEWERS = [('google_gemini', 'gemini-3.6-flash'), ('google_gemini', 'gemini-3.5-flash'), ('google_gemini', 'gemini-2.5-flash'), ('google_gemini', 'gemini-3.5-flash-lite'), ('google_gemini', 'gemini-2.5-flash-lite')]  # only the Gemini adapter sends images; key failover happens inside the router
if os.environ.get('REVIEW_MODELS'): REVIEWERS = [tuple(x) for x in json.loads(os.environ['REVIEW_MODELS'])]
def ask(router, spec, data, pv, mdl):
    r = router.complete_auto(user_prompt=PROMPT % (spec.get('title') or spec.get('hook'), spec.get('topic') or spec.get('subtitle') or ''), output_type='text', operation='reels_visual_review',
                             image_data=data, image_mime_type='image/png', provider=pv, model=mdl)
    txt = next((r[k] for k in ('text', 'content', 'output', 'response', 'result') if isinstance(r.get(k), str) and r.get(k)), '') or json.dumps(r, default=str)
    txt = txt.replace('\\"', '"').replace('\\n', ' ')
    j = json.loads(re.search(r'\{[^{}]*"score"[^{}]*(?:\[[^\]]*\])?[^{}]*\}', txt, re.S).group(0))
    return int(j['score']), [str(x)[:160] for x in j.get('issues', [])][:3]

CHECK = '''You inspect frame samples (left to right, in time order) of a vertical explainer Short about: %s. Ignore the fixed title, subtitle, watermark, source line and closing caption: only the diagram in the middle counts.
Answer ONLY with one JSON object, counting what you literally see:
{"elements": <number of distinct visual objects in the final frame: boxes, icons, chips, curves, balls, bars, stacks, arrows, not counting text lines>,
 "overlaps": <number of places where text touches or crosses a shape edge or another object>,
 "faint": <number of elements that are hard to see (low contrast, tiny, dim)>,
 "empty_area_pct": <percent of the middle content area that is empty background in the final frame, 0-100>,
 "builds_up": <true if frames 1..n show new objects appearing step by step, else false>,
 "metaphor": <true if the shapes explain the idea visually (path, flow, stack, compare) and not just boxes with text, else false>,
 "reading_order_clear": <true or false>}'''
def check_score(j):
    n = int(j.get('elements', 0)); sc = 10.0
    sc -= 1.5 * int(j.get('overlaps', 0)) + 1.0 * int(j.get('faint', 0))
    sc -= max(0, int(j.get('empty_area_pct', 0)) - 20) / 10.0
    if n < 8: sc -= (8 - n) * 0.5
    if not j.get('builds_up'): sc -= 1.5
    if not j.get('metaphor'): sc -= 2.0
    if not j.get('reading_order_clear'): sc -= 1.0
    return max(0, int(round(sc)))
def ask_check(router, spec, data, pv, mdl):
    r = router.complete_auto(user_prompt=CHECK % (spec.get('title') or spec.get('hook')), output_type='text', operation='reels_visual_check',
                             image_data=data, image_mime_type='image/png', provider=pv, model=mdl)
    txt = next((r[k] for k in ('text', 'content', 'output', 'response', 'result') if isinstance(r.get(k), str) and r.get(k)), '') or json.dumps(r, default=str)
    txt = txt.replace('\\"', '"').replace('\\n', ' ')
    j = json.loads(re.search(r'\{.*\}', txt, re.S).group(0))
    return check_score(j), j

def review(router, spec, min_score=7, avoid=None):
    """Returns (ok, score, issues). If the review cannot run it returns (False, None, ...): a video is never accepted unreviewed."""
    try:
        data, im = sheet(spec); import os; os.makedirs('out', exist_ok=True); im.save('out/review-%s.png' % spec['id'])
        errs = []; scores = []; issues = []
        for pv, mdl in REVIEWERS:
            if len(scores) >= int(os.environ.get('REVIEW_PASSES', '2')): break
            if avoid and (pv, mdl) == tuple(avoid): continue
            try: sc, iss = ask(router, spec, data, pv, mdl); scores.append(sc); issues += iss; print('reviewed by', pv, mdl, sc)
            except Exception as e: errs.append('%s: %s' % (mdl, str(e)[:200].replace('\n', ' ')))
        score = min(scores) if scores else None; issues = issues[:3]
        if score is None: raise RuntimeError(' | '.join(errs))
        return score >= min_score, score, issues
    except Exception as e:
        print('visual review unavailable:', type(e).__name__, str(e)[:900]); return False, None, ['review unavailable']
