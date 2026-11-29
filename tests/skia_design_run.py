"""Live model-designed run (needs router provider keys, i.e. inside a GitHub Actions job with secrets). python3 tests/skia_design_run.py id=url|name ..."""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ai_router import AIRouter
from pipeline import skiplan, skidesign, skiar, skiscript
out = os.environ.get('OUT', 'skia-out'); os.makedirs(out, exist_ok=True)
router = AIRouter(config_dir=os.environ.get('AI_ROUTER_CONFIG_DIR', 'ai-provider-router/config'), state_db='/tmp/ai_router.db')
report = []; recent_m = []; recent_c = []; recent_a = []
try:
    for arg in sys.argv[1:]:
        tid, rest = arg.split('=', 1); url, name = rest.split('|', 1); name = name.replace('_', ' ')
        topic = dict(id=tid, topic=name, source_name=name, source_url=url); t0 = time.time()
        sents = skiplan.sentences(url, 60)
        if os.environ.get('MODE', 'script') == 'script': d = skiscript.design2(router, topic, sents, recent_c, recent_a)
        else: d = skidesign.design(router, topic, sents, recent_m, recent_c, recent_audio=recent_a)
        if not d: report.append(dict(id=tid, ok=False, why='no valid design')); continue
        sp = skiscript.build2(topic, d, sents) if d.get('motif') == 'scene' else skidesign.build(topic, d, sents); skiplan.gate(sp)
        json.dump(dict(design=d, spec={k: v for k, v in sp.items()}), open(f'{out}/{tid}.design.json', 'w'), indent=1)
        open(f'{out}/{tid}.caption.txt', 'w').write(skiplan.caption(sp, d, topic, d['hashtags']))
        st = skiar.render(sp, f'{out}/{tid}.mp4', keyframes=(60, 100, 140, 200, 285)); recent_a.append(d['sfx']); recent_m.append(d['motif']); recent_c.append(d['design']['acc'])
        report.append(dict(id=tid, ok=True, provider=d.get('provider'), model=d.get('model'), motif=d['motif'], colors=d['design'], secs=round(time.time() - t0, 1)))
finally:
    json.dump(report, open(f'{out}/report.json', 'w'), indent=1); print(json.dumps(report, indent=1)); router.close()
