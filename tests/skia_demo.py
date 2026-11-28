import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import skiar
SP = [
 dict(id='demo-filter', look='ocean', motif='funnel', mp=dict(n=18, keep=5), title='Data Filtering', subtitle='Keeping only what matters', cards=[dict(t='Raw data arrives in bulk', icon='database'), dict(t='A filter drops the noise', icon='filter'), dict(t='Only the clean signal remains', icon='chart-line')], closing='Filtering keeps the useful signal.', source='Source: AWS, What is data filtering (demo text)', groove='B', pitch='mid'),
 dict(id='demo-curve', look='ember', motif='curve', mp={}, title='How Models Learn', subtitle='Error falls with every pass', cards=[dict(t='Start with a rough guess', icon='brain'), dict(t='Each pass reduces the error', icon='trending-down'), dict(t='Training stops when it levels out', icon='target')], closing='Learning is error shrinking over time.', source='Source: demo text, not a real credit', groove='C', pitch='low'),
 dict(id='demo-layers', look='jade', motif='layers', mp=dict(hi=2), title='Neural Network Layers', subtitle='Each layer refines the signal', cards=[dict(t='Input data enters the network', icon='database'), dict(t='Hidden layers find patterns', icon='stack-2'), dict(t='The output is a prediction', icon='target')], closing='Depth turns raw data into a prediction.', source='Source: demo text, not a real credit', groove='A', pitch='high'),
]
os.makedirs('/tmp/skd', exist_ok=True)
for sp in SP[int(sys.argv[1]) if len(sys.argv) > 1 else 0:][:int(sys.argv[2]) if len(sys.argv) > 2 else 3]:
    t0 = time.time(); st = skiar.render(sp, f"/tmp/skd/{sp['id']}.mp4", keyframes=(30, 75, 120, 165, 200, 255, 285)); print(sp['id'], st, round(time.time() - t0, 1), 's')
