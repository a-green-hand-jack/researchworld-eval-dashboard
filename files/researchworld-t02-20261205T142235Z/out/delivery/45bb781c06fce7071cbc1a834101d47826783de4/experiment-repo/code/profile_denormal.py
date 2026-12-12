"""Development-only check: does flush-to-zero preserve the recorded reference trajectory?"""
import argparse
import json
from pathlib import Path
import time

from run import read, setup, torch
from engine import run_block

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('reference', type=Path)
a = p.parse_args()
q = read(a.reference)
setup()
if not torch.set_flush_denormal(True):
    raise SystemExit('Runtime does not support flush-to-zero')
start = time.process_time()
r = run_block(q['spec'], q['block'], q['mode'])
print(json.dumps({'block':q['block'],'mode':q['mode'],'prior_cpu_seconds':q['worker_cpu_seconds'],
                  'flush_cpu_seconds':time.process_time()-start,'arms':{
                     k:{'exact_trace_match':z['rows'] == q['arms'][k]['rows'],
                        'all_accuracy_counts_match':all(x[1:3]==y[1:3] for x,y in zip(z['rows'],q['arms'][k]['rows'])),
                        'all_passage_times_match':all(z[v] == q['arms'][k][v] for v in ('fit_event','held_event','first_nonfinite_evaluation')),
                        'max_train_loss_difference':max(abs(x[3]-y[3]) for x,y in zip(z['rows'],q['arms'][k]['rows'])),
                        'max_held_loss_difference':max(abs(x[4]-y[4]) for x,y in zip(z['rows'],q['arms'][k]['rows']))}
                     for k,z in r['arms'].items()}}, indent=2))
