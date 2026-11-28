"""Produce one video: python -m pipeline.make [topic_id]   (default: next unproduced topic in topics/queue.json)"""
import json, os, subprocess, sys, time
from . import audio, render, sourcecheck, looks
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
OUT = os.path.join(ROOT, 'out'); MANI = os.path.join(ROOT, 'manifest.json')
def load(p, d):
    return json.load(open(p)) if os.path.exists(p) else d
def ICONSET(): return set(render.lucide_names()) | set(render.ICONS)
KINDS = ('steps', 'cards', 'flow', 'loop', 'bars', 'chips', 'compare', 'bubbles', 'bignum', 'curve', 'scene')
LIM = dict(title=32, subtitle=52, closing=80, head=30, detail=90)
def lint(s):
    for k in ('title', 'subtitle', 'closing'): assert len(s[k]) <= LIM[k], '%s too long (max %d): %r' % (k, LIM[k], s[k])
    for l in s['hook']: assert 3 <= len(l) <= 28, 'hook line length 3-28: %r' % l
    for it in s['items']:
        assert len(it['head']) <= LIM['head'], 'head too long: ' + it['head']
        for key in ('detail', 'left', 'right'):
            if key in it: assert len(it[key]) <= LIM['detail'], key + ' too long'
        if s['template'] == 'bars': float(it['value'])
        if s['template'] == 'compare': assert 'left' in it and 'right' in it
    if s['template'] == 'compare': assert len(s.get('columns', [])) == 2
def look_font(s): return 'outfit'
def validate(s):
    for k in ('id', 'hook', 'title', 'subtitle', 'template', 'closing', 'source_name', 'source_url', 'must_contain', 'yt_title', 'description', 'hashtags'):
        if k not in s: raise AssertionError('spec %s missing %s' % (s.get('id'), k))
    if s.get('template') != 'scene' and 'items' not in s: raise AssertionError('spec %s missing items' % s.get('id'))
    assert s['template'] in KINDS, 'template must be one of %s' % (KINDS,)
    if s['template'] == 'scene':
        from . import scene
        s.setdefault('items', []); assert s.get('beats') in (3, 4), 'scene needs beats: 3 or 4'
        scene.validate(s.get('scene'), look_font(s), s['beats'])
    else: assert 3 <= len(s['items']) <= 4, 'items must be 3 or 4, got %d' % len(s['items'])
    assert len(s['hook']) == 2, 'hook must be a list of exactly 2 strings'
    if s.get('icon'): assert s['icon'] in ICONSET(), 'icon'
    for it in s['items']:
        if it.get('icon'): assert it['icon'] in ICONSET(), 'item icon'
    lint(s)
    assert s['source_url'].startswith('https://') and len(s['hashtags']) == 3
def overflow_check(v):
    """Render-gate: the final frame must leave the side margins and safe zones empty (no text off the canvas)."""
    import numpy as np
    S = render.S; bg = np.asarray(v.bg(), dtype=np.int16)
    for t in [v.tl['dur'] - .05] + ([x + .9 for x in v.tl['items'][:-1]] if v.s['template'] == 'scene' else []):
        im = np.asarray(v.frame(t).convert('RGB'), dtype=np.int16)
        diff = np.abs(im - bg).sum(2) > 40
        margin = np.concatenate([diff[:, :10 * S].ravel(), diff[:, -10 * S:].ravel()])
        if margin.any(): raise SystemExit('RENDER CHECK FAILED: content in side margin (text overflow) for ' + v.s['id'])
    t = v.tl['dur'] - .05; diff = np.abs(np.asarray(v.frame(t).convert('RGB'), dtype=np.int16) - bg).sum(2) > 40
    body = diff[150 * S:600 * S].sum()
    if body < 2000 * S: raise SystemExit('RENDER CHECK FAILED: body nearly empty for ' + v.s['id'])
    if v.s['template'] == 'scene':
        # composition: no empty horizontal band in the content area at the final frame (central columns only, so box outlines do not count)
        BAND, THR = 100, 120
        for y0 in range(165, 525 - BAND, 15):
            if diff[y0 * S:(y0 + BAND) * S, 60 * S:300 * S].sum() < THR * S:
                raise SystemExit('RENDER CHECK FAILED: empty band y%d-%d at the final frame (unbalanced composition: spread or enlarge the diagram) for %s' % (y0, y0 + BAND, v.s['id']))
def main():
    queue = load(os.path.join(ROOT, 'topics', 'queue.json'), []); mani = load(MANI, [])
    FAILED = os.path.join(ROOT, 'topics', 'failed.json'); failed = load(FAILED, [])
    done = {m['id'] for m in mani} | set(failed)
    want = sys.argv[1] if len(sys.argv) > 1 else None
    spec = next((q for q in queue if (q['id'] == want if want else q['id'] not in done)), None)
    if not spec: print('queue empty: add topics (topics/queue.json)'); return 3
    validate(spec)
    errs = sourcecheck.check(spec)
    if errs: print('SOURCE CHECK FAILED', spec['id']); [print(' -', e) for e in errs]; return 2
    print('source check ok:', spec['source_url'])
    look = looks.pick(spec['id'], [m['look'] for m in mani])
    if spec['template'] == 'scene':
        from . import scene; scene.validate(spec['scene'], look['font'], spec['beats'])
    tl = render.timeline(look['bpm'], spec['hook'], spec.get('beats') or len(spec['items']))
    os.makedirs(OUT, exist_ok=True); wav = '%s/%s.wav' % (OUT, spec['id']); mp4 = '%s/%s.mp4' % (OUT, spec['id'])
    stats = audio.build(tl, look['groove'], look['pitch'], wav)
    v = render.Video(spec, look, tl)
    try: overflow_check(v)
    except SystemExit as e:
        failed.append(spec['id']); json.dump(failed, open(FAILED, 'w')); print(e, '-> quarantined, the next topic is produced instead'); return 4
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (render.CW, render.CH), '-r', str(render.FPS), '-i', '-',
           '-i', wav, '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', mp4]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fr in render.frames(v): p.stdin.write(fr.tobytes())
    p.stdin.close(); assert p.wait() == 0
    os.remove(wav)
    entry = dict(id=spec['id'], file='out/%s.mp4' % spec['id'], duration_s=tl['dur'], yt_title=spec['yt_title'],
                 description=spec['description'] + '\nSource: %s %s\n%s' % (spec['source_name'], spec['source_url'], ' '.join(spec['hashtags'])),
                 look=dict(palette=look['palette'], bg=look['bg'], font=look['font'], groove=look['groove'], pitch=look['pitch'], bpm=look['bpm']),
                 audio=stats, source_url=spec['source_url'], fact_check='source phrases and figures verified live ' + time.strftime('%Y-%m-%d'), status='stored, NOT published')
    mani.append(entry); json.dump(mani, open(MANI, 'w'), indent=1); print(json.dumps(entry, indent=1)); return 0
if __name__ == '__main__': sys.exit(main())
