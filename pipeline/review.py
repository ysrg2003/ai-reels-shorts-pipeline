"""Visual review: render sample frames of a scene video and have a vision model (via ai-provider-router) score them.
Geometric gates catch overlap and overflow; this catches 'legal but ugly or meaningless'. A failed review is fed back to the drafter."""
import base64, io, json, re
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
    ts = [tl['items'][1] + .9, tl['items'][-2] + .9, tl['dur'] - .05]
    ims = [v.frame(t).resize((270, 480)) for t in ts]
    out = Image.new('RGB', (len(ims) * 276, 486), 'white')
    for i, im in enumerate(ims): out.paste(im, (3 + i * 276, 3))
    b = io.BytesIO(); out.save(b, 'PNG'); return base64.b64encode(b.getvalue()).decode(), out

def review(router, spec, min_score=7):
    """Returns (ok, score, issues). If the review cannot run it returns (False, None, ...): a video is never accepted unreviewed."""
    try:
        data, im = sheet(spec); import os; os.makedirs('out', exist_ok=True); im.save('out/review-%s.png' % spec['id'])
        r = None; errs = []
        for mdl in ('gemini-3.5-flash', 'gemini-2.5-flash', 'gemini-3.6-flash', 'gemini-2.5-flash-lite'):
            try:
                r = router.complete_auto(user_prompt=PROMPT % (spec.get('title') or spec.get('hook'), spec.get('topic') or spec.get('subtitle') or ''), output_type='text', operation='reels_visual_review',
                                         image_data=data, image_mime_type='image/png', provider='google_gemini', model=mdl)
                break
            except Exception as e: errs.append('%s: %s' % (mdl, str(e)[:260].replace('\n', ' ')))
        if r is None: raise RuntimeError(' | '.join(errs))
        txt = next((r[k] for k in ('text', 'content', 'output', 'response', 'result') if isinstance(r.get(k), str) and r.get(k)), '') or json.dumps(r, default=str)
        if not re.search(r'\{.*"score".*\}', txt, re.S): print('review raw keys:', list(r)[:8], txt[:300])
        txt = txt.replace('\\"', '"').replace('\\n', ' ')
        j = json.loads(re.search(r'\{[^{}]*"score"[^{}]*(?:\[[^\]]*\])?[^{}]*\}', txt, re.S).group(0))
        score = int(j['score']); issues = [str(x)[:160] for x in j.get('issues', [])][:3]
        return score >= min_score, score, issues
    except Exception as e:
        print('visual review unavailable:', type(e).__name__, str(e)[:900]); return False, None, ['review unavailable']
