"""Draft new topic specs with the user's ai-provider-router (free-tier providers via secrets). UNTESTED without provider keys.
The model only proposes; the source gate (sourcecheck) decides. A quote the model invents will not be on the page, so the spec is rejected."""
import json, os, sys
from . import sourcecheck
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
ALLOWED = ('https://aws.amazon.com/what-is/', 'https://developers.google.com/machine-learning/', 'https://help.openai.com/', 'https://www.ibm.com/think/topics/', 'https://cloud.google.com/discover/what-is', 'https://learn.microsoft.com/')
SYSTEM = """You write specs for 10-second English explainer Shorts about AI, for a USA/English/Europe audience.
Return ONE JSON object with keys: id (kebab-case), hook (exactly 2 short lines, a question or hook, <=14 chars each line is NOT required but keep short), title (<=24 chars), subtitle (<=30 chars), template (steps|cards|flow), items (3 or 4 objects with head <=22 chars and detail <=70 chars), closing (<=44 chars), source_name, source_url, must_contain (2-4 EXACT verbatim sentences or phrases copied from the source page that support every claim), yt_title, description (<=300 chars, plain, no links), hashtags (exactly 3, first #AI, last #Shorts).
Rules: every claim must be supported by a must_contain quote; no figures unless they appear in a quote; never give medical/financial advice; do not mention products as better or worse. source_url must start with one of the allowed prefixes."""
def main():
    from ai_router import AIRouter, AllProvidersFailed
    q = json.load(open(ROOT + '/topics/queue.json')); mp = ROOT + '/manifest.json'
    mani = json.load(open(mp)) if os.path.exists(mp) else []
    have = [x['id'] for x in q] + [x['id'] for x in mani]
    ideas = json.load(open(ROOT + '/topics/ideas.json'))
    todo = [i for i in ideas if i['id'] not in have]
    if not todo: print('no ideas left: extend topics/ideas.json'); return 3
    idea = todo[0]
    router = AIRouter(config_dir=os.environ.get('AI_ROUTER_CONFIG_DIR', 'ai-provider-router/config'), state_db=os.environ.get('AI_ROUTER_STATE_DB', '/tmp/ai_router.db'))
    try:
        for attempt in range(3):
            user = 'Topic: %s\nPreferred source page: %s\nAllowed source prefixes: %s\nAlready used ids: %s\n%s' % (
                idea['topic'], idea['source_url'], ', '.join(ALLOWED), ', '.join(have), ('Previous attempt failed: ' + err) if attempt else '')
            try: spec = router.complete_json(chain=os.environ.get('AI_ROUTER_CHAIN', 'creative'), operation='reels_topic_spec', system_prompt=SYSTEM, user_prompt=user)
            except AllProvidersFailed as e: print('router failed:', e); return 4
            spec['id'] = idea['id']
            try:
                assert spec['source_url'].startswith(ALLOWED), 'source not on allowlist'
                err = '; '.join(sourcecheck.check(spec))
            except Exception as e: err = str(e)
            if not err: q.append(spec); json.dump(q, open(ROOT + '/topics/queue.json', 'w'), indent=1); print('drafted + verified', spec['id']); return 0
            print('attempt', attempt + 1, 'rejected:', err[:300])
    finally: router.close()
    return 2
if __name__ == '__main__': sys.exit(main())
