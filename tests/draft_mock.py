import sys, os, json, types
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import draft, sourcecheck
sents = ["Supervised learning uses labeled data to train models to predict outcomes.", "A model maps inputs to outputs by learning from labeled examples.", "After training it can predict outputs for unknown inputs.", "Accuracy improves as the model gets feedback on its errors."]
draft.sentences = lambda url, n=60: sents
calls = []
class R:
    def __init__(s, **k): pass
    def close(s): pass
    def complete_json(s, **k):
        calls.append(k['operation'])
        if k['operation'] == 'reels_brief': return {"quote_ids": [0, 1, 2], "layout": "vertical-flow", "beats": 3, "texts": [{"t": "Uses labeled data", "quote_id": 0, "beat": 0}, {"t": "Maps inputs to outputs", "quote_id": 1, "beat": 1}, {"t": "Predicts unknown inputs", "quote_id": 2, "beat": 2}], "icons": ["brain"], "hook": ["How do models learn?", "From labeled data."], "title": "Supervised learning", "subtitle": "Learning from labels", "closing": "Labeled data trains predictions.", "yt_title": "Supervised learning explained", "description": "Models learn from labeled data to predict outputs."}
        return {"card_icons": ["brain", "brain", "brain"], "card_motifs": ["bars", "dots", "nodes"], "card_fill": "panel", "card_stroke": "acc", "anim": "rise", "connector": "arrow", "loop": "pulse", "accent": "sparks", "ball": "acc", "camera": 0.03, "hero": {"elements": [{"type":"rect","x":10,"y":10,"w":90,"h":60,"fill":"panel","stroke":"acc","beat":0},{"type":"circle","x":150,"y":40,"r":20,"stroke":"acc","beat":0},{"type":"line","pts":[[100,40],[130,40]],"sw":3,"color":"acc","arrow":True,"beat":1,"anim":"draw"},{"type":"icon","name":"brain","x":200,"y":40,"k":0.8,"color":"acc","beat":2},{"type":"bar","x":20,"y":90,"w":120,"h":8,"value":0.7,"beat":2,"anim":"draw"},{"type":"sparks","x":250,"y":50,"n":6,"spread":16,"beat":2}]}}
ai_router = types.ModuleType('ai_router'); sys.modules['ai_router'] = ai_router
ai_router.AIRouter = R
class F(Exception): pass
ai_router.AllProvidersFailed = F
sourcecheck.check = lambda spec: []
os.environ['REVIEW'] = '0'
os.environ['DRAFT_ATTEMPTS'] = '2'
# isolate queue
import shutil, tempfile
qp = 'topics/queue.json'; bak = open(qp).read()
try:
    print('rc', draft.main()); print(calls); q = json.load(open(qp)); print(q[-1]['id'], q[-1]['template'], q[-1]['beats'], len(q[-1]['scene']['elements']), q[-1]['layout'])
finally: open(qp, 'w').write(bak)
