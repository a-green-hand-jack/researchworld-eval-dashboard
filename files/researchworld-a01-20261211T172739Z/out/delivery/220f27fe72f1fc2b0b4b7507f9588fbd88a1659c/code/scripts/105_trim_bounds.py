"""Status, primal incumbent and dual bound of every trimmed-mean MILP of the study (the production run did not record them).
One line per solved target: cost (incumbent, or null if none), dual bound, MIP gap, scipy status (0 = proven optimal, 1 = time limit).  Targets already first, and trim levels with one kept task (closed form), are not MILPs.
python3 code/scripts/105_trim_bounds.py BOARD UNIT RULE A:B TIME_LIMIT OUT.jsonl      (targets A..B-1; helm: trimK for K in 3..26; oll: trim1, trim2)"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA
from boards import *; from pipeline import *
board, unit, rule, ab, TL, out = sys.argv[1:7]; a, b = map(int, ab.split(':')); TL = float(TL)
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0')
k = int(rule[4:]); f = rule_scores(B, rule); tau = top_other(f); t = np.arange(a, min(b, B.n)); s0 = B.S[t]; W = unit_weights(B, unit, t); cap = B.U[None] - s0
log = []; cost, D = solve_trimmed_milp(s0, tau[t], k, W, cap, time_limit=TL, log=log)
with open(out, 'w') as fo:
    for (i, st, gap, dual, fun) in log: fo.write(json.dumps(dict(board=board, unit=unit, rule=rule, target=int(t[i]), status=st, cost=fun, dual_bound=dual, gap=gap, time_limit=TL)) + '\n')
print(f'{board} {unit} {rule} {a}:{b} milps {len(log)} not optimal {sum(1 for x in log if x[1] != 0)}')
print('HUTIAN_WAKE: trim bounds done', board, unit, rule, ab, flush=True)
