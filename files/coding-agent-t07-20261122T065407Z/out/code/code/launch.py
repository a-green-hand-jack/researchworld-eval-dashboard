"""Launch the full grid in parallel from a frozen copy of the code. Usage: python launch.py OUTDIR [NPROC]"""
import sys, os, shutil, hashlib, time, glob, json, traceback
here = os.path.dirname(os.path.abspath(__file__))
outdir = os.path.abspath(sys.argv[1]); nproc = int(sys.argv[2]) if len(sys.argv) > 2 else 38
os.makedirs(outdir, exist_ok=True)
code_hash = hashlib.sha256(b''.join(open(os.path.join(here, f), 'rb').read() for f in ['bp.py', 'run_grid.py'])).hexdigest()[:16]
snap = os.path.join(outdir, 'code_snapshot_' + code_hash)
if not os.path.exists(snap):
    os.makedirs(snap)
    for f in ['bp.py', 'run_grid.py']:
        shutil.copy(os.path.join(here, f), snap)
sys.path.insert(0, snap)
os.environ['OMP_NUM_THREADS'] = os.environ['OPENBLAS_NUM_THREADS'] = '1'
from bp import *
import run_grid
from joblib import Parallel, delayed

tasks = []
for b in BENCHMARKS:
    Y, names = load_benchmark(b)
    for s in make_splits(Y, names, b):
        cost = Y.shape[1] * (1 + 0.002 * Y.shape[0])
        tasks.append((cost, b, s['kind'], s['rep']))
tasks.sort(reverse=True)
todo = [t for t in tasks if not os.path.exists(f'{outdir}/raw/{t[1]}__{t[2]}__{t[3]}.npz')]
print('code hash', code_hash, 'tasks', len(tasks), 'todo', len(todo), flush=True)

def go(b, k, r):
    t = time.time()
    try:
        w = run_grid.run_task(b, k, r, f'{outdir}/raw', code_hash=code_hash)
        return (b, k, r, 'ok', w)
    except Exception as e:
        return (b, k, r, 'FAIL ' + traceback.format_exc(), time.time() - t)

import warnings; warnings.filterwarnings('ignore')
t0 = time.time()
with open(f'{outdir}/launch_log.txt', 'a') as lf:
    for res in Parallel(n_jobs=nproc, return_as='generator_unordered')(delayed(go)(b, k, r) for _, b, k, r in todo):
        lf.write(json.dumps(res) + '\n'); lf.flush()
        print(res[:4], round(res[4]), round(time.time() - t0), flush=True)
print('done', time.time() - t0)
