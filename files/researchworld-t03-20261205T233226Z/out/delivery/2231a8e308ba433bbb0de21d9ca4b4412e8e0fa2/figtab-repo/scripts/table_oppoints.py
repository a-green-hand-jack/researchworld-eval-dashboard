"""Appendix A2: operating points of every estimator, claim and cell, as three bare booktabs tables per tau.

Source: results/operating_points_tidy.csv (instance_set population, estimand vs_reference, tau = --tau), `op_ii_budget` = the smallest
grid budget (nominal model evaluations per instance) at which >= 90% of the 100 instances have per-instance reliability >= tau (condition (ii)).
Row blocks: paired KernelSHAP (KS), antithetic permutation (perm), Covert-Lee KS (KS-CL), library-default KernelSHAP (lib; budget argument of the
library; 20 repeats, 100 on German at three budgets). Columns: the eight claims. Cell marks as Fig 2:
  <=  the smallest budget of the grid of that dataset (true value at or below);  dagger  the interval of the instance share at that budget
  straddles 0.90 (`borderline` of results/setting_level.csv, of that estimator and tau);  double dagger  budget >= 2^d - 2 (exact enumeration
  needs no more evaluations);  n.r. not reached within the grid;  --- the claim is not scored there (top-5 set: German only).
Three forms: _evals (the budget), _xdefault (budget / library-default budget 2d+2048 of the dataset, from `op_ii_x_default`, asserted equal to
op_ii_budget / default budget of setting_level.csv `is_default`), _frac2d (100 * budget / 2^d, in percent).
usage: table_oppoints.py RESULTS_DIR OUT_DIR [--tau 0.9]
Writes OUT_DIR/tab_A2_oppoints_tau<tau>_{evals,xdefault,frac2d}.tex
"""
import argparse, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

ap = argparse.ArgumentParser(); ap.add_argument("results"); ap.add_argument("out"); ap.add_argument("--tau", type=float, default=0.9); a = ap.parse_args()
f = lambda n: os.path.join(a.results, n)
CL = ["top1", "topk3", "topk5", "rbo", "rank3exact", "sign", "signall", "rel_l2_le_0.10"]
SHORT = {"top1": "top-1", "topk3": "top-3 set", "topk5": "top-5 set", "rbo": "RBO", "rank3exact": "top-3 exact", "sign": "sign",
         "signall": "all signs", "rel_l2_le_0.10": "rel.\\ $L_2$"}
o = pd.read_csv(f("operating_points_tidy.csv"))
o = o[(o.instance_set == "population") & (o.estimand == "vs_reference") & (o.tau == a.tau)]
s = pd.read_csv(f("setting_level.csv"))
s = s[(s.instance_set == "population") & (s.estimand == "vs_reference") & (s.tau == a.tau)]
dflt = {d: int(s[(s.dataset == d) & s.is_default].budget.iloc[0]) for d in fs.DATASETS}
BLOCKS = [("kernel_paired", "paired KernelSHAP (KS)"), ("permutation_antithetic", "antithetic permutation (perm)"),
          ("kernel_paired_cl", "Covert--Lee KS (KS-CL)"), ("kernel_default", "library-default KernelSHAP")]

def fmt_num(kind, b, d):
    if kind == "evals": return f"{int(b)}"
    if kind == "xdefault": return f"{b / dflt[d]:.2f}" if b / dflt[d] < 10 else f"{b / dflt[d]:.0f}"
    p = 100 * b / 2 ** fs.DATASET_D[d]
    return f"{p:.0f}" if p >= 10 else (f"{p:.1f}" if p >= 1 else f"{p:.2f}")

def cell(kind, est, d, m, c):
    x = o[(o.estimator == est) & (o.dataset == d) & (o.model == m) & (o.claim == c)]
    if len(x) == 0: return "---"
    b = x.op_ii_budget.iloc[0]
    if np.isnan(b): return "n.r."
    if kind == "xdefault": assert abs(x.op_ii_x_default.iloc[0] - b / dflt[d]) < 5e-3 * max(1, b / dflt[d]), (est, d, m, c)
    t = fmt_num(kind, b, d)
    sl = s[(s.estimator == est) & (s.dataset == d)]
    if b <= sl.budget.min(): t = r"$\leq$" + t
    r = sl[(sl.model == m) & (sl.claim == c) & (sl.budget == b)]
    mk = ("\\dagger" if len(r) and bool(r.borderline.iloc[0]) else "") + ("\\ddagger" if b >= 2 ** fs.DATASET_D[d] - 2 else "")
    return t + (r"$^{%s}$" % mk if mk else "")

for kind in ["evals", "xdefault", "frac2d"]:
    rows = []
    for est, lab in BLOCKS:
        if rows: rows.append(None)
        rows.append([r"\multicolumn{9}{l}{\textit{" + lab + "}} "])
        for d in fs.DATASETS:
            for m in fs.MODELS:
                if not ((o.estimator == est) & (o.dataset == d) & (o.model == m)).any(): continue
                rows.append([f"{fs.DATASET_LABEL[d].split(' ')[0]} {fs.MODEL_LABEL[m]}"] + [cell(kind, est, d, m, c) for c in CL])
    # the multicolumn rows have a single entry: pad to the table width
    rows = [r if r is None or len(r) > 1 else [r[0]] for r in rows]
    # tex.tabular joins cells with ' & '; a multicolumn spanning all columns needs no padding
    out = os.path.join(a.out, f"tab_A2_oppoints_tau{a.tau:g}_{kind}.tex")
    open(out, "w").write(tex.tabular([""] + [SHORT[c] for c in CL], rows, "l" + "r" * 8, colsep=3, size=r"\footnotesize"))
    manifest.record(out, "scripts/table_oppoints.py", [f("operating_points_tidy.csv"), f("setting_level.csv")])
print("wrote", a.out, "tau", a.tau)
