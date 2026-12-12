"""T4: design against predictor, symmetric statistic (review F1), per source and k, lofo, default pipeline = factor predictor + random selection.
Run: python3 tab4_design_vs_predictor.py <results_dir> <outdir>
Reads symmetry.csv (quantities G_sel_best, G_pred_best, D_star; cond == lofo; k in {2, 4, 8, 16}).
G_sel_best / G_pred_best: gain in std. RMSE over the default (factor, random) of the best of six alternative selectors / five alternative
predictors, the maximum taken inside each bootstrap replicate (code/analyse_symmetry.py: best_of); D_star = G_pred_best - G_sel_best.
The named selector / predictor is the one best at the point estimate, with the share of replicates that choose it (parsed from `detail`).
`larger` follows DESIGN 8: interval of D* above 0 -> predictor, below 0 -> design, else not separable.
Writes <outdir>/T4_design_vs_predictor.tex (\\scriptsize tabular fragment, 7 pt at 10 pt body).
"""
import re, sys
import common

R, out = sys.argv[1], sys.argv[2]
sy, p1 = common.load(R, "symmetry.csv")
sy = sy[sy.cond == "lofo"]
KS = (2, 4, 8, 16)
SELN = {"stratified": "stratified", "maxvar": "max-var.", "qr": "pivoted QR", "greedyA": "greedy A", "greedyMI": "log-det", "wrapper": "wrapper"}
PREDN = {"meanshift": "mean-shift", "meanreg": "mean-reg.", "ridge": "ridge", "knn": "kNN", "softimpute": "soft-imp."}
f3 = lambda x: f"{x:.3f}".replace("-0.000", "0.000").replace("-", "$-$")
ci = lambda r: f"{f3(r.value)} [{f3(r.lo)}, {f3(r.hi)}]"

def get(src, k, q):
    r = sy[(sy.source == src) & (sy.k == k) & (sy.quantity == q)]
    assert len(r) == 1, (src, k, q, len(r))
    return r.iloc[0]

def named(r, names):
    m = re.search(r"chosen at point estimate: (\w+) \(chosen in ([0-9.]+) of replicates\)", r.detail)
    assert m and m.group(1) in names, r.detail
    return f"{names[m.group(1)]} ({m.group(2)[1:] if m.group(2).startswith('0') else m.group(2)})"

def larger(r):
    return "predictor" if r.lo > 0 else ("design" if r.hi < 0 else "not separable")

lines = [r"\begingroup\scriptsize\setlength{\tabcolsep}{2.5pt}",
         r"\begin{tabular}{@{}rclclcl@{}}", r"\toprule",
         r"$k$ & $G_{\mathrm{sel}}^{*}$ & best selector & $G_{\mathrm{pred}}^{*}$ & best predictor & $D^{*}$ & larger \\", r"\midrule"]
srcs = [s for s in ("ollb1", "mteb") if s in set(sy.source)]
for n, src in enumerate(srcs):
    if n: lines.append(r"\midrule")
    lines.append(rf"\multicolumn{{7}}{{@{{}}l}}{{\emph{{{common.SRC_LABEL[src]}}}}} \\")
    for k in KS:
        gs, gp, d = get(src, k, "G_sel_best"), get(src, k, "G_pred_best"), get(src, k, "D_star")
        lines.append(" & ".join([str(k), ci(gs), named(gs, SELN), ci(gp), named(gp, PREDN), ci(d), larger(d)]) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(f"{out}/T4_design_vs_predictor.tex", "w").write("\n".join(lines) + "\n")
common.write_prov(out, "T4_design_vs_predictor", "tab4_design_vs_predictor.py", [p1])
