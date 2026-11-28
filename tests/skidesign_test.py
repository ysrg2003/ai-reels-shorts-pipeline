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
S = ['Clean data helps create highly accurate machine learning models in practice.']
def t2(name, d, expect):
    global ok; e = skidesign.check_text(d, S); assert bool(e) == expect, (name, e); ok += 1; print('ok', name, '|', e[:1])
t2('live-run cut "for machine"', D(texts=[dict(t='Clean data helps create accurate machine', quote_id=0), dict(t='Remove incorrect and incomplete fields', quote_id=0), dict(t='Help with accurate models', quote_id=0)]), True)
t2('finished phrase ok', D(texts=[dict(t='Clean data builds accurate machine learning', quote_id=0), dict(t='Remove incorrect fields', quote_id=0), dict(t='Help with accurate models', quote_id=0)]), False)
print(ok, 'tests passed')
