"""Cost-to-first for Borda (= mean rank = mean win rate) and win-count, exact against all rivals.
python3 code/scripts/11_rank_rules.py BOARD OUTDIR CHUNK NCHUNK [UNITS(comma), default raw,sd,hr]   (targets: HELM all 79; OLL stratified set of code/src/targets.py)"""
import sys, os, time, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import unit_weights; from rankrules import *; from targets import oll_targets
board, out, ci, nc = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); os.makedirs(out, exist_ok=True)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
targets = oll_targets(B.n) if board == 'oll' else np.arange(B.n)
mine = targets[ci::nc]; units = sys.argv[5].split(',') if len(sys.argv) > 5 else ['raw', 'sd', 'hr']
fn = os.path.join(out, f'rank_{board}_{ci}of{nc}.jsonl')
done = set()
if os.path.exists(fn): done = {(r['target'], r['unit'], r['rule']) for r in map(json.loads, open(fn))}
with open(fn, 'a') as fh:
    for k, p in enumerate(mine):
        for unit in units:
            w = unit_weights(B, unit, np.array([p]))[0]
            for rule in ['borda', 'wincount']:
                if (int(p), unit, rule) in done: continue
                t0 = time.time()
                c, d, info = (solve_borda if rule == 'borda' else solve_wincount)(B.S, p, w, U=B.U)
                fh.write(json.dumps(dict(target=int(p), unit=unit, rule=rule, cost=None if not np.isfinite(c) else c, status=info['status'],
                                         delta=[None if not np.isfinite(x) else float(x) for x in d], secs=round(time.time() - t0, 2))) + '\n'); fh.flush()
        print(board, ci, k + 1, '/', len(mine), flush=True)
print('HUTIAN_WAKE: rank rules done', board, ci, flush=True)
