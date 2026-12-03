"""Evaluate every rule for one target: returns a list of records (dicts). Used by run_grid.py and the resampling runs."""
import numpy as np
from cfp import *

def lk_list(n):
    ks = sorted(set([1, max(1, round(n / 4)), (n + 1) // 2 if n % 2 == 0 else (n + 1) // 2, max(1, round(3 * n / 4)), n]))
    return ks if n > 6 else list(range(1, n + 1))

def evaluate_target(S, t, caps, sigma=None, borda_time=60, rules=("mean", "zmean", "lk", "pow", "borda"), Kgrid=None, borda_caps=None):
    """S: M x n in points (0-100). caps: dict name -> h (n,). Returns records with cost in points and z-units."""
    M, n = S.shape
    sigma = S.std(0) if sigma is None else sigma
    cz = 1.0 / sigma; c1 = np.ones(n)
    recs = []
    def add(rule, cap, unit, cost, d, **kw):
        rec = dict(rule=rule, cap=cap, unit=unit, cost=cost, feasible=bool(np.isfinite(cost)),
                   breadth=int((d > 1e-12).sum()) if d is not None else -1,
                   l1=float(d.sum()) if d is not None else np.nan, **kw)
        recs.append(rec)
    for cn, h in caps.items():
        if "mean" in rules:
            for unit, c in (("pts", c1), ("z", cz)):
                cost, d = linear_cfp(S, t, np.ones(n) / n, c, h); add("mean", cn, unit, cost, d)
        if "zmean" in rules:
            for unit, c in (("pts", c1), ("z", cz)):
                cost, d = linear_cfp(S, t, cz / n, c, h); add("zmean", cn, unit, cost, d)
        if "lk" in rules:
            for k in lk_list(n):
                for unit, c in (("pts", c1), ("z", cz)):
                    cost, d = lk_cfp(S, t, k, c, h); add(f"L{k}", cn, unit, cost, d)
        if "pow" in rules:
            for p in (0.5, 2, 3):
                if p < 1: cost, d = power_low_cfp(S, t, p, h)
                else: cost, d = power_cfp(S, t, p, h, grid=0.05 if n > 10 else 0.01)
                add(f"pow{p}", cn, "pts", cost, d)
        if "borda" in rules and (borda_caps is None or cn in borda_caps):
            for unit, c in (("pts", c1), ("z", cz)):
                cost, d, info = borda_cfp(S, t, c, h, time_limit=borda_time)
                add("borda", cn, unit, cost, d, passes=info.get("L", np.nan), optimal=info.get("optimal", True))
    if Kgrid is not None:  # breadth-depth frontier, ceiling cap, points
        h = caps["ceiling"]
        for K in Kgrid:
            cost, d = linear_cfp(S, t, np.ones(n) / n, c1, h, K=K); add("mean", "ceiling", "pts", cost, d, K=K)
            cost, d = linear_cfp(S, t, cz / n, cz, h, K=K); add("zmean", "ceiling", "z", cost, d, K=K)
            if "borda" in rules:
                cost, d, info = borda_cfp(S, t, c1, h, K=K, time_limit=borda_time)
                add("borda", "ceiling", "pts", cost, d, K=K, optimal=info.get("optimal", True))
            for k in lk_list(n):
                cost, d = lk_cfp(S, t, k, c1, h, K=K); add(f"L{k}", "ceiling", "pts", cost, d, K=K)
    return recs
