"""Calibrate vision reviewers: approved-style examples should score high, a deliberately weak scene low. Prints one line per (model, scene)."""
import json, os, sys, time
from . import review
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CANDS = [('google_gemini', 'gemini-2.5-flash'), ('google_gemini', 'gemini-3.5-flash'), ('google_gemini', 'gemini-3.6-flash')]
_OLD = [('google_gemini', 'gemini-3.6-flash'), ('google_gemini', 'gemini-3.5-flash'), ('google_gemini', 'gemini-2.5-flash'), ('openrouter', 'google/gemma-4-31b-it:free'),
         ('openrouter', 'nvidia/nemotron-nano-12b-v2-vl:free'), ('openrouter', 'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free'), ('openrouter', 'openrouter/free'),
         ('nvidia', 'nvidia/nemotron-nano-12b-v2-vl'), ('nvidia', 'nvidia/nemotron-3-nano-omni-30b-a3b-reasoning'), ('nvidia', 'nvidia/llama-3.1-nemotron-nano-vl-8b-v1')]
def main():
    from ai_router import AIRouter
    router = AIRouter(config_dir=os.environ.get('AI_ROUTER_CONFIG_DIR', 'ai-provider-router/config'), state_db='/tmp/probe.db')
    ex = json.load(open(ROOT + '/topics/scene_examples.json'))
    bad = dict(ex[1]); bad['id'] = 'ex-bad'; bad['scene'] = {'elements': [
        {'type': 'text', 't': 'Tokens are pieces', 'x': 180, 'y': 190, 'size': 12, 'color': 'sub', 'beat': 0, 'anim': 'fade'},
        {'type': 'text', 't': 'Models read them', 'x': 180, 'y': 215, 'size': 12, 'color': 'sub', 'beat': 1, 'anim': 'fade'},
        {'type': 'rect', 'x': 40, 'y': 240, 'w': 280, 'h': 40, 'r': 8, 'fill': 'panel', 'beat': 2, 'anim': 'fade'},
        {'type': 'text', 't': 'Counted for pricing', 'x': 180, 'y': 260, 'size': 11, 'color': 'sub', 'beat': 3, 'anim': 'fade'}]}
    scenes = [ex[0], ex[1], ex[3], ex[4], bad]
    sheets = [(s, review.sheet(s)[0]) for s in scenes]
    for pv, mdl in CANDS:
        row = []
        for s, data in sheets:
            t = time.time()
            try:
                sc, j = review.ask_check(router, s, data, pv, mdl); row.append('%s=%s(%.0fs)%s' % (s['id'], sc, time.time() - t, json.dumps(j, separators=(',', ':'))))
            except Exception as e: row.append('%s=ERR(%s)' % (s['id'], str(e)[:300].replace('\n', ' ')))
            time.sleep(8); 
        print('REVIEWER', pv, mdl, ' '.join(row), flush=True)
    router.close()
    import sqlite3
    try:
        for r in sqlite3.connect('/tmp/probe.db').execute("select provider, model, key_id, status, error_class, status_code, substr(error_message,1,240), count(*) from provider_calls group by 1,2,3,4,5,6,7 order by 1,2,3"):
            print('KEYSTAT', r, flush=True)
    except Exception as e: print('KEYSTAT unavailable', e)
main()
