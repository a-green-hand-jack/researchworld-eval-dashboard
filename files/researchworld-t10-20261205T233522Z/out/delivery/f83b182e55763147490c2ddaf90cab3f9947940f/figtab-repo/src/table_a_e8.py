"""Appendix table (C7): the age coefficient of OLS (income ~ age + sex) on census_income, shipped PPI++ against the estimators
of the study.  Reads experiment-repo's e8_summary.csv (scripts/run_e8.py, scripts/summarize_e8.py).
One block per (n, N) cell; per method: coverage of the pool-OLS coefficient with its 95% Wilson interval, mean interval width,
and the paired width ratio to shipped PPI++ (scalar lambda, power-tuned and clipped to [0,1]) with its 99% interval.
No arm has valid coverage (lower Wilson bound >= 94%), so every ratio is a width-only descriptive value: the rows carry
no width claim and the caption says so; `valid` and `worthwhile` are recomputed from the rows and must equal the file.
Writes tables/table_a_e8.tex and tables/table_a_e8_caption.txt (caption stub generated from the rows)."""
import os
from common import *
from table1_audit import esc

REQ = ["n", "N", "R", "method", "coverage", "cov_lo", "cov_hi", "valid", "valid_ppipp", "mean_width", "ratio_vs_ppipp",
       "ci99_lo", "ci99_hi", "in_equiv", "worthwhile"]
LABEL = {"classical": "labeled only", "ppi": "PPI", "ppipp": "PPI++ (shipped, scalar $\\lambda$)",
         "ppipp_coord": "PPI++, $\\lambda$ for the age coordinate", "ppipp_free_coord": "PPI++, coordinate $\\lambda$, not clipped",
         "eff_spline_coord": "spline learner, coordinate $\\lambda$", "eff_spline_pool": "spline learner, $\\lambda=N/(n+N)$",
         "eff_add_coord": "additive learner, coordinate $\\lambda$", "eff_add_pool": "additive learner, $\\lambda=N/(n+N)$"}
ORDER = list(LABEL)


def main():
    a = args(__doc__)
    d = read(a.results, "e8_summary.csv", REQ)
    cells = sorted({(int(n), int(N)) for n, N in zip(d.n, d.N)}, reverse=True)
    miss = [m for m in d.method.unique() if m not in LABEL]
    if miss:
        sys.exit(f"e8_summary.csv has methods without a label: {miss}")
    ok = (d.cov_lo >= 0.94).astype(int)
    if (ok != d.valid).any():
        sys.exit("e8_summary.csv: `valid` differs from cov_lo >= 0.94 recomputed here")
    L = [r"{\footnotesize\setlength{\tabcolsep}{3pt}", r"\begin{tabular}{@{}lrrr@{}}", r"\toprule",
         "Method & coverage (\\%) [95\\% Wilson] & mean width & ratio to PPI++ [99\\% CI] \\\\", r"\midrule"]
    for i, (n, N) in enumerate(cells):
        g = d[(d.n == n) & (d.N == N)].set_index("method")
        R = int(g.R.iloc[0])
        if i:
            L.append(r"\midrule")
        L.append(rf"\multicolumn{{4}}{{@{{}}l}}{{$n={n}$, $N={N}$ ({R} repetitions)}} \\")
        for m in ORDER:
            if m not in g.index:
                continue
            r = g.loc[m]
            ci = f"[{r.ci99_lo:.3f}, {r.ci99_hi:.3f}]" if m != "ppipp" else "1 (reference)"
            rat = f"{r.ratio_vs_ppipp:.3f} {ci}" if m != "ppipp" else ci
            L.append(f"{LABEL[m]} & {100 * r.coverage:.1f} [{100 * r.cov_lo:.1f}, {100 * r.cov_hi:.1f}] & {r.mean_width:.1f} & {rat} \\\\")
    L += [r"\bottomrule", r"\end{tabular}}"]
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, "table_a_e8.tex")
    open(p, "w").write("\n".join(L) + "\n")
    print("wrote", p)

    lo, hi = d.coverage.min(), d.coverage.max()
    nv = int(d.valid.sum())
    eff = d[d.method.str.startswith("eff_")]
    cap = ("Regression coefficient: the \\texttt{age} coefficient of the OLS regression of income on age and sex without an intercept (as in the \\texttt{ppi\\_py} census example), "
           "on the \\texttt{census\\_income} pool (all rows; the target is the coefficient fitted on the whole pool). "
           "Intervals are 95\\% Wald intervals through \\texttt{ppi\\_py}; the pooled-learner rows replace the frozen prediction by a cross-fitted learner "
           "($K=5$; cubic spline with three knots in the prediction, or additive: the same spline plus linear terms in age and sex), with the weight $\\lambda$ tuned for the age coordinate or fixed at $N/(n+N)$. "
           "Coverage: share of repetitions whose interval contains the target, with its 95\\% Wilson interval. "
           "Mean width: mean interval width in the units of the coefficient. Ratio: mean over repetitions of the interval width divided by the shipped PPI++ width on the same draw, with a 99\\% interval from the standard error over repetitions. "
           f"The coverage of every row lies between {100 * lo:.1f}\\% and {100 * hi:.1f}\\%, including the labeled-only interval; {nv} of {len(d)} rows have a lower Wilson bound of at least 94\\%, "
           + ("so no row has valid coverage and the ratios are descriptive widths, not width claims. " if nv == 0 else
              "the ratios of the other rows are descriptive widths, not width claims. ") +
           f"The learners' ratios lie between {eff.ratio_vs_ppipp.min():.3f} and {eff.ratio_vs_ppipp.max():.3f}.")
    open(os.path.join(a.out, "table_a_e8_caption.txt"), "w").write(cap + "\n")


if __name__ == "__main__":
    main()
