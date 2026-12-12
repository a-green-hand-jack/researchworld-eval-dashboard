"""Scope arm (results/SCOPE_PLAN.md): the primary contrast d=256 / d=64 on another operation and another prime.

usage (repo root): python3 -I code/analysis/scope.py [--B 4000]
Reads results/runs.csv (rows with tag t1_scope, and the primary cell of addition mod 97 for the comparison), writes
  results/summary/scope_cells.csv       central value of each task x width cell (A5.3c estimator, 95 % bootstrap interval over seeds)
  results/summary/scope_contrasts.csv   rho = Delta_tau(256)/Delta_tau(64) per task, reading against [1/m, m]; rho / rho_add97; slope of ln Delta_tau on ln d over the widths 64, 128, 256
The reading words are those of the plan: not flat | flat | undecided (item 2) and different | same | undecided (item 3).  A cell with a lower bound only (median not reached) makes the
contrast that needs it undecided.
"""
import argparse, os, sys
import numpy as np, pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from analysis import common as C
from analysis import claims as K

WIDTHS = (64, 128, 256)
TASKS = (("add", 97), ("sub", 97), ("mul", 97), ("add", 113))      # the first is the primary cell of the main study (the reference)


def task_name(op, p):
    return f"{op}{p}"


def task_cells(R, op, p):
    """{width: runs} of one task: tag t1_scope, or for add97 the primary cell (seeds <= 109)."""
    R = K.conf(R)
    if (op, p) == ("add", 97):
        g = K.cell(R, "t1_main", "standard"); g = g[g.seed <= 109]
    else:
        g = R[(R.tag == "t1_scope") & (R.op == op) & (R.p == p) & (R.param == "standard")]
    return {w: g[g.width == w] for w in WIDTHS}


def boot(cells, B, seed=0):
    """Joint bootstrap over the runs of every cell: returns draws of the central value per cell, in the order of `cells`, and the point values.
    The estimator of a cell (geometric mean / KM median) is fixed from its observed sample (A5.3c); NaN where the median is not reached in a draw."""
    S = [C.sample(g, "delta_tau") for g in cells]
    kinds = [C.central(v, e)[1] if len(v) else None for v, e in S]
    pt = [C.central(v, e, k)[::2] if len(v) else (np.nan, False) for (v, e), k in zip(S, kinds)]
    rng = np.random.default_rng(seed); out = np.full((B, len(cells)), np.nan)
    for b in range(B):
        for j, ((v, e), k) in enumerate(zip(S, kinds)):
            if not len(v): continue
            i = rng.integers(0, len(v), len(v)); x, lb = C.central(v[i], e[i], k)[::2]
            out[b, j] = np.nan if (lb and k == "km_median") else x
    return out, pt


def interval(x, level=0.95):
    x = x[np.isfinite(x)]
    if len(x) < 20: return np.nan, np.nan
    a = 100 * (1 - level) / 2; return tuple(np.percentile(x, (a, 100 - a)))


def read_flat(lo, hi, m):
    if not (np.isfinite(lo) and np.isfinite(hi)): return "undecided"
    if hi < 1 / m or lo > m: return "not flat"
    if lo >= 1 / m and hi <= m: return "flat"
    return "undecided"


def read_same(lo, hi, m):
    if not (np.isfinite(lo) and np.isfinite(hi)): return "undecided"
    if hi < 1 / m or lo > m: return "different"
    if lo >= 1 / m and hi <= m: return "same"
    return "undecided"


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--B", type=int, default=4000); a = ap.parse_args()
    root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."); R = C.load_runs(os.path.join(root, "results", "runs.csv")); m = C.MARGIN
    tc = {task_name(*t): task_cells(R, *t) for t in TASKS}
    order = [(t, w) for t in tc for w in WIDTHS]
    draws, pts = boot([tc[t][w] for t, w in order], a.B)
    col = {k: j for j, k in enumerate(order)}
    cells = []
    for (t, w), j in col.items():
        g = tc[t][w]; v, e = C.sample(g, "delta_tau"); lo, hi = interval(draws[:, j])
        val, lb = pts[j]
        cells.append(dict(task=t, width=w, n_runs=len(g), n_fitted=len(v), n_censored=int((~e).sum()), n_never_fitted=int(g.t_fit.isna().sum()),
                          estimator=C.central(v, e)[1] if len(v) else "none", value=val, lower_bound=bool(lb), ci95_lo=lo, ci95_hi=hi, ci_level=0.95, margin_m=m))
    cells = pd.DataFrame(cells)
    rows = []; ref = "add97"
    rho = {t: draws[:, col[(t, 256)]] / draws[:, col[(t, 64)]] for t in tc}
    for t in tc:
        c64, c256 = cells[(cells.task == t) & (cells.width == 64)].iloc[0], cells[(cells.task == t) & (cells.width == 256)].iloc[0]
        lbs = bool(c64.lower_bound or c256.lower_bound)
        pt = c256.value / c64.value if np.isfinite(c64.value) and np.isfinite(c256.value) else np.nan
        lo, hi = interval(rho[t]); rd = rho[t] / rho[ref]
        lo_r, hi_r = interval(rd)
        # slope of ln Delta_tau on ln d over the three widths, per draw and at the point
        X = np.log(np.array(WIDTHS, float)); Y = np.log(np.column_stack([draws[:, col[(t, w)]] for w in WIDTHS]))
        sl = np.array([np.polyfit(X, y, 1)[0] if np.isfinite(y).all() else np.nan for y in Y])
        pts_y = np.log([cells[(cells.task == t) & (cells.width == w)].value.iloc[0] for w in WIDTHS])
        slope = np.polyfit(X, pts_y, 1)[0] if np.isfinite(pts_y).all() else np.nan; slo, shi = interval(sl)
        rows.append(dict(task=t, rho_256_over_64=pt, rho_ci95_lo=lo, rho_ci95_hi=hi, lower_bound=lbs, reading_vs_flat=read_flat(lo, hi, m) if not lbs else "undecided (lower bound)",
                         rho_over_add97=(pt / (cells[(cells.task == ref) & (cells.width == 256)].value.iloc[0] / cells[(cells.task == ref) & (cells.width == 64)].value.iloc[0]) if t != ref else 1.0),
                         rho_over_add97_ci95_lo=lo_r if t != ref else np.nan, rho_over_add97_ci95_hi=hi_r if t != ref else np.nan,
                         reading_vs_add97=(read_same(lo_r, hi_r, m) if not lbs else "undecided (lower bound)") if t != ref else "reference",
                         slope_ln_delta_tau_on_ln_d=slope, slope_ci95_lo=slo, slope_ci95_hi=shi, B=a.B, ci_level=0.95, margin_m=m,
                         note="reference: the primary cell of the main study, seeds <= 109" if t == ref else "tag t1_scope, seeds 100-109"))
    out = os.path.join(root, "results", "summary"); os.makedirs(out, exist_ok=True)
    cells.to_csv(os.path.join(out, "scope_cells.csv"), index=False); con = pd.DataFrame(rows); con.to_csv(os.path.join(out, "scope_contrasts.csv"), index=False)
    print(cells.to_string()); print(con.drop(columns=["note"]).to_string())


if __name__ == "__main__":
    main()
