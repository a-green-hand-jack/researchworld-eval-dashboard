"""Empirical plausibility of the cost-optimal plan (OLL). For each target with mean-rank <= 20 and each rule, take the cost-optimal ceiling-cap plan
delta (points and z units) and report, per task touched, the empirical percentile of delta_j in the observed base->fine-tune uplift distribution of that task
(549 pairs, negatives kept); uplift_pct_max is the max over touched tasks.  Mean rule in points: every plan reaching the gap costs the same, so the plan
reported is the one equalising the percentile across tasks (smallest p with sum_j min(Q_j(p), cap_j) >= gap).  Other rules: the solver's plan (a minimiser; ties not broken).
Usage: uplift_pct.py OUT.csv"""
import sys, numpy as np, pandas as pd
from run_grid import setup, targets_for, oll_pair_uplifts
from load_data import *
from cfp import *
from grid import lk_list
S, names, _ = setup("oll", "all"); M, n = S.shape
U = oll_pair_uplifts(load_oll()); U = U[~np.isnan(U).any(1)]
sig = S.std(0); c1 = np.ones(n); cz = 1 / sig
def pct(j, x): return float((U[:, j] <= x + 1e-12).mean())
rows = []
for r, t in targets_for("oll", S):
    if r > 20: continue
    h = 100 - S[t]
    def rec(rule, unit, d):
        touched = np.where(d > 1e-9)[0]
        ps = [pct(j, d[j]) for j in touched]
        rows.append(dict(leaderboard="OLL", rank0=r, rule=rule, unit=unit, breadth=len(touched), uplift_pct_max=max(ps) if ps else 0.0, uplift_pct_mean=float(np.mean(ps)) if ps else 0.0,
                         cost=float((d * (c1 if unit == "points" else cz)).sum())))
    # mean, points: percentile-equalised plan
    cost, d0 = linear_cfp(S, t, np.ones(n) / n, c1, h)
    if np.isfinite(cost) and d0.sum() > 1e-9:
        gap = d0.sum(); lo, hi = 0.0, 1.0
        f = lambda p: np.minimum(np.array([np.quantile(U[:, j], p) for j in range(n)]).clip(0), h)
        if f(1.0).sum() >= gap:
            for _ in range(60):
                mid = (lo + hi) / 2
                if f(mid).sum() >= gap: hi = mid
                else: lo = mid
            d = f(hi); d = d * gap / d.sum()  # scale down to hit the gap exactly
        else: d = d0
        rec("mean", "points", d)
    else: rec("mean", "points", d0 if d0 is not None else np.zeros(n))
    cz_, dz = linear_cfp(S, t, np.ones(n) / n, cz, h); rec("mean", "z", dz)
    for unit, c in (("points", c1), ("z", cz)):
        cb, db, _ = borda_cfp(S, t, c, h, time_limit=60)
        if np.isfinite(cb): rec("borda", unit, db)
        for k, nm in ((1, "max"), ((n + 1) // 2 if n % 2 else n // 2 + 1, "median"), (n, "min")):
            ck, dk = lk_cfp(S, t, k, c, h)
            if np.isfinite(ck): rec(nm, unit, dk)
    print(r, flush=True)
pd.DataFrame(rows).to_csv(sys.argv[1], index=False)
