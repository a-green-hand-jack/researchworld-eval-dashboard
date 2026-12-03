"""T5a, T5b (appendix): the design-against-predictor ordering with the default predictor held fixed, and the co-design check (review F1).
Run: python3 tab5_fixed_codesign.py <results_dir> <outdir>
T5a reads symmetry.csv (cond == lofo, quantity D_star_fixedpred; `detail` names the default predictor p) and ridge_fallback.csv.
  Per source and p: the grid values k at which design / neither / predictor is larger by the rule of DESIGN 8 (interval of D_star[p]
  above 0: predictor; below 0: design; else not separable), as runs of consecutive grid values, and D_star[p] with its interval at k = 4 and 16.
  The grid is the set of k present for the source in the file (all grid values except |C|).
  A dagger marks a k at which the default ridge predictor is the zero fallback in more than half of the sets (ridge_fallback.csv, random selector).
T5b reads codesign.csv (lofo): d_cowrap_vs_greedyA = E(p, greedyA) - E(p, cowrap_p) per scoring predictor p and k in {2, 4, 8, 16}
  (>0: the selector tuned to p is better than greedy A), and D_cd (predictor == 'all') = G_design_best - G_pred_best. A bold value has an
  interval that excludes 0.
Writes <outdir>/T5a_fixed_predictor.tex and T5b_codesign.tex (\\scriptsize tabular fragments).
"""
import sys
import numpy as np
import common

R, out = sys.argv[1], sys.argv[2]
sy, p1 = common.load(R, "symmetry.csv"); sy = sy[sy.cond == "lofo"]
fb, p2 = common.load(R, "ridge_fallback.csv")
cd, p3 = common.load(R, "codesign.csv")
f3 = lambda x: f"{x:.3f}".replace("-0.000", "0.000").replace("-", "$-$")
ci = lambda r, bold=False: (r"\textbf{" + f3(r.value) + "}" if bold else f3(r.value)) + f" [{f3(r.lo)}, {f3(r.hi)}]"
srcs = [s for s in ("ollb1", "mteb") if s in set(sy.source)]
PN = {"ridge": "ridge", "knn": "kNN", "softimpute": "soft-impute", "factor": "factor"}

def runs(ks, grid, mark=()):
    """consecutive grid values -> 'a--b' (or 'a'); empty -> en dash; a run whose last value is in `mark` gets a dagger."""
    ks = sorted(ks); pos = {k: i for i, k in enumerate(grid)}
    out_, i = [], 0
    while i < len(ks):
        j = i
        while j + 1 < len(ks) and pos[ks[j + 1]] == pos[ks[j]] + 1: j += 1
        out_.append((str(ks[i]) if i == j else f"{ks[i]}--{ks[j]}") + (r"$^\dagger$" if ks[j] in mark else "")); i = j + 1
    return ", ".join(out_) if out_ else "--"

# ---- T5a
lines = [r"\begingroup\scriptsize\setlength{\tabcolsep}{3pt}",
         r"\begin{tabular}{@{}llllcc@{}}", r"\toprule",
         r"default & \multicolumn{3}{c}{grid $k$ at which the larger choice is\ldots} & \multicolumn{2}{c}{$D^{*}[p]$ at $k=\ldots$} \\",
         r"\cmidrule(lr){2-4}\cmidrule(lr){5-6}",
         r"predictor $p$ & design & neither & predictor & 4 & 16 \\", r"\midrule"]
for n, src in enumerate(srcs):
    if n: lines.append(r"\midrule")
    lines.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\emph{{{common.SRC_LABEL[src]}}}}} \\")
    d = sy[(sy.source == src) & (sy.quantity == "D_star_fixedpred")]
    grid = sorted(d.k.unique())
    for p in ("ridge", "knn", "softimpute", "factor"):
        dp = d[d.detail.str.startswith(f"default predictor {p}:")]
        assert sorted(dp.k) == grid, (src, p)
        sets = {"design": [], "neither": [], "predictor": []}
        for r in dp.itertuples():
            sets["predictor" if r.lo > 0 else ("design" if r.hi < 0 else "neither")].append(int(r.k))
        zero = set()
        if p == "ridge":                                       # k at which the default ridge is the zero fallback (not a ridge fit)
            f = fb[(fb.source == src) & (fb.cond == "lofo") & (fb.selector == "random") & (fb.fallback_share > 0.5)]
            zero = {int(k) for k in f.k} & set(grid)
        cells = {key: runs(v, grid, zero) for key, v in sets.items()}
        two = []
        for k in (4, 16):
            r = dp[dp.k == k]
            assert len(r) == 1, (src, p, k)
            two.append(ci(r.iloc[0]))
        lines.append(" & ".join([PN[p], cells["design"], cells["neither"], cells["predictor"], two[0], two[1]]) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(f"{out}/T5a_fixed_predictor.tex", "w").write("\n".join(lines) + "\n")
common.write_prov(out, "T5a_fixed_predictor", "tab5_fixed_codesign.py", [p1, p2])

# ---- T5b
KS = (2, 4, 8, 16)
cis = lambda r, bold=False: r"\shortstack{" + (r"\textbf{" + f3(r.value) + "}" if bold else f3(r.value)) + r"\\[-0.4ex]" + f"[{f3(r.lo)}, {f3(r.hi)}]" + "}"   # point estimate over its interval
lines = [r"\begingroup\scriptsize\setlength{\tabcolsep}{4pt}\renewcommand{\arraystretch}{1.3}",
         r"\begin{tabular}{@{}lcccc@{}}", r"\toprule",
         r"scoring predictor $p$ & $k=2$ & $k=4$ & $k=8$ & $k=16$ \\", r"\midrule"]
for n, src in enumerate(srcs):
    if n: lines.append(r"\midrule")
    lines.append(rf"\multicolumn{{5}}{{@{{}}l}}{{\emph{{{common.SRC_LABEL[src]}}}}} \\")
    c = cd[cd.source == src]
    for p in ("ridge", "knn", "factor"):
        cells = []
        for k in KS:
            r = c[(c.predictor == p) & (c.k == k) & (c.quantity == "d_cowrap_vs_greedyA")]
            assert len(r) == 1, (src, p, k)
            r = r.iloc[0]; cells.append(cis(r, bold=bool(r.lo > 0 or r.hi < 0)))
        lines.append(" & ".join([r"\raisebox{0.9ex}{$d$, " + PN[p] + "}"] + cells) + r" \\")
    cells = []
    for k in KS:
        r = c[(c.predictor == "all") & (c.k == k) & (c.quantity == "D_cd")]
        assert len(r) == 1, (src, k)
        r = r.iloc[0]; cells.append(cis(r, bold=bool(r.lo > 0 or r.hi < 0)))
    lines.append(" & ".join([r"\raisebox{0.9ex}{$D_{\mathrm{cd}}$}"] + cells) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(f"{out}/T5b_codesign.tex", "w").write("\n".join(lines) + "\n")
common.write_prov(out, "T5b_codesign", "tab5_fixed_codesign.py", [p3])
