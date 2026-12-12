"""Table 1, block B (question: how accurate is regression GATE estimation, against its controls and baselines?).
RMSE / direct effect of each estimator at treated share p = 0.2 with model-based (iid) noise, on the `h3` grid
(one SBM-family graph per draw, n and mean degree as in the grid; see experiment-repo), for four responses and two designs
(Bernoulli, graph-cluster). Rows: DiM (naive), OLS on count / fraction / fraction + degree / fraction + quadratic, oracle
(true response). Last rows: coverage of the nominal 95% interval of OLS (fraction) with the HC1 sandwich and with the
graph-cluster bootstrap.
Uncertainty: graph-draw level (graph, assignment and noise layers inside); the largest 95% half-width of any RMSE entry and of any
coverage entry is written into the .tex as a comment and printed. Complete randomisation is not shown; its largest RMSE
difference from Bernoulli over the cells is printed.
Usage: python3 -I figtab/tab1_baselines.py RESULTS_RAW_ROOT OUT.tex
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
from scipy import stats
import load, style

P = 0.2
MECH = [("linear", "linear"), ("mild_convex", "mild convex"), ("convex", "convex"), ("thr", "threshold")]
DES = [("bern", "Bernoulli"), ("gcr", "graph-cluster")]
EST = [("dim", "difference in means"), ("ols_cnt", "OLS, count"), ("ols_frac", "OLS, fraction"),
       ("ols_deg", "OLS, frac. + degree"), ("ols_quad", "OLS, frac. + quad."), ("oracle", "oracle")]

def cover(g, se):
    """Coverage of tau_hat +/- 1.96 se with a t-interval over graph-draw means."""
    ok = ((g.ols_frac - g.truth).abs() <= 1.96 * g[se]).astype(float)
    gm = ok.groupby(g.gi).mean(); G = len(gm)
    return gm.mean(), stats.t.ppf(0.975, G - 1) * gm.std(ddof=1) / np.sqrt(G), G

def main(root, out):
    df = load.load_exp(root, "h3")
    df = df[(df.p == P) & (df.regime == "model") & df.mech.isin([m for m, _ in MECH]) & df.kind.isin(["bern", "gcr", "complete"])]
    cells = {}
    for (mech, kind), g in df.groupby(["mech", "kind"]):
        assert g.cell.nunique() == 1
        cells[(mech, kind)] = g
    res, hw_rmse, hw_cov, nan = {}, [], [], 0
    for (mech, kind), g in cells.items():
        for e, _ in EST:
            s = load.cell_summary(g, e, by=("cell",)).iloc[0]
            res[(e, mech, kind)] = s.rmse; hw_rmse.append(max(s.rmse - s.rmse_lo, s.rmse_hi - s.rmse)); nan += s.n_nan
        for se in ("se_hc", "se_cb"):
            c, h, G = cover(g, se); res[(se, mech, kind)] = c; hw_cov.append(h)
    # complete randomisation vs Bernoulli: same RMSE within the interval
    gap = [abs(res[(e, m, "complete")] - res[(e, m, "bern")]) for e, _ in EST for m, _ in MECH]
    L = [f"% h3, p={P}, model-based noise; largest 95% half-width over entries: RMSE {max(hw_rmse):.3f}, coverage {max(hw_cov):.3f} (graph-draw t-interval)",
         r"\begin{tabular}{@{}l" + "cccc" * len(DES) + r"@{}}", r"\toprule",
         " & " + " & ".join(r"\multicolumn{4}{c}{" + n + "}" for _, n in DES) + r" \\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}",
         r"\textbf{RMSE} & " + " & ".join(n for _ in DES for _, n in MECH) + r" \\", r"\midrule"]
    for e, nm in EST:
        L.append(nm + " & " + " & ".join(f"{res[(e, m, k)]:.2f}" for k, _ in DES for m, _ in MECH) + r" \\")
    L += [r"\midrule", r"\textbf{95\% coverage (\%)} & \multicolumn{8}{c}{OLS, fraction} \\"]
    for se, nm in (("se_hc", "HC1 sandwich"), ("se_cb", "cluster bootstrap")):
        L.append(nm + " & " + " & ".join(f"{100 * res[(se, m, k)]:.0f}" for k, _ in DES for m, _ in MECH) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    L = style.tex_wrap(L)
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    print(load.dropped_note(root, "h3", [g.cell.iloc[0] for g in cells.values()]))
    G = sorted({int(g.gi.nunique()) for g in cells.values()}); R = sorted({int(g.rep.nunique()) for g in cells.values()})
    print(f"cells={len(cells)} G={G} R={R} NaN replications={nan}; largest 95% half-width RMSE={max(hw_rmse):.3f}, coverage={max(hw_cov):.3f};"
          f" max |complete - Bernoulli| RMSE={max(gap):.3f}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
