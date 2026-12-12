"""Open LLM, calibrated (FTE) units: g_t table with bootstrap CIs, score-rule costs under linear and saturating effort maps, feasibility under per-task caps.
1 FTE on task t = the median (p75, p90) of the positive lineage gains on t (code/src/calib.py).  python3 code/scripts/40_calibrated_oll.py OUTDIR"""
import sys, os, json, numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))
from paths import DATA, RES
from boards import *; from pipeline import *; from calib import *; from satmap import *
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
B = load_oll(DATA + '/openllm/contents.parquet'); G, ch, ba = gains(B); n, m = B.n, B.m
rows = []
for q in (50, 75, 90):
    g = positive_quantile(G, q); bs = g_bootstrap(G, q, B=500)
    for t in range(m):
        rows.append(dict(task=B.tasks[t], quantile=q, g=g[t], ci_lo=np.percentile(bs[:, t], 2.5), ci_hi=np.percentile(bs[:, t], 97.5),
                         n_pairs=len(G), n_positive=int((G[:, t] > 0).sum()), sigma=B.sigma[t]))
pd.DataFrame(rows).to_csv(os.path.join(out, 'g_table.csv'), index=False)
t_all = np.arange(n); rules = ['mean', 'min', 'pm0', 'pm-1', 'trim1', 'trim2']; rec = []
for unit in ('fte', 'fte75', 'fte90'):
    gq = {'fte': 50, 'fte75': 75, 'fte90': 90}[unit]; g = positive_quantile(G, gq)
    for rule in rules:
        for capF in (None, 1, 3, 10):
            cap = None if capF is None else np.broadcast_to(capF * g, (n, m))
            c, d = solve_score_rule(B, rule, t_all, unit, cap=cap)
            for t in range(1, n):
                rec.append((unit, rule, 'inf' if capF is None else capF, 'linear', t, t + 1, float(c[t]), int((d[t] > 1e-9).sum()), float((d[t] / g).max())))
    f_all = {r: rule_scores(B, r) for r in ('mean', 'min', 'pm0', 'pm-1')}
    for rule in ('mean', 'min', 'pm0', 'pm-1'):
        f = f_all[rule]; tau = top_other(f)
        idx = np.where(f < tau)[0]
        if rule == 'min': c, d = solve_sat_min(B.S[idx], B.U, tau[idx], g)
        else: c, d = solve_sat_pm(B.S[idx], B.U, tau[idx], {'mean': 1.0, 'pm0': 0.0, 'pm-1': -1.0}[rule], g)
        h = B.U[None] - B.S[idx]; fte_t = -(h / g[None]) * np.log(np.maximum(1 - d / h, 1e-300))
        for k, t in enumerate(idx): rec.append((unit, rule, 'inf', 'saturating', int(t), int(t) + 1, float(c[k]), int((d[k] > 1e-9).sum()), float(fte_t[k].max())))
    print(unit, 'done', flush=True)
pd.DataFrame(rec, columns=['unit', 'rule', 'cap_FTE_per_task', 'effort_map', 'target', 'init_rank', 'cost_FTE', 'breadth', 'max_task_FTE']).to_csv(os.path.join(out, 'cases_oll_fte.csv.gz'), index=False)
print('HUTIAN_WAKE: calibrated oll done', flush=True)
