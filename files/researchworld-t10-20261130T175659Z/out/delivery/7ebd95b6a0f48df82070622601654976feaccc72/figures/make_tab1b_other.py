"""Table 1 block B (C2b): population ceiling for OLS coefficients and quantiles (E1b), from code/results/headroom_screen_secondary.csv.
Rows with atom_flag are left out (they go to the appendix atom table). Writes figures/tab1b_other.tex (a tabular only; the table environment, caption and label belong to paper-repo; stacked under tab1_headroom.tex).
Usage: python3 make_tab1b_other.py [headroom_screen_secondary.csv] [out.tex]"""
import os, sys
import pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "code", "results", "headroom_screen_secondary.csv")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "tab1b_other.tex")

NAME = {"gene_expression": "gene expression", "census_income": "census income", "census_education": "census education"}
ORDER = ["gene_expression", "census_income", "census_education"]
# OLS ceiling in steps (SUMMARY, E1b): the table shows the two ends, step (i) affine calibrator of f and step (iii) full (f,X) boosted trees;
# the middle steps (1d isotonic, OLS on (f,X)) lie between them and are checked below
OLS_STEPS = [("linear_f", "affine $f$"), ("full_fX", "full $(f,X)$")]
QSTEP = "1d_calibration_f"
NN = (1, 10)

d = pd.read_csv(src)
# quantiles pinned at an atom of Y have no meaningful ceiling (story-repo#8): they leave block B and appear in the appendix table (make_tabA_atoms.py)
n_atom = int(d.atom_flag.fillna(False).astype(bool).groupby([d.dataset, d.estimand]).any().sum())
d = d[~d.atom_flag.fillna(False).astype(bool)]
# the grid has (n, N) = (100, N/n n) and (1000, ...); the ceiling is a population quantity that depends on N/n only
g = d.groupby(["dataset", "estimand", "info_set", "step", "N_over_n"]).agg(
    r=("width_ratio_ceiling", "mean"), lo=("width_ratio_ceiling_lo", "mean"), hi=("width_ratio_ceiling_hi", "mean"),
    spread=("width_ratio_ceiling", lambda s: s.max() - s.min())).reset_index()
assert g.spread.max() < 1e-9, "ceiling differs between n at equal N/n"
assert set(g.step) <= {"linear_f", "1d_calibration_f", "linear_fX", "full_fX"}, set(g.step)
cv = d[d.estimand.str.startswith("quantile")].groupby(["dataset", "estimand"]).control_variate_constant.first()
red = lambda r: 100 * (1 - r)          # maximal width reduction in %

def cell(r, lo, hi): return f"{red(r):.1f} [{red(hi):.1f}, {red(lo):.1f}]"
def rng(rs):          return f"{red(rs.max()):.1f}--{red(rs.min()):.1f}"

rows = []
for ds in ORDER:
    for st, lab in OLS_STEPS:
        o = g[(g.dataset == ds) & g.estimand.str.startswith("ols") & (g.step == st)]
        if len(o):
            rows.append((NAME[ds], f"OLS, {o.estimand.nunique()} coef.", lab,
                         [rng(o[o.N_over_n == a].r) for a in NN]))
for ds in ORDER:
    q = g[(g.dataset == ds) & g.estimand.str.startswith("quantile") & (g.step == QSTEP)]
    for e in sorted(q.estimand.unique()):
        qe = q[q.estimand == e]
        tau = e.split("_")[1].lstrip("0") or "0"
        mark = "$^\\ddagger$" if cv[(ds, e)] else ""
        rows.append((NAME[ds], f"quantile $\\tau{{=}}${tau}{mark}", "isotonic $f$",
                     [cell(*qe[qe.N_over_n == a][["r", "lo", "hi"]].iloc[0]) for a in NN]))

L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{4pt}", r"\begin{tabular}{@{}llccc@{}}", r"\toprule",
     r" \textbf{(b)} & & & \multicolumn{2}{c}{max.\ width reduction (\%)} \\", r"\cmidrule(lr){4-5}",
     r"Data & Estimand & Calibrator & $N/n=1$ & $N/n=10$ \\", r"\midrule"]
prev = None
for nm, est, cal, vals in rows:
    show = nm if nm != prev else ""
    if prev is not None and nm != prev: L.append(r"\addlinespace[1pt]")
    L.append(f"{show} & {est} & {cal} & {vals[0]} & {vals[1]} \\\\")
    prev = nm
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(out, "w").write("\n".join(L) + "\n")
mid = g[g.estimand.str.startswith("ols")].pivot_table(index=["dataset", "estimand", "N_over_n"], columns="step", values="r")
span = (mid.max(axis=1) - mid.min(axis=1)).max()
print("wrote", out, "atom rows left out:", n_atom, "| OLS steps differ by at most %.2f pp of width" % (100 * span))
