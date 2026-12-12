"""Price of first place for one (board, target, rule): breadth K, depth, minimum feasible per-task boost, frontier."""
import math
import numpy as np
import invest as iv

INF = math.inf
B_GRID = [1, 2, 3, 5, 8, 10, 15, 20, 30, 50, 100]        # per-task boost budget, score points (0-100)
K_GRID = [1, 2, 3, 5, 8, 12, 20, 30, 57]
B_GRID_RANK = [2, 5, 10, 20, 50]                         # fewer budgets for the MILP-based rules (cost)       # breadth grid for the frontier

def rule_spec(name, S):
    """name -> (rule tuple, weights).  Weights only for the z-scored mean (1/sigma_j on the full board)."""
    m = S.shape[1]
    if name == "mean": return ("pm", 1), None
    if name == "zmean": return ("pm", 1), 1.0 / S.std(0, ddof=1)
    if name == "geo": return ("pm", 0), None
    if name == "harm": return ("pm", -1), None
    if name == "median": return ("q", (m + 1) // 2), None     # lower median when m is even
    if name == "median_hi": return ("q", m // 2 + 1), None
    if name == "min": return ("q", 1), None
    if name == "borda": return ("borda",), None               # = mean rank = mean win rate (ties 1/2)
    if name == "plural": return ("plural",), None
    if name == "copeland": return ("copeland",), None
    raise ValueError(name)

def ceilings(S, t, B, cap=1.0):
    """per-task ceiling after a boost of at most B points, never above `cap`"""
    return np.minimum(cap, S[t] + B / 100.0)

def feasible(S, t, rule, w, u, tl=60):
    v, st = iv.invest(S, t, u, rule, "K", w, tl)
    return math.isfinite(v)

def min_boost(S, t, rule, w, tol=0.05, tl=60):
    """B*: smallest per-task boost (points) for which first place is reachable (bisection; inf if unreachable at cap 1)."""
    if not feasible(S, t, rule, w, ceilings(S, t, 100.0), tl): return INF
    if iv.is_first(S, t, rule, w): return 0.0
    lo, hi = 0.0, 100.0
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if feasible(S, t, rule, w, ceilings(S, t, mid), tl): hi = mid
        else: lo = mid
    return hi

def untargeted_depth(S, t, rule, w):
    """total points of the cheapest *uniform* boost (same delta on every task, capped at 1) that makes t first."""
    if iv.is_first(S, t, rule, w): return 0.0
    def first(d):
        S2 = S.copy(); S2[t] = np.minimum(1.0, S[t] + d)
        return iv.is_first(S2, t, rule, w)
    if not first(1.0): return INF
    lo, hi = 0.0, 1.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if first(mid): hi = mid
        else: lo = mid
    return float(100.0 * (np.minimum(1.0, S[t] + hi) - S[t]).sum())

def price_row(S, t, name, Sfull=None, Bgrid=B_GRID, kgrid=None, frontier=True, tl=60):
    """All price quantities of target t (row index into S) under rule `name`.  Weights use `Sfull` (the whole board)."""
    rule, w = rule_spec(name, S if Sfull is None else Sfull)
    m = S.shape[1]
    if rule[0] in ("borda", "plural", "copeland") and Bgrid is B_GRID: Bgrid = B_GRID_RANK
    out = {"first_now": bool(iv.is_first(S, t, rule, w))}
    u1 = ceilings(S, t, 100.0)
    K, st = iv.invest(S, t, u1, rule, "K", w, tl); out["K_free"] = K
    try:
        d, st2 = iv.invest(S, t, u1, rule, "B", w, tl); out["depth_free"] = 100 * d
    except NotImplementedError:
        out["depth_free"] = np.nan; st2 = "na"
    out["status"] = "opt" if (st == "opt" and st2 in ("opt", "na")) else "limit"
    out["Bstar"] = min_boost(S, t, rule, w, tl=tl)
    out["depth_uniform"] = untargeted_depth(S, t, rule, w)
    for B in Bgrid:
        u = ceilings(S, t, B)
        k, s1 = iv.invest(S, t, u, rule, "K", w, tl); out[f"K@{B}"] = k
        if math.isfinite(k):
            try: d, s2 = iv.invest(S, t, u, rule, "B", w, tl); out[f"depth@{B}"] = 100 * d
            except NotImplementedError: out[f"depth@{B}"] = np.nan
        else: out[f"depth@{B}"] = INF
    if frontier and rule[0] in ("borda", "plural", "copeland", "q") or (frontier and rule == ("pm", 1)):
        for k in (kgrid or [x for x in K_GRID if x <= m]):
            if math.isfinite(K) and k < K: out[f"front@{k}"] = INF; continue
            if not math.isfinite(K): out[f"front@{k}"] = INF; continue
            d, _ = iv.invest(S, t, u1, rule, "B", w, tl, kmax=k); out[f"front@{k}"] = 100 * d
    return out
