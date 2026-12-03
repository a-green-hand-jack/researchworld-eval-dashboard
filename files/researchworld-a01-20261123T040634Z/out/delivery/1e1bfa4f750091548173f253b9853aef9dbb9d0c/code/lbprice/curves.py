"""Budget curves (post-hoc checks A', R7, R8, R1/R4 by incumbent mode): breadth and depth over a fine grid of per-task caps b*sigma_j, own or common incumbent.
Rows have the E2 schema (one row per target, rule, b) plus `mode`, `depth_pts` (sum of boosts in points) and the cost in sigma units."""
import numpy as np
from . import rules as R, solvers as SV
from .e1 import incumbents
from .e2 import BIG, _kw

BGRID = tuple(round(0.25 * 2 ** (i / 2), 6) for i in range(13))   # 0.25 ... 16 sigma, ratio sqrt(2); contains 0.5, 1, 2, 4, 8
RULES_C = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]


def bstar(rule, S, t, sig, ceil, tl, rivals, w, bmax=20.0, tol=0.002):
    kw = dict(ceil=ceil, kappa=1.0 / sig, gamma=1, rivals=rivals, objective="breadth", time_limit=tl, sigma=sig, w=w)
    f = lambda b: SV.price(rule, S, t, b * sig, **kw)["feasible"]
    if not f(bmax): return np.inf
    if f(0.0): return 0.0
    lo, hi = 0.0, bmax
    while hi - lo > tol:
        mid = 0.5 * (lo + hi)
        if f(mid): hi = mid
        else: lo = mid
    return hi


def run_curves(S, targets, sig, ceil, mode, Aoff, rules=RULES_C, bgrid=BGRID, K=5, tl=30.0, meta=None, wh=None):
    """mode 'own': rivals = every other model; 'common': the K best other models under the official scores Aoff."""
    rows = []
    for t in targets:
        rivals = None if mode == "own" else incumbents(Aoff, t, K)
        riv = np.delete(np.arange(S.shape[0]), t) if rivals is None else rivals
        for rule in rules:
            rr, w = _kw(rule, sig, wh)
            A = R.scores(S, rr, kw_cache=False, **({"sigma": sig} if rr == "zmean" else ({"w": w} if w is not None else {})))
            base = dict(meta or {}, target=int(t), rule=rule, mode=mode, gap0=float(A[riv].max() - A[t]), m=S.shape[1])
            kw = dict(ceil=ceil, kappa=1.0 / sig, gamma=1, rivals=rivals, time_limit=tl, sigma=sig, w=w)
            base["Bstar"] = bstar(rr, S, t, sig, ceil, tl, rivals, w)
            pk = SV.price(rr, S, t, BIG, objective="breadth", **kw)
            base.update(k_inf=pk["breadth"] if pk["feasible"] else np.nan, feas_inf=pk["feasible"])
            pd_ = SV.price(rr, S, t, BIG, objective="depth", **kw)
            base.update(depth_inf=pd_["cost"] if pd_["feasible"] else np.nan, depth_pts_inf=pd_["depth"] if pd_["feasible"] else np.nan)
            for b in bgrid:
                out = dict(base, b=b)
                for obj in ("breadth", "depth"):
                    p = SV.price(rr, S, t, b * sig, objective=obj, **kw)
                    out[f"feas_{obj}"] = p["feasible"]
                    out[f"k_{obj}"] = p["breadth"] if p["feasible"] else np.nan
                    out[f"cost_{obj}"] = p["cost"] if p["feasible"] else np.nan
                    out[f"gap_{obj}"] = p["mip_gap"]
                    if obj == "depth": out["depth_pts"] = p["depth"] if p["feasible"] else np.nan
                rows.append(out)
    return rows
