"""Table 2 (C1a, C1b): primary endpoint per regime and budget, from results/primary.csv.

One row per (regime, n in {50, 200}, estimator of the neyman family). Columns: benchmarks won / benchmarks,
random-effects pooled RMSE ratio to the random mean with 95% CI, C1a (non-inferiority at margin 1.05:
Holm-adjusted p and pass flag as computed by 11_primary.py), C1b (upper CI limit < 1; one-sided p, not adjusted),
coverage of the nominal 95% interval (mean over benchmarks, worst benchmark in parentheses; results/coverage_table.csv).
tab_primary_strat.tex adds, per budget, the plain stratified mean (strat|ht, no model; not in the pre-specified family): ratio and coverage only.
usage: python3 figures/tab_primary.py [RESULTS_DIR] [OUT_DIR]
"""
import os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import load

rdir = load.results_dir()
out = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(os.path.abspath(__file__))
df = load.read("primary.csv", rdir)
cov = load.read("coverage_table.csv", rdir)
COVM = {"diff_src": "neyman|diff_src", "diff_lr": "neyman|diff_lr", "dsplit_lr": None, "strat_ht": "strat|ht"}
NAME = {"diff_src": "diff-src", "dsplit_lr": "split-sample LR", "diff_lr": "same-sample LR"}
REG = {"iid": "iid", "frontier": "frontier", "family": "family"}


def cv(regime, n, e):
    m = COVM.get(e)
    g = cov[(cov.regime == regime) & (cov.n == n) & (cov.method == m)] if m else cov.iloc[:0]
    return "--" if g.empty else f"{g.iloc[0].coverage_mean:.3f} ({g.iloc[0].coverage_worst:.3f})"


def p(x):
    if not np.isfinite(x):
        return "--"
    return "$<$0.001" if x < 0.001 else f"{x:.3f}"


def build(with_strat):
    rows = []
    for regime in ("iid", "frontier", "family"):
        sub = df[(df.regime == regime) & (df.selection == "neyman") & df.n.isin((50, 200)) & df.estimator.isin(NAME)]
        if sub.empty:
            continue
        first = True
        for n in (50, 200):
            for e in NAME:
                g = sub[(sub.n == n) & (sub.estimator == e)]
                if g.empty:
                    continue
                r = g.iloc[0]
                c1a = "yes" if bool(r.noninferior_H1) else "no"
                c1b = "yes" if r.hi < 1.0 else "no"
                rows.append(f"{REG[regime] if first else ''} & {n} & {NAME[e]} & {int(r.wins)}/{int(r.k_bench)} & "
                            f"{r.pooled_ratio:.3f} [{r.lo:.3f}, {r.hi:.3f}] & {p(r.p_noninf_holm)} & {c1a} & {p(r.p_superior)} & {c1b} & {cv(regime, n, e)} \\\\")
                first = False
            h = df[(df.regime == regime) & (df.selection == "strat") & (df.estimator == "ht") & (df.n == n)]
            if with_strat and not h.empty:
                r = h.iloc[0]
                rows.append(f" & {n} & strat. mean$^\\dagger$ & {int(r.wins)}/{int(r.k_bench)} & {r.pooled_ratio:.3f} [{r.lo:.3f}, {r.hi:.3f}] & -- & -- & -- & -- & {cv(regime, n, 'strat_ht')} \\\\")
        rows.append("\\addlinespace")
    rows = rows[:-1]
    return (["\\setlength{\\tabcolsep}{3pt}", "\\begin{tabular}{@{}llllcccrcc@{}}", "\\toprule",
             "Regime & $n$ & Estimator & Won & Ratio [95\\% CI] & Holm $p$ & C1a & $p$ & C1b & Cover. (worst) \\\\", "\\midrule"]
            + rows + ["\\bottomrule", "\\end{tabular}"])


# tab_primary.tex: the three pre-specified members, with coverage (compact); tab_primary_strat.tex: the same plus the stratified-mean rows
for name, ws in (("tab_primary.tex", False), ("tab_primary_strat.tex", True)):
    open(os.path.join(out, name), "w").write("\n".join(build(ws)) + "\n")
