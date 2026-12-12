"""Table 3 (claim H6: do exposure-diversified cluster designs and richer fits remove the extrapolation error?).
For each estimator and cluster count K: RMSE ratio of graph-cluster randomisation (GCR) to Bernoulli, of diversified GCR to
Bernoulli, and of diversified to plain GCR, each a geometric mean over the 12 cells (4 responses x p in {0.2, 0.5, 0.8}) of the
`h6` grid, with a 95% interval from the graph-draw SE of log MSE (delta method; the 12 cells are independent, so the log ratios
are averaged and their variances added). Same K and same expected treated share in the compared designs.
Uses `results/raw/h6`. The script prints the ratio of the geometric means reproduced from experiment-repo's
`results/summary/h6_cells.csv` for a cross-check (GCR / Bernoulli).
Usage: python3 -I figtab/tab3_remedies.py RESULTS_RAW_ROOT OUT.tex
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import load, style

EST = [("ols_frac", "OLS, fraction"), ("ols_quad", "OLS, frac. + quad."), ("lasso", "lasso"), ("oracle", "oracle")]

def logmse(df, est):
    s = load.cell_summary(df, est, by=("mech", "p", "kind", "nc"))
    s["lm"] = np.log(s.mse); s["lv"] = (s.mse_se / s.mse) ** 2
    return s

def geo(a, b):
    """Geometric mean over cells of RMSE_a / RMSE_b with 95% interval (delta method); a, b indexed by (mech, p)."""
    lr = 0.5 * (a.lm - b.lm); v = 0.25 * (a.lv + b.lv)
    m = lr.mean(); se = np.sqrt(v.sum()) / len(lr)
    return np.exp(m), np.exp(m - 1.96 * se), np.exp(m + 1.96 * se), len(lr)

def main(root, out):
    df = load.load_exp(root, "h6")
    L = [r"\begin{tabular}{@{}llccc@{}}", r"\toprule",
         r"Estimator & $K$ & GCR / Bern. & div. GCR / Bern. & div. GCR / GCR \\", r"\midrule"]
    nan = 0; cells = 0; chk = []
    for e, nm in EST:
        s = logmse(df, e); nan += int(s.n_nan.sum())
        bern = s[s.kind == "bern"].set_index(["mech", "p"])
        for K in (25, 50):
            g = s[(s.kind == "gcr") & (s.nc == K)].set_index(["mech", "p"])
            d = s[(s.kind == "gcr_div") & (s.nc == K)].set_index(["mech", "p"])
            r1, r2, r3 = geo(g, bern), geo(d, bern), geo(d, g)
            cells = max(cells, r1[3])
            f = lambda r: f"{r[0]:.2f} [{r[1]:.2f}, {r[2]:.2f}]"
            L.append(f"{nm if K == 25 else ''} & {K} & {f(r1)} & {f(r2)} & {f(r3)} \\\\")
            chk.append((e, K, r1[0]))
        if e != EST[-1][0]:
            L.append(r"\addlinespace")
    L += [r"\bottomrule", r"\end{tabular}"]
    L = style.tex_wrap(L)
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    ref = pd.read_csv(os.path.join(root, "..", "summary", "h6_cells.csv"))
    for e, K, v in chk:
        r = ref[(ref.est == e) & (ref.design == "gcr") & (ref.kc == K)].rmse_ratio_vs_bern
        print(f"check {e} K={K}: table {v:.3f} vs geometric mean of experiment-repo ratios {np.exp(np.log(r).mean()):.3f}")
    print(load.dropped_note(root, "h6"))
    print(f"cells per entry={cells} G={sorted(df.groupby('cell').gi.nunique().unique())} R={sorted(df.groupby('cell').rep.nunique().unique())} NaN replications={nan}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
