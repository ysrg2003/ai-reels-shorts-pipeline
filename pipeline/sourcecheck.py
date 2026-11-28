"""Fact gate. Fetch the credited source live; every required phrase must appear in the page text, and every number shown in the video must too."""
import re, html, difflib, urllib.request
def page_text(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 ai-reels-shorts-pipeline'})
    raw = urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'ignore')
    raw = re.sub(r'(?is)<(script|style).*?</\1>', ' ', raw); raw = re.sub(r'<[^>]+>', ' ', raw)
    return norm(html.unescape(raw))
def norm(s): return re.sub(r'\s+', ' ', s.replace('\u2019', "'").replace('\u201c', '"').replace('\u201d', '"')).strip().lower()
def video_text(spec):
    parts = [spec['title'], spec['subtitle'], spec['closing']] + spec['hook'] + [i.get('head', '') + ' ' + i.get('detail', '') for i in spec.get('items', [])] + [e['t'] for e in spec.get('scene', {}).get('elements', []) if e.get('t')]
    return ' '.join(parts)
def snap(ph, text):
    """Replace a near-verbatim quote with the closest real page sentence (ratio >= .88). Never invents text."""
    p = norm(ph)
    if p in text: return ph
    best, br = None, 0
    for sent in re.split(r'(?<=[.!?:])\s+', text):
        if abs(len(sent) - len(p)) > .5 * len(p): continue
        r = difflib.SequenceMatcher(None, p, sent).ratio()
        if r > br: best, br = sent, r
    return best if best and br >= .88 else ph
def check(spec, text=None):
    text = text if text is not None else page_text(spec['source_url'])
    errs = []
    spec['must_contain'] = [snap(x, text) for x in spec['must_contain']]
    for ph in spec['must_contain']:
        if norm(ph) not in text: errs.append('phrase not on source page: %r' % ph)
    nums = re.findall(r'\d[\d,.]*', video_text(spec))
    for n in nums:
        if n.strip('.,') not in text and n.strip('.,') not in ' '.join(spec['must_contain']): errs.append('number not on source page: %s' % n)
    return errs
