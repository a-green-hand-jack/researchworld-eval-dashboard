"""Extensions of invest.py: (a) depth under other price schedules, (b) depth with at most k tasks raised (frontier C(k)).

(a) Price of raising task j by d: (d / s_j)^gamma.  s_j = 1, gamma = 1 is the points depth of invest.py.
    sigma units: s_j = std of task j over the board; headroom units: s_j = 1 - x_tj (fraction of the target's headroom);
    convex: gamma = 2.  Exact for every rule:
      kth rules / max : the cheapest set of tasks that must be lifted to the winning level (separable, increasing cost);
      min             : every task below the threshold is lifted to it (price schedule only rescales);
      p-means p <= 1  : convex programme  min sum cost_j(d_j)  s.t. sum g(y_j) >= thr  (g concave), solved through its
                        KKT condition cost_j'(d_j) = mu g'(x_j + d_j) and bisection on mu (fractional knapsack for the mean at gamma = 1);
      rank rules      : the MILP of invest.py with the price of each breakpoint level (increasing cost keeps breakpoints exact).
(b) depth_atmost_k: rank rules, exact MILP with a cardinality row; mean / min / kth / max closed form; geometric mean: MILP over a
    level grid selects the task set, then the exact water-filling optimum on that set (an upper bound, equal to the optimum when the grid finds the best set).
"""
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import csr_matrix
import invest as I
from invest import ETA, TOL, EPS_GEO, aggregate, caps

def _gprime(p, y):
    z = y + EPS_GEO
    if p == 0: return 1.0 / z
    return abs(p) * z ** (p - 1)

def schedule(X, t, unit, sig):
    """(s_j vector, gamma) for a unit name."""
    x = X[t]
    s = {"pts": np.ones_like(x), "sig": sig, "head": np.maximum(1 - x, 1e-3)}
    base, gam = (unit[:-1], 2.0) if unit.endswith("2") else (unit, 1.0)
    return s[base], gam

def _cost(d, s, gam): return float(np.sum((np.maximum(d, 0) / s) ** gam))

def depth_w(X, t, rule, cap, s, gam):
    """minimum price of making t strictly first; (inf if infeasible)."""
    x = X[t]; c = caps(X, t, cap); m = len(x); h = c - x
    if I.oracle_first(X, t, x, rule): return 0.0
    if rule in I.RANK_RULES:
        v, _ = I.depth_rank(X, t, rule, cap, cost=lambda j, d: (d / s[j]) ** gam)
        return v
    tau = I._threshold(X, t, rule)
    def win(y): return aggregate(y[None], rule)[0] > tau + 1e-12
    if rule[0] == "kth":
        q = rule[1]; lvl = tau + ETA; have = (x > tau + TOL).sum(); need = q - have
        cand = sorted(((lvl - x[j]) / s[j]) ** gam for j in range(m) if x[j] <= tau + TOL and c[j] >= lvl)
        return float(sum(cand[:need])) if need <= len(cand) else np.inf
    p = rule[1]
    if p == np.inf:
        lv = tau + ETA; cs = [(max(lv - x[j], 0) / s[j]) ** gam for j in range(m) if c[j] >= lv]
        return min(cs) if cs else np.inf
    if p == -np.inf:
        v, d = I.depth_score(X, t, rule, cap)
        return np.inf if d is None else _cost(d, s, gam)
    if p > 1: raise NotImplementedError
    if not win(np.maximum(x, c)): return np.inf
    if p == 1 and gam == 1.0:                                # fractional knapsack
        G = m * (tau + 1e-11) - x.sum(); d = np.zeros(m)
        for j in np.argsort(1.0 / s):
            take = min(h[j], G); d[j] = max(take, 0); G -= take
            if G <= 0: break
        while not win(x + d):
            G = 1e-11 * 10; d = d.copy()
            for j in np.argsort(1.0 / s):
                room = h[j] - d[j]; take = min(room, G); d[j] += take; G -= take
                if G <= 0: break
            if G > 0: break
        return _cost(d, s, gam)
    def dvec(mu):
        lo = np.zeros(m); hi = h.copy()
        for _ in range(70):
            mid = (lo + hi) / 2
            f = gam * mid ** (gam - 1) / s ** gam - mu * _gprime(p, x + mid) if gam != 1.0 else 1.0 / s - mu * _gprime(p, x + mid)
            up = f > 0
            hi = np.where(up, mid, hi); lo = np.where(up, lo, mid)
        return hi
    lmu, hmu = -14.0, 14.0
    if not win(x + dvec(10 ** hmu)): hmu = 40.0
    for _ in range(200):
        mid = (lmu + hmu) / 2
        if win(x + dvec(10 ** mid)): hmu = mid
        else: lmu = mid
    d = dvec(10 ** hmu)
    return _cost(d, s, gam) if win(x + d) else np.inf

