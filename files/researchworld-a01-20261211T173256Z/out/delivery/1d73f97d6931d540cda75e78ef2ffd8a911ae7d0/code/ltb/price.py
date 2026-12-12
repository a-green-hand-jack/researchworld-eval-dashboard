"""Price of first place for one target: dispatch over rule families, min-breadth, B*, uniform (untargeted) baseline."""
import numpy as np
from . import solvers as sv
from .rules import aggregate, median_rank, EPS

HI = 100.0   # ceiling of the score scale (points)


def rule_family(rule):
    return "lin" if rule in ("mean", "micro", "zmean", "lin") else rule


def lin_weights(rule, S, n_items=None):
    N, m = S.shape
    if rule == "mean": return np.ones(m) / m
    if rule == "micro": return np.asarray(n_items, float) / np.sum(n_items)
    if rule == "zmean": return 1.0 / (S.std(axis=0, ddof=0) * m)
    raise ValueError(rule)


def make_reach(s, B, ceil=HI, scale=None):
    """Highest score reachable: s + B (points), or s + B * scale_j (B in units of per-task scale, e.g. task sigma)."""
    return np.minimum(s + (B if scale is None else B * scale), ceil)


def _solve(rule, inst, S, mode="depth", k=None, a=None, c=None, groups=None, feas_only=False, watch=None):
    fam = rule_family(rule)
    if fam == "lin": return sv.solve_lin(inst, a, c=c, k=k)
    if fam == "median": return sv.solve_quantile(inst, median_rank(inst.m), groups=groups)
    if fam == "min": return sv.solve_quantile(inst, inst.m, groups=groups)
    if fam == "borda": return sv.solve_borda(inst, mode="depth", k=k, groups=groups, feas_only=feas_only, watch=watch)
    if fam == "plurality": return sv.solve_plurality(inst, mode="depth", k=k, groups=groups, feas_only=feas_only, watch=watch)
    if fam == "copeland": return sv.solve_copeland(inst, mode="depth", k=k, feas_only=feas_only)
    raise ValueError(rule)


def price(rule, S, t, reach, a=None, c=None, groups=None, watch=None):
    """Return dict(feas, kstar, depth_kstar, depth_min, k_dmin): breadth-minimal plan (then least depth) and depth-minimal plan.
    k counts boosted tasks (groups: tasks of boosted bundles).  watch: only these rival rows (indices into S without t) must be beaten."""
    inst = sv.Inst(S, t, reach)
    fam = rule_family(rule)
    kw = dict(a=a, c=c, groups=groups, watch=watch)
    dmin = _solve(rule, inst, S, **kw)
    if dmin is None:
        return dict(feas=False, kstar=np.nan, depth_kstar=np.nan, depth_min=np.nan, k_dmin=np.nan)
    if dmin["k"] == 0:
        return dict(feas=True, kstar=0, depth_kstar=0.0, depth_min=0.0, k_dmin=0)
    if fam in ("median", "min") and groups is None:
        return dict(feas=True, kstar=dmin["k"], depth_kstar=dmin["depth"], depth_min=dmin["depth"], k_dmin=dmin["k"])
    if fam == "lin":
        ks = sv.min_breadth_lin(inst, a)
        pk = _solve(rule, inst, S, k=ks, **kw)
    else:                                          # smallest k (tasks, or bundles when groups) with a feasible capped plan
        units = inst.m if groups is None else len(groups)
        lo, hi = 1, max(1, dmin.get("units_touched", dmin["k"]) if groups is not None else dmin["k"])
        if fam in ("median", "min"):               # bundles: MILP minimising depth only; breadth via bisection on a cardinality cap
            raise NotImplementedError("min-breadth for bundled quantile rules is not used")
        while lo < hi:
            mid = (lo + hi) // 2
            if _solve(rule, inst, S, k=mid, **kw) is not None: hi = mid
            else: lo = mid + 1
        pk = _solve(rule, inst, S, k=lo, **kw)
        ks = pk["k"]
    return dict(feas=True, kstar=ks, depth_kstar=pk["depth"], depth_min=dmin["depth"], k_dmin=dmin["k"])


def frontier(rule, S, t, reach, ks, a=None, c=None, groups=None, watch=None):
    """min depth with at most k boosted units for each k in ks (np.inf if infeasible)."""
    inst = sv.Inst(S, t, reach); out = []
    fam = rule_family(rule)
    for k in ks:
        if fam in ("median", "min"):
            p = _solve(rule, inst, S, groups=groups); out.append(p["depth"] if p is not None and p["k"] <= k else np.inf)
        else:
            p = _solve(rule, inst, S, k=k, a=a, c=c, groups=groups, watch=watch); out.append(np.inf if p is None else p["depth"])
    return np.array(out)


def feasible(rule, S, t, reach, a=None, c=None, groups=None, watch=None):
    return _solve(rule, sv.Inst(S, t, reach), S, a=a, c=c, groups=groups, feas_only=True, watch=watch) is not None


def bstar(rule, S, t, ceil=HI, a=None, c=None, tol=0.01, Bmax=None, scale=None, groups=None, watch=None):
    """Smallest per-task boost budget B (points, or multiples of `scale`) at which first place is feasible (np.inf if infeasible
    even at the ceiling)."""
    s = S[t]
    if Bmax is None:
        Bmax = float(((np.minimum(ceil, HI) - s) / (1.0 if scale is None else scale)).max())
    F = lambda B: feasible(rule, S, t, make_reach(s, B, ceil, scale), a, c, groups, watch)
    if not F(Bmax): return np.inf
    if F(0.0): return 0.0
    lo, hi = 0.0, Bmax
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if F(mid): hi = mid
        else: lo = mid
    return hi


def uniform_boost(rule, S, t, ceil=HI, rule_kw=None, tol=1e-3):
    """Untargeted baseline: add the same d to every task (capped at ceil) until t is strictly first; return total depth sum_j delta_j
    (np.inf if never)."""
    rule_kw = rule_kw or {}
    agg_rule = "lin" if rule_family(rule) == "lin" else rule
    def first(d):
        S2 = S.copy(); S2[t] = np.minimum(S[t] + d, ceil)
        A = aggregate(agg_rule, S2, **rule_kw); return A[t] > np.delete(A, t).max()
    if first(0.0): return 0.0
    hi = float(ceil - S[t].min())
    if not first(hi): return np.inf
    lo = 0.0
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if first(mid): hi = mid
        else: lo = mid
    return float((np.minimum(S[t] + hi, ceil) - S[t]).sum())
