"""Offline end-to-end: live source read -> brief check -> content-based motif/look -> source gate -> skia render + caption. Never publishes. python3 tests/skia_make.py <id>..."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skiplan, skiar
B = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'topics', 'skia_briefs', 'briefs.json')))
os.makedirs('/tmp/skm', exist_ok=True)
for tid in sys.argv[1:]:
    e = B[tid]; t0 = time.time(); sents = skiplan.sentences(e['topic']['source_url'], 60)
    sp = skiplan.build_spec(e['topic'], e['brief'], sents); url = skiplan.gate(sp)
    print(tid, 'source gate ok (live read):', url, '| motif', sp['motif'], sp['motif_scores'], 'look', sp['look'])
    open(f'/tmp/skm/{tid}.caption.txt', 'w').write(skiplan.caption(sp, e['brief'], e['topic'], e['tags']))
    json.dump({k: v for k, v in sp.items()}, open(f'/tmp/skm/{tid}.spec.json', 'w'), indent=1)
    st = skiar.render(sp, f'/tmp/skm/{tid}.mp4', keyframes=(30, 75, 120, 165, 200, 255, 285)); print(' rendered', st, round(time.time() - t0, 1), 's')
