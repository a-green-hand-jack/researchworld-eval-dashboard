"""Table 2 (C6): the pre-registered acceptance rule, criterion by criterion: value, threshold, 95% group-resampling interval, met,
and the absolute held-out R^2 of log|bias| of each part-(ii) predictor beside its gain. Rows outside the verdict (exploratory
variants) are in their own block and labelled; the reference predictors (constant, exact theory, degree benchmark) close the table.
Every number is read from `acceptance.csv`, `claims/c6_verdict.csv` and `bias_reference.csv` of the analysis results.
Usage: t2_acceptance.py RESULTS_DIR OUT_DIR
"""
import argparse
import pathlib

import numpy as np
import pandas as pd

import common

ap = argparse.ArgumentParser()
ap.add_argument("data"); ap.add_argument("out")
a = ap.parse_args()
data = pathlib.Path(a.data)
acc = pd.read_csv(data / "acceptance.csv")
ver = pd.read_csv(data / "claims" / "c6_verdict.csv")
ref = pd.read_csv(data / "bias_reference.csv").set_index("predictor").held_out_r2_log_abs_bias
_, meta = common.load(a.data, "acceptance")
o = common.out_dir(meta, a.out)


def get(variant, crit):
    r = acc[(acc.variant == variant) & acc.criterion.str.contains(crit, regex=False)]
    assert len(r) == 1, (variant, crit, len(r))
    return r.iloc[0]


def n(x, nd=2):
    return "$" + f"{x:.{nd}f}".replace("-", "-") + "$"


def val(r, nd=3):
    s = n(r.value, nd)
    if np.isfinite(r.ci_lo):
        s += f" [{n(r.ci_lo, nd)}, {n(r.ci_hi, nd)}]"
    return s


PRE, EXP = "pre-registered", "exploratory"
TH = r"$\geq0.05$, $0\notin$ CI"
LOMO, LOFO = "leave-one-mechanism-out", "leave-one-family-out"
SC = "combined score: "
B2 = "part (ii) bias: held-out R2 of log|bias| for "
rows = [  # (block, label, acceptance row, threshold text, absolute R2 of log|bias| (key into bias_reference) or None, decimals)
    ("pre", "(1) Pooled held-out $R^2$ gain, combined score, leave one mechanism out", get(PRE, SC + "pooled held-out R2 gain over best benchmark, " + LOMO), TH, None, 3),
    ("pre", "(1$'$) same, leave one family out", get(PRE, SC + "pooled held-out R2 gain over best benchmark, " + LOFO), TH, None, 3),
    ("pre", "(2) Mechanisms with positive gain (of 6)", get(PRE, SC + "held-out groups with positive gain (" + LOMO), r"$\geq4$", None, 0),
    ("pre", "(2) Lowest pooled gain after deleting any one mechanism", get(PRE, SC + "lowest pooled gain after deleting any single group (" + LOMO), r"$\geq0.05$", None, 3),
    ("pre", "(3i) Part (i), variance: gain of $L$ over best degree benchmark, D$^*$ cells, leave one family out",
     get(PRE, "part (i) variance: held-out R2 gain of L over best degree benchmark, D*, cell misfit share"), TH, None, 3),
    ("pre", "(3ii) Part (ii), bias: corner distance $\\times$ curvature, gain over $p(1-p)$", get(PRE, B2 + "corner x curvature minus"), TH, "corner x curvature", 3),
    ("pre", "(3ii$'$) Part (ii), bias: spec disagreement $\\bar S$, gain over $p(1-p)$", get(PRE, B2 + "S_bar minus"), TH, "S_bar", 3),
    ("pre", "(4) Within-cell Spearman excess of $S$ over the null simulation", get(PRE, "within-cell: median Spearman excess over null simulation, S (centred"), r"CI above 0", None, 4),
    ("pre", "(4) Median excess of $S$ above that of the bootstrap SE", get(PRE, "within-cell: median excess of S exceeds that of the bootstrap SE"), r"$>0$", None, 4),
    ("exp", "Noise-adjusted $S_{\\mathrm{adj}}$: combined, leave one mechanism out", get(EXP + ": noise-adjusted S", SC + "pooled held-out R2 gain over best benchmark, " + LOMO), TH, None, 3),
    ("exp", "Noise-adjusted $S_{\\mathrm{adj}}$: part (ii), bias, gain over $p(1-p)$", get(EXP, B2 + "S_adj (exploratory) minus"), TH, "S_adj (exploratory)", 3),
    ("exp", "Noise-free $S_{\\mathrm{sig}}$ (ceiling): part (ii), bias, gain over $p(1-p)$", get(EXP, B2 + "S_sig (noise-free ceiling) minus"), TH, None, 3),
]
overall = ver.overall_verdict.unique()
assert len(overall) == 1
overall = overall[0]
# the verdict table must carry the same values as the acceptance table
for k, sub in [("(1)", rows[0][2]), ("(3i)", rows[4][2]), ("(3ii)", rows[5][2])]:
    v = ver[ver.criterion.str.startswith(k + " ")]
    assert len(v) == 1 and abs(v.value.iloc[0] - sub.value) < 1e-9, k
met_expected = [r[2].met for r in rows if r[0] == "pre"]

t = [r"\begin{tabular}{@{}>{\raggedright\arraybackslash}p{5.0cm}lccc@{}}", "\\toprule",
     "Criterion & Threshold & Value [95\\% CI] & $R^2$ abs. & Met \\\\", "\\midrule",
     "\\multicolumn{5}{@{}l}{\\emph{Pre-registered rule}} \\\\"]
out = []
block = "pre"
for b, lab, r, th, absk, nd in rows:
    if b != block:
        t.append("\\midrule")
        t.append("\\multicolumn{5}{@{}l}{\\emph{Exploratory, outside the verdict}} \\\\")
        block = b
    ab = n(ref[absk]) if absk else "--"
    t.append(f"{lab} & {th} & {val(r, nd)} & {ab} & {'yes' if r.met else 'no'} \\\\")
    out.append(dict(block=b, criterion=lab, value=r.value, ci_lo=r.ci_lo, ci_hi=r.ci_hi, threshold=r.threshold, met=bool(r.met), abs_r2_log_abs_bias=ref[absk] if absk else np.nan,
                    counted_in_verdict=r.counted if "counted" in r else np.nan))
t.append("\\midrule")
t.append("\\multicolumn{5}{@{}l}{\\emph{Reference predictors of $\\log|\\mathrm{bias}|$, absolute held-out $R^2$}} \\\\")
for lab, k in [("Exact theory (needs the true response; ceiling, not a competitor)", "exact theory (not data-computable)"),
               ("Best degree benchmark, $p(1-p)$", "p(1-p)")]:
    t.append(f"{lab} & & & {n(ref[k])} & \\\\")
    out.append(dict(block="ref", criterion=lab, abs_r2_log_abs_bias=ref[k]))
t.append("Constant only (reference) & & & $0$ & \\\\")
out.append(dict(block="ref", criterion="Constant only", abs_r2_log_abs_bias=0.0))
t.append("\\midrule")
t.append(f"\\multicolumn{{5}}{{@{{}}l}}{{\\textbf{{Verdict: {overall}}} (all four criteria are required)}} \\\\")
t += ["\\bottomrule", "\\end{tabular}"]
(o / "t2_acceptance.tex").write_text("\n".join(t) + "\n")
pd.DataFrame(out).to_csv(o / "t2_acceptance.csv", index=False)
ver.to_csv(o / "t2_verdict_source.csv", index=False)
print("pre-registered met:", met_expected, "verdict:", overall)
