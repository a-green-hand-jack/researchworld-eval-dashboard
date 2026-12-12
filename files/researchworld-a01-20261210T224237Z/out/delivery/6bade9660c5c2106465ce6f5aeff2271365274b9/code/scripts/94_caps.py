"""Reachability under uniform per-task gain caps in cross-model SD units (cap_t = kappa * sigma_t points, kappa in {0.5, 1, 2}), both boards, score rules.
Feasibility does not depend on the unit; the cost does (raw/sd/hr; MILP rules in raw only).   python3 code/scripts/94_caps.py BOARD OUTFILE.csv"""
import sys, os, time, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *
board, out = sys.argv[1:3]
B = load_oll(DATA + '/openllm/contents.parquet') if board == 'oll' else load_helm_board(DATA + '/helm/v1.13.0'); n, m = B.n, B.m; t = np.arange(1, n)
med = f'trim{(m - 1) // 2}'; rules = ['mean', 'min', 'pm0', 'pm-1', med] + (['trim1'] if board == 'oll' else ['trim14']); rows = []
for kap in (0.5, 1.0, 2.0, np.inf):
    cap = np.broadcast_to(kap * B.sigma, (n, m))
    for rule in rules:
        milp_rule = rule.startswith('trim') and (m - 2 * int(rule[4:]) > 1)
        for unit in (['raw'] if milp_rule else ['raw', 'sd', 'hr']):
            t0 = time.time(); c, _ = solve_score_rule(B, rule, t, unit, cap=cap[t]); c = c.copy(); fin = np.isfinite(c)
            rows.append(dict(board=board, rule=rule, unit=unit, cap_sigma=kap, reachable_share=float(fin.mean()), median_C1_reachable=float(np.median(c[fin])) if fin.any() else np.nan, n_targets=len(t),
                             reachable_top10=float(fin[:10].mean()), secs=round(time.time() - t0, 1)))
            print(rows[-1], flush=True)
pd.DataFrame(rows).to_csv(out, index=False); print('HUTIAN_WAKE: caps done', board)
