"""Copeland cost-to-first, exact.  python3 code/scripts/12_copeland.py BOARD OUTDIR CHUNK NCHUNK UNITS(comma) [A:B]
A:B restricts the chunk to its targets A..B-1 (positions in targets[CHUNK::NCHUNK]; used to split the tail of a long chunk over more cores); the output file then carries the suffix _A-B."""
import sys, os, time, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights; from rankrules import *; from targets import oll_targets
board, out, ci, nc, units = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(',')
os.makedirs(out, exist_ok=True)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
targets = oll_targets(B.n) if board == 'oll' else np.arange(B.n); mine = targets[ci::nc]; sfx = ''
if len(sys.argv) > 6: a, b = map(int, sys.argv[6].split(':')); mine = mine[a:b]; sfx = f'_{a}-{b}'
fn = os.path.join(out, f'copeland_{board}_{ci}of{nc}{sfx}.jsonl'); done = set()
if os.path.exists(fn): done = {(r['target'], r['unit']) for r in map(json.loads, open(fn))}
with open(fn, 'a') as fh:
    for k, p in enumerate(mine):
        for unit in units:
            if (int(p), unit) in done: continue
            w = unit_weights(B, unit, np.array([p]))[0]; t0 = time.time()
            c, d, info = solve_copeland(B.S, p, w, U=B.U, time_limit=300)
            fh.write(json.dumps(dict(target=int(p), unit=unit, rule='copeland', cost=None if not np.isfinite(c) else c, status=info['status'],
                                     delta=[None if not np.isfinite(x) else float(x) for x in d], secs=round(time.time() - t0, 2))) + '\n'); fh.flush()
        print(board, ci, k + 1, '/', len(mine), flush=True)
print('HUTIAN_WAKE: copeland done', board, ci, flush=True)