# ------------------------------------------------------------------ frontier C(k)
def _waterfill_set(X, t, rule, cap, S):
    """exact optimum for p-mean p<=1 when only tasks in S may be raised."""
    c = caps(X, t, cap).copy(); x = X[t]; keep = np.zeros(len(x), bool); keep[list(S)] = True
    c[~keep] = x[~keep]
    Y = X.copy();
    # depth_score uses caps(): emulate with an absolute per-task cap
    return I.depth_score(X, t, rule, ("vec", c))[0]

def depth_atmost_k(X, t, rule, cap, k, grid=40, tlimit=120):
    """least total points over plans raising at most k tasks. inf if infeasible with k tasks. Raises SolverLimit on a time limit."""
    x = X[t]; c = caps(X, t, cap); m = len(x)
    if I.oracle_first(X, t, x, rule): return 0.0
    if k <= 0: return np.inf
    if rule in I.RANK_RULES:
        v, _ = I.depth_rank(X, t, rule, cap, kmax=k, tlimit=tlimit)
        return v
    tau = I._threshold(X, t, rule)
    if rule[0] == "kth":
        b = I.breadth_score(X, t, rule, cap)[0]
        return np.inf if k < b else I.depth_score(X, t, rule, cap)[0]
    p = rule[1]
    if p == np.inf:
        return I.depth_score(X, t, rule, cap)[0] if k >= 1 else np.inf
    if p == -np.inf:
        b = I.breadth_score(X, t, rule, cap)[0]
        return np.inf if k < b else I.depth_score(X, t, rule, cap)[0]
    if p == 1:
        G = m * (tau + 1e-11) - x.sum(); hs = np.sort(c - x)[::-1][:k]
        return float(G) if hs.sum() >= G else np.inf
    # geometric / general concave p <= 1: choose the set with a MILP on a level grid, then polish exactly
    g = I._g(p)
    if p != 0: raise NotImplementedError
    var = []
    for j in range(m):
        if c[j] > x[j] + 1e-12:
            for l in np.linspace(x[j], c[j], grid + 1)[1:]: var.append((j, l))
    V = len(var)
    if V == 0: return np.inf
    gain = np.array([g(l) - g(x[j]) for j, l in var]); cost = np.array([l - x[j] for j, l in var])
    need = m * np.log(tau + 1e-11) - g(x).sum()     # aggregate() of the geometric mean is exp(mean log(y + eps)): tau is already shifted
    Gm = np.zeros((m, V)); Gm[[j for j, _ in var], np.arange(V)] = 1
    cons = [LinearConstraint(csr_matrix(gain[None]), need - 1e-7, np.inf), LinearConstraint(csr_matrix(Gm), -np.inf, 1),
            LinearConstraint(csr_matrix(np.ones((1, V))), -np.inf, k)]
    res = milp(cost, constraints=cons, integrality=np.ones(V), bounds=Bounds(0, 1), options={"time_limit": tlimit, "mip_rel_gap": 1e-6})
    if res.status == 1 and res.x is None: raise I.SolverLimit("grid MILP time limit")
    if res.x is None:        # numerically borderline: start the swap search from the k tasks with the largest full-cap gain
        gj = np.array([g(c[j]) - g(x[j]) for j in range(m)]); S = sorted(int(j) for j in np.argsort(-gj)[:k] if c[j] > x[j])
    else: S = sorted({var[v][0] for v in np.nonzero(np.round(res.x) > 0.5)[0]})
    return _local_search(X, t, cap, S, k, need)

def _wf(x, c, S, need):
    """exact water-filling price of lifting tasks in S so that sum log(y + eps) - sum log(x + eps) >= need (inf if impossible)."""
    S = np.asarray(sorted(S), int)
    if len(S) == 0: return np.inf
    xs, cs = x[S], c[S]
    f = lambda y: np.log(y + EPS_GEO).sum() - np.log(xs + EPS_GEO).sum()
    if f(cs) < need: return np.inf
    lo, hi = xs.min(), cs.max()
    for _ in range(60):
        mid = (lo + hi) / 2
        if f(np.clip(mid, xs, cs)) >= need: hi = mid
        else: lo = mid
    return float((np.clip(hi, xs, cs) - xs).sum())

def _local_search(X, t, cap, S, k, need):
    """swap / drop moves on the task set with the exact water-filling price; then the oracle-checked exact value."""
    x = X[t]; c = caps(X, t, cap); m = len(x); S = set(S)
    cur = _wf(x, c, S, need)
    improved = True
    while improved:
        improved = False
        for j in sorted(S):                                    # drop
            v = _wf(x, c, S - {j}, need)
            if v < cur - 1e-12: S = S - {j}; cur = v; improved = True; break
        if improved: continue
        for j in range(m):
            if j in S or c[j] <= x[j]: continue
            if len(S) < k:
                v = _wf(x, c, S | {j}, need)
                if v < cur - 1e-12: S = S | {j}; cur = v; improved = True; break
            for i in sorted(S):
                v = _wf(x, c, (S - {i}) | {j}, need)
                if v < cur - 1e-12: S = (S - {i}) | {j}; cur = v; improved = True; break
            if improved: break
    if not np.isfinite(cur): return np.inf
    return _waterfill_set(X, t, ("pmean", 0), cap, sorted(S))
