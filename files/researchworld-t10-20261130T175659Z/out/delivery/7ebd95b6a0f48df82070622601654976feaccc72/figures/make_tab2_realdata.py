"""Table 2 (C2, C5): real-data coverage and width at fixed (n, N), f-only information set, Wald intervals.
Coverage (%): italic when the Monte Carlo interval excludes 0.95 (not ranked). Width ratio vs PPI++ (ppi-python), paired on
identical draws; in parentheses when the cell does not cover (not ranked); bold when narrower by more than the 2% margin
among covering cells. Finite-population demonstration cells (fp_demo, N marked) are never ranked: ratios in parentheses. Reads code/results/coverage_width.csv; writes tab2_realdata.tex (tabular only)."""
import os, sys
import numpy as np, pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "code", "results", "coverage_width.csv")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "tab2_realdata.tex")
N_LAB = 100
N_SHOW = (100, 1000)   # N/n = 1 and 10 (the grid also has N/n = 3, 100; those go to the appendix)
METHODS = [("classical", "Lab."), ("ppi", "PPI"), ("ppipp", "PPI++"), ("poststrat_ppi", "Post."), ("isotonic_xfit", "Iso.")]
ORDER = ["forest", "galaxies", "alphafold", "gene_expression", "census_income", "census_healthcare",
         "census_education", "ballots", "plankton"]
NAME = {"gene_expression": "gene expression", "census_income": "census income",
        "census_healthcare": "census healthcare", "census_education": "census education"}

c = pd.read_csv(src)
c = c[(c.experiment == "E3") & (c.interval_type == "wald") & (c.info_set == "f") & (c.n == N_LAB)]
c = c[c.method.isin([m for m, _ in METHODS])]
rows, stats = [], dict(n_ratio=0, narrower=0, halfmax=0.0)
for ds in ORDER:
    g = c[c.dataset == ds]
    for N in [x for x in sorted(g.N.unique()) if x in N_SHOW]:
        h = g[g.N == N].set_index("method")
        cov, rat = [], []
        for m, _ in METHODS:
            r = h.loc[m]
            fp = bool(r.fp_demo)    # finite-population demonstration ((n+N)/pool > 0.05): width shown, never ranked
            ok = bool(r.cov_ok) and not fp
            v = f"{100 * r.coverage:.1f}"
            cov.append(v if (ok or fp and r.cov_ok) else f"\\textit{{{v}}}")
            if m == "ppipp":
                rat.append("1")
            else:
                v = f"{r.width_ratio_vs_ppipp:.3f}"
                if ok and r.width_ratio_hi < 1 - 0.02:
                    v = f"\\textbf{{{v}}}"; stats["narrower"] += 1
                rat.append(v if ok else f"({v})")
                stats["halfmax"] = max(stats["halfmax"], (r.width_ratio_hi - r.width_ratio_lo) / 2)
        rows.append((NAME.get(ds, ds), f"{int(N)}$^\\dagger$" if fp else f"{int(N)}", cov, rat))

k = len(METHODS)
L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{3.4pt}", r"\begin{tabular}{@{}lr" + "c" * k + "c" * k + r"@{}}", r"\toprule",
     rf" & & \multicolumn{{{k}}}{{c}}{{coverage (\%)}} & \multicolumn{{{k}}}{{c}}{{width ratio vs PPI++}} \\",
     rf"\cmidrule(lr){{3-{2 + k}}}\cmidrule(lr){{{3 + k}-{2 + 2 * k}}}",
     "Data & $N$ & " + " & ".join(l for _, l in METHODS) + " & " + " & ".join(l for _, l in METHODS) + r" \\", r"\midrule"]
prev = None
for nm, N, cov, rat in rows:
    if prev is not None and nm != prev: L.append(r"\addlinespace[1pt]")
    L.append(f"{nm if nm != prev else ''} & {N} & " + " & ".join(cov) + " & " + " & ".join(rat) + r" \\")
    prev = nm
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(out, "w").write("\n".join(L) + "\n")
print("wrote", out, stats)
