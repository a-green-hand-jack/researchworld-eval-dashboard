"""Table 1 (C2): population ceiling per dataset x information set, from code/results/headroom_screen.csv.
Writes figures/tab1_headroom.tex (a tabular only: the table environment, caption and label belong to paper-repo).
Usage: python3 make_tab1_headroom.py [headroom_screen.csv] [out.tex]"""
import os, sys
import numpy as np, pandas as pd

here = os.path.dirname(os.path.abspath(__file__))
src = sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "code", "results", "headroom_screen.csv")
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(here, "tab1_headroom.tex")

PRIMARY = {"isotonic": "iso", "GBM(f,X)": "GBM", "affine(binary f)": "affine"}
ORDER = ["forest", "galaxies", "alphafold", "gene_expression", "census_income",
         "census_healthcare", "census_education", "ballots", "plankton"]
NAME = {"gene_expression": "gene expression", "census_income": "census income",
        "census_healthcare": "census healthcare", "census_education": "census education"}
FTYPE_BINARY = {"ballots", "plankton"}          # E0: f takes two values, so f-only D = 0 by construction

d = pd.read_csv(src)
d = d[d.calibrator.isin(PRIMARY)]
assert set(d.dataset) == set(ORDER), set(d.dataset) ^ set(ORDER)

def pct(x): return f"{100 * x:.2f}".replace("-", "$-$")
def w(r):   # maximal width reduction in % (= 100 (1 - width ratio)); the CI ends swap
    return f"{100 * (1 - r.width_ratio_ceiling):.2f} [{100 * (1 - r.width_ratio_ceiling_hi):.2f}, {100 * (1 - r.width_ratio_ceiling_lo):.2f}]"

rows = []
for ds in ORDER:
    for info in ["f", "f+X"]:
        g = d[(d.dataset == ds) & (d.info_set == info)]
        if g.empty: continue
        cal = PRIMARY[g.calibrator.iloc[0]]
        at = {n: g[g.N_over_n == n].iloc[0] for n in (10, np.inf)}
        r = at[10]
        if ds in FTYPE_BINARY:
            dcell, w10, winf = "0 (binary $f$)", "0", "0"
        else:
            dcell = f"{pct(r.ratio_D_over_EVar)} [{pct(r.ratio_D_over_EVar_lo)}, {pct(r.ratio_D_over_EVar_hi)}]"
            w10, winf = w(at[10]), w(at[np.inf])
        rows.append((NAME.get(ds, ds), ("$f$" if info == "f" else "$f{+}X$") + ", " + cal,
                      "bin" if r.y_type == "binary" else "score", f"{int(r.n_pool):,}".replace(",", "\\,"),
                     dcell, w10, winf))

L = [r"\begingroup\footnotesize\setlength{\tabcolsep}{2.8pt}", r"\begin{tabular}{@{}lllrccc@{}}", r"\toprule",
     r" \textbf{(a)} & & & & $\hat D/\mathrm{E}\,\mathrm{Var}(Y\!\mid\! S)$ (\%) & \multicolumn{2}{c}{max.\ width reduction (\%)} \\",
     r"\cmidrule(lr){6-7}",
     r"Data & Input, cal. & $Y$ & pool $M$ & [95\% CI] & $N/n=10$ & $N/n=\infty$ \\", r"\midrule"]
prev = None
for nm, info, y, M, dc, a, b in rows:
    show = nm if nm != prev else ""
    if prev is not None and nm != prev: L.append(r"\addlinespace[1pt]")
    L.append(f"{show} & {info} & {y} & {M} & {dc} & {a} & {b} \\\\")
    prev = nm
L += [r"\bottomrule", r"\end{tabular}", r"\endgroup"]
open(out, "w").write("\n".join(L) + "\n")
print("wrote", out)
