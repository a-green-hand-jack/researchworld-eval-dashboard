"""Table 2 (K7 ablation grid, strongest-10% hold-out) and Table A2 (same, random hold-out): stratified design vs regression estimator
on the same covariate and budget, isotonic smoothing, covariate variants, number of strata. Reads ablation_grid.csv."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I drops the script dir
import common

data_dir, out_dir = sys.argv[1], sys.argv[2]
a = common.read(data_dir, "ablation_grid.csv")
GROUPS = [
    ("All-source solve rate", [("Regression estimator", "reg:s"), ("Post-stratified", "post:s"),
                               ("Post-strat. + isotonic", "postiso:s"), ("Stratified design", "pre:s")]),
    ("Frontier solve rate, strongest 20\\% of sources", [("Regression estimator", "reg:sf"), ("Post-stratified", "post:sf"),
                               ("Post-strat. + isotonic", "postiso:sf"), ("Stratified design", "pre:sf")]),
    ("Frontier solve rate, strongest 10\\%", [("Regression estimator", "reg:sf10"), ("Stratified design", "pre:sf10")]),
    ("Frontier solve rate, strongest 40\\%", [("Regression estimator", "reg:sf40"), ("Stratified design", "pre:sf40")]),
    ("Organisation-deduplicated solve rate", [("Regression estimator", "reg:sd"), ("Post-stratified", "post:sd"),
                               ("Stratified design", "pre:sd")]),
    ("Number of strata $K$, frontier 20\\% (default $K=n/5$ above)", [
        ("Stratified, $K=n/2$", "pre:sf:2"), ("Stratified, $K=n/10$", "pre:sf:10"),
        ("Post-strat., $K=n/2$", "post:sf:2"), ("Post-strat., $K=n/10$", "post:sf:10"),
        ("Post-strat.+iso., $K=n/2$", "postiso:sf:2"), ("Post-strat.+iso., $K=n/10$", "postiso:sf:10")]),
]
HEAD = (r"{\scriptsize\setlength{\tabcolsep}{1pt}" "\n" r"\begin{tabular}{@{}l@{\hspace{1pt}}c@{\hspace{4pt}}cc@{\hspace{7pt}}c@{\hspace{4pt}}cc@{}}" "\n" r"\toprule" "\n"
        r" & \multicolumn{3}{c}{$n=50$} & \multicolumn{3}{c}{$n=100$} \\" "\n"
        r"\cmidrule(lr){2-4}\cmidrule(lr){5-7}" "\n"
        r"Estimator & MAE & Ratio [95\% CI] & $\Delta$ [95\% CI]$^\dagger$ & MAE & Ratio [95\% CI] & $\Delta$ [95\% CI]$^\dagger$ \\" "\n" r"\midrule" "\n")


def pm(x):  # signed number with typeset minus, no negative zero
    x = round(float(x), 2) + 0.0
    return ("$-$" if x < 0 else "") + f"{abs(x):.2f}"


def pmz(x):
    x = round(float(x), 2) + 0.0
    return ("$-$" if x < 0 else "") + lz(abs(x))


def lz(x):  # drop the leading zero of a bounded quantity (CI limits)
    return f"{x:.2f}".lstrip("0") if abs(x) < 1 else f"{x:.2f}"


def cells(g, method, n):
    r = g[(g.method == method) & (g.n == n)].iloc[0]
    m = f"{r.mae:.2f}"
    c = f"{r.ratio_to_random:.2f} [{lz(r.ratio_lo)}, {lz(r.ratio_hi)}]"
    if method.startswith("reg:"):
        return [m, c, "--"]
    return [m, c, f"{pm(r.diff_vs_regression_same_cov)} [{pmz(r.diff_vs_regression_same_cov_lo)}, {pmz(r.diff_vs_regression_same_cov_hi)}]"]


def table(regime):
    g = a[a.regime == regime]
    nm = int(g.n_test_models.iloc[0])
    s = HEAD
    for i, (title, rows) in enumerate(GROUPS):
        s += r"\multicolumn{7}{@{}l}{\textit{" + title + r"}} \\" + "\n"
        for lab, m in rows:
            s += " & ".join([lab] + cells(g, m, 50) + cells(g, m, 100)) + r" \\" + "\n"
        if i < len(GROUPS) - 1: s += r"\midrule" + "\n"
    return s + r"\bottomrule" "\n" r"\end{tabular}}" "\n", nm


os.makedirs(out_dir, exist_ok=True)
for regime, fn, who in (("R1 top-10%", "table2_ablation.tex", "strongest-10% hold-out"), ("R0 random", "tableA2_ablation_random.tex", "random hold-out")):
    t, nm = table(regime)
    path = os.path.join(out_dir, fn)
    open(path, "w").write(t)
    common.write_provenance(path, data_dir, ["ablation_grid.csv"],
        subset=f"{who} ({regime}), 7 Open LLM matrices, all test models of the regime ({nm} incl. any degenerate), ablation draws (separate from the main run's draws), organisation-only bootstrap CI; "
               "Delta = MAE of the estimator minus MAE of the regression estimator on the same covariate, in score points, negative = better than regression",
        script="src/tables_ablation.py",
        note="MAE = equal-weight mean over the 7 benchmarks of the per-benchmark MAE, in score points; Ratio = that MAE over the random-sample mean's on the same pooling (ratio of equal-weight mean MAEs, not the mean of per-benchmark ratios of Table 1). Set in \\scriptsize. Stratified + isotonic rows omitted: identical to the unsmoothed design (diff_vs_unsmoothed < 2e-4 points). Ratios differ from Table 1 for the same method by Monte-Carlo variation of draws.")
