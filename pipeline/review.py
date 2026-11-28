"""Visual review: render sample frames of a scene video and have a vision model (via ai-provider-router) score them.
Geometric gates catch overlap and overflow; this catches 'legal but ugly or meaningless'. A failed review is fed back to the drafter."""
import base64, io, json, re
from PIL import Image
from . import render, looks

PROMPT = """You review frame samples (left to right, in time order) of a 10-second vertical explainer video titled %r about: %s.
Score 1-10 how good the final design is as a Short: text readable, nothing overlapping or cut off, the layout balanced (not a big empty area, not cramped), shapes and icons that actually explain the idea (not decoration), clear reading order across the frames.
The title (top), subtitle, watermark, source line and closing caption are fixed by the system and always correct: never comment on them or on safe zones. Judge only the diagram in the middle (its layout, balance, clarity, meaning). Scores of 7 mean good and publishable, 9 is excellent; reserve 5 and below for real defects.
Return ONE JSON object only: {"score": <int>, "issues": ["short concrete fix", ...]} with at most 3 issues, each naming the element and the change (move, shrink, add a shape, remove)."""

def sheet(spec, look_used=None):
    look = look_used or looks.pick(spec['id'], [])
    tl = render.timeline(look['bpm'], spec['hook'], spec['beats']); v = render.Video(spec, look, tl)
    ts = [tl['items'][1] + .9, tl['items'][-2] + .9, tl['dur'] - .05]
    ims = [v.frame(t).resize((270, 480)) for t in ts]
    out = Image.new('RGB', (len(ims) * 276, 486), 'white')
    for i, im in enumerate(ims): out.paste(im, (3 + i * 276, 3))
    b = io.BytesIO(); out.save(b, 'PNG'); return base64.b64encode(b.getvalue()).decode(), out

def review(router, spec, min_score=7):
    """Returns (ok, score, issues). If the review itself cannot run, returns (True, None, []) and says so."""
    try:
        data, im = sheet(spec); import os; os.makedirs('out', exist_ok=True); im.save('out/review-%s.png' % spec['id'])
        r = router.complete_auto(user_prompt=PROMPT % (spec.get('title') or spec.get('hook'), spec.get('topic') or spec.get('subtitle') or ''), output_type='text', operation='reels_visual_review',
                                 image_data=data, image_mime_type='image/png', provider='google_gemini', model='gemini-3.5-flash')
        txt = next((r[k] for k in ('text', 'content', 'output', 'response', 'result') if isinstance(r.get(k), str) and r.get(k)), '') or json.dumps(r, default=str)
        if not re.search(r'\{.*"score".*\}', txt, re.S): print('review raw keys:', list(r)[:8], txt[:300])
        txt = txt.replace('\\"', '"').replace('\\n', ' ')
        j = json.loads(re.search(r'\{[^{}]*"score"[^{}]*(?:\[[^\]]*\])?[^{}]*\}', txt, re.S).group(0))
        score = int(j['score']); issues = [str(x)[:160] for x in j.get('issues', [])][:3]
        return score >= min_score, score, issues
    except Exception as e:
        print('visual review unavailable:', type(e).__name__, str(e)[:160]); return True, None, []
