"""Table 2: operating points of the three estimators at equal model evaluations (E1b), by cell and claim.

Cells: results/operating_points_tidy.csv `op_ii_budget` (tau 0.9, population instances, vs_reference) of `kernel_paired`
(KS), `permutation_antithetic` (perm) and `kernel_paired_cl` (KS-CL), for the claims in --claims. Marks as in Fig 2:
"<=" at the grid floor, "n.r." not reached, a dagger when the interval of the instance share at that budget straddles 0.90
(`borderline` of results/setting_level.csv, of that estimator). Last two rows: median over the cells in which neither
operating point is censored of log2(op_estimator / op_KS) in doublings, from results/e1b_oppoint.csv (`log2_ratio` of the pair
a = kernel_paired, b = estimator, sign reversed), with the number of such cells; each median is checked against the
value analysis reports in results/numbers.json (key e1b.kernel_paired_vs_<b>.<claim>.median_log2_ratio).
Written as \footnotesize (5.85 in wide at 10 pt, 5.2 at footnotesize).
usage: table2_estimators.py RESULTS_DIR OUT.tex [--claims top1,topk3,sign]
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
import figstyle as fs, manifest, tex

ap = argparse.ArgumentParser()
ap.add_argument("results"); ap.add_argument("out")
ap.add_argument("--claims", default="top1,topk3,sign")
ap.add_argument("--tau", type=float, default=0.9)
a = ap.parse_args()
claims = a.claims.split(",")
f = lambda n: os.path.join(a.results, n)
ests = ["ks", "perm", "ks_cl"]
o = pd.read_csv(f("operating_points_tidy.csv"))
o = o[(o.instance_set == "population") & (o.estimand == "vs_reference") & (o.tau == a.tau) & o.claim.isin(claims)]
s = pd.read_csv(f("setting_level.csv"))
s = s[(s.instance_set == "population") & (s.estimand == "vs_reference") & (s.tau == a.tau) & s.claim.isin(claims)]
floor = s.groupby("dataset").budget.min()
e1 = pd.read_csv(f("e1b_oppoint.csv")); e1 = e1[(e1.estimator_a == "kernel_paired") & (e1.tau == a.tau)]
nums = json.load(open(f("numbers.json")))

def cell(d, m, e, c):
    est = fs.EST_CODE[e]
    r = o[(o.dataset == d) & (o.model == m) & (o.estimator == est) & (o.claim == c)]
    b = r.op_ii_budget.iloc[0]
    if np.isnan(b): return "n.r."
    t = f"{int(b)}"
    if b <= floor[d]: t = r"$\leq$" + t
    sr = s[(s.dataset == d) & (s.model == m) & (s.estimator == est) & (s.claim == c) & (s.budget == b)]
    if len(sr) and bool(sr.borderline.iloc[0]): t += r"$^\dagger$"
    return t

rows = []
for d in fs.DATASETS:
    for m in fs.MODELS:
        rows.append([f"{fs.DATASET_LABEL[d].split(' ')[0]} {fs.MODEL_LABEL[m]}"] + [cell(d, m, e, c) for c in claims for e in ests])
rows.append(None)
for lab, e in [("perm", "perm"), ("KS-CL", "ks_cl")]:
    r_ = []
    for c in claims:
        for e2 in ests:
            if e2 == "ks": r_.append(""); continue
            if e2 != e: r_.append(""); continue
            x = e1[(e1.estimator_b == fs.EST_CODE[e]) & (e1.claim == c) & ~e1.censored_a & ~e1.censored_b]
            if len(x) == 0: r_.append("--- (0)"); continue   # no cell with both operating points reached
            med = -x.log2_ratio.median()
            key = f"e1b.kernel_paired_vs_{fs.EST_CODE[e]}.{'topk3' if c == 'topk3' else c}.median_log2_ratio"
            assert abs(nums[key]["value"] + med) < 1e-9 and nums[key.replace("median_log2_ratio", "cells")]["value"] == len(x), (key, med, len(x))
            r_.append(f"${round(med, 1) + 0.0:+.1f}$ ({len(x)})")
    rows.append([f"median $\\Delta$ {lab}"] + r_)
CL = {"top1": "top-1 feature", "topk3": "top-3 set", "sign": "sign"}
header = [""] + [{"ks": "KS", "perm": "perm", "ks_cl": "KS-CL"}[e] for c in claims for e in ests]
groups = [(fs.CLAIM_LABEL.get(c, c), 1 + 3 * k, 3 + 3 * k) for k, c in enumerate(claims)]
open(a.out, "w").write(tex.tabular(header, rows, "l" + "rrr" * len(claims), groups=groups, colsep=3, size=r"\footnotesize"))
manifest.record(a.out, "scripts/table2_estimators.py", [f(n) for n in
                ["operating_points_tidy.csv", "setting_level.csv", "e1b_oppoint.csv", "numbers.json"]])
print("wrote", a.out)
