"""Offline tests for the design validator (no model, no network except the source page for the gate test). python3 tests/skidesign_test.py"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skidesign
def D(**k):
    d = dict(texts=[dict(t='Raw data may contain errors'), dict(t='Remove duplicate and incorrect data'), dict(t='Clean data helps accurate ML models')], title='Data Cleansing', subtitle='Fix the data before training', closing='Clean data helps ML models stay accurate.', hook=['a b c', 'd e f']); d.update(k); return d
ok = 0
def t(name, d, expect_err):
    global ok; e = skidesign.check_text(d); assert bool(e) == expect_err, (name, e); ok += 1; print('ok', name, '|', e[:1])
t('hand-written good', D(), False)
# the exact weak outputs from the 2026-11-28 model run
t('raw lowercase fragment', D(texts=[dict(t='preparing raw data'), dict(t='removing incorrect data'), dict(t='accurate ml models')]), True)
t('cut fragment ends in function word', D(texts=[dict(t='Optimization algorithm in machine learning'), dict(t='Improves model accuracy over time'), dict(t='Iteratively samples the')]), True)
t('brand in title', D(title='AWS Data Cleansing'), True)
t('question title', D(title='What is a data pipeline'), True)
t('closing without full stop', D(closing='Clean data helps ML models stay accurate'), True)
t('closing repeats card 3', D(closing='Clean data helps accurate ML models.'), True)
t('same first word cards', D(texts=[dict(t='Data arrives in bulk'), dict(t='Data gets filtered out'), dict(t='Data becomes clean here')]), True)
t('subtitle repeats title', D(subtitle='data cleansing'), True)
RAW = ['Data cleansing is an essential process for preparing raw data for machine learning (ml) and business intelligence (bi) applications.',
       'Gradient descent iteratively adjusts the model parameters to reduce the loss, which improves model accuracy over time.',
       'A data pipeline extracts data from a source, makes changes, and then saves it in a specific destination.']
def m(name, text, q, expect):
    global ok; e = skidesign.mid_phrase(dict(texts=[dict(t=text, quote_id=q)]), RAW); assert bool(e) == expect, (name, e); ok += 1; print('ok', name, '|', e[:1])
m('cut mid noun phrase (original case)', 'Prepare raw data for machine', 0, True)
m('other fragment: ends after adjective', 'Adjusts the model', 1, True)
m('other fragment: ends before preposition object', 'Saves it in a specific', 2, True)
m('other fragment: ends mid-clause', 'Extracts data from a', 2, True)
m('complete, ends at comma boundary', 'Adjusts parameters to reduce the loss', 1, False)
m('complete, ends at sentence end', 'Saves it in a specific destination', 2, False)
m('complete rewrite, not a contiguous cut', 'Pipelines move data to storage', 2, False)
# model judge with a stub router (NOT a model): the parsing/retry contract only
class R:
    def __init__(s, out): s.out = out
    def complete_json(s, **k):
        if isinstance(s.out, Exception): raise s.out
        return s.out
d = dict(texts=[dict(t='Data moves in steps'), dict(t='Filters drop the'), dict(t='Clean output')])
e = skidesign.judge(R({'cards': [dict(i=1, complete=True), dict(i=2, complete=False, why='ends after article', fix='Filters drop noise'), dict(i=3, complete=True)], 'provider': 'stub'}), d, log=lambda *a: None); assert len(e) == 1 and 'card 2' in e[0]; ok += 1; print('ok judge flags card 2 |', e[0])
assert skidesign.judge(R({'cards': []}), d, log=lambda *a: None); ok += 1; print('ok judge: malformed answer is an error, not a pass')
class AllProvidersFailed(RuntimeError): pass
import types; sys.modules['ai_router'] = types.SimpleNamespace(AllProvidersFailed=AllProvidersFailed)
assert skidesign.judge(R(AllProvidersFailed('x')), d, log=lambda *a: None); ok += 1; print('ok judge: router failure is an error, not a pass')
d = dict(quote_ids=[0], texts=[dict(t='Raw data enters storage', quote_id=0)]); S = ['Alpha beta gamma.', 'Raw data enters storage fast.']
skidesign.repair_quotes(d, S); assert d['texts'][0]['quote_id'] == 1 and 1 in d['quote_ids'], d; ok += 1; print('ok repair_quotes repoints a card to the sentence that contains its words')
d = dict(quote_ids=[0], texts=[dict(t='Totally unrelated words', quote_id=0)]); skidesign.repair_quotes(d, S); assert d['texts'][0]['quote_id'] == 0; ok += 1; print('ok repair_quotes leaves unmatched cards alone (gate rejects them)')
d = dict(quote_ids=[0], texts=[dict(t='Raw data enters storage fast', quote_id=0, beat=0)] * 1, _fixes={0: 'Raw data enters storage.'})
r = skidesign.apply_fixes(dict(d), ['card 1 x is not a complete phrase (cut)'], ['Raw data enters storage fast and then leaves.'], set()); assert isinstance(r, list); ok += 1; print('ok apply_fixes returns a list', r[:1])
_c = dict(texts=[dict(t='Filters drop noise', quote_id=0)])
assert skidesign.judge(R({'cards': [dict(i=1, complete=False, why='x', fix='filters drop noise.')], 'provider': 'stub'}), _c, log=lambda *a: None) == []; ok += 1; print('ok judge: a rejection whose suggestion equals the card is ignored')
_dd = dict(motif='curve', mp={}, design=dict(acc='#ff6ad5', acc2='#6a5cff', bg='#10061a'), sfx=dict(mood='warm and soft', texture='soft', scale='minor_pent', root_st=-5, bright=4000, space=.3, density=.6, punch=.8), hashtags=['#AI', '#ML', '#Tech'])
assert not [x for x in skidesign.check_design(dict(_dd, minis=['bars', 'ring', 'dots'])) if 'minis' in x]; assert [x for x in skidesign.check_design(dict(_dd, minis=['bars'] * 3)) if 'minis' in x]; assert [x for x in skidesign.check_design(dict(_dd)) if 'minis' in x]; ok += 1; print('ok minis validated')
assert not [x for x in skidesign.check_design(dict(_dd, motif='flow', mp=dict(n=4, loop=True), minis=['bars', 'ring', 'dots'])) if 'flow' in x]; assert [x for x in skidesign.check_design(dict(_dd, motif='flow', mp=dict(n=9, loop=True), minis=['bars', 'ring', 'dots'])) if 'flow' in x]; ok += 1; print('ok flow motif params validated')
assert not [x for x in skidesign.check_design(dict(_dd, motif='compare', mp=dict(before=30, after=85), minis=['bars', 'ring', 'dots'])) if 'compare' in x]; assert [x for x in skidesign.check_design(dict(_dd, motif='compare', mp=dict(before=70, after=85), minis=['bars', 'ring', 'dots'])) if 'compare' in x]; ok += 1; print('ok compare motif params validated')
print(ok, 'tests passed')
