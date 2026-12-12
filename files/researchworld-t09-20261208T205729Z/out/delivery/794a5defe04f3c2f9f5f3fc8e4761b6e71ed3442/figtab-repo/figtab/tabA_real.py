"""Appendix table: the two real graphs (Stanford3, n=11586 after dropping degree-0 units, mean degree 98; ego-Facebook, n=4039,
mean degree 44; as prepared by experiment-repo), four designs, RMSE / direct effect of each estimator.
Two blocks: (convex response, p = 0.2), where extrapolation is hardest, and (linear response, p = 0.5), a benign control.
Each graph is a single fixed graph, so the interval has only the assignment-and-noise layer: the 95% half-width of an RMSE
entry is 1.96 * SE(MSE) / (2 * RMSE) over replications (delta method), and the largest over all entries is printed
and written into the .tex as a comment. Superscript = number of valid replications when below the run size R (an estimate
is undefined when the effective sample size of an arm is below 10 for Hajek, or a design drew no treated or no control
unit); `n/e` = not estimable in any replication.
Usage: python3 -I figtab/tabA_real.py RESULTS_RAW_ROOT OUT.tex
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import load, style

GRAPHS = [("stanford3", "Stanford3"), ("ego", "ego-Facebook")]
DES = [("bern", "Bern."), ("complete", "Compl."), ("gcr", "GCR"), ("gcr_div", "Div. GCR")]
EST = [("dim", "diff. in means"), ("hajek_full", "H\\'ajek"), ("ols_frac", "OLS, fraction"),
       ("ols_deg", "OLS, frac. + degree"), ("ols_quad", "OLS, fraction + quad."), ("lasso", "lasso"),
       ("gbm", "boosting"), ("oracle", "oracle")]
BLOCKS = [("convex", 0.2, "convex response, $p=0.2$"), ("linear", 0.5, "linear response, $p=0.5$")]

def entry(g, est):
    e = (g[est] - g.truth).dropna()
    R = int(g.R.iloc[0])
    if len(e) == 0:
        return "n/e", 0.0, 0
    rmse = np.sqrt((e ** 2).mean()); hw = 1.96 * (e ** 2).std(ddof=1) / np.sqrt(len(e)) / (2 * rmse) if len(e) > 1 else np.nan
    s = f"{rmse:.2f}" + (f"$^{{{len(e)}}}$" if len(e) < R else "")
    return s, hw, len(e)

def main(root, out):
    df = load.load_exp(root, "real")
    L = [None, r"\begin{tabular}{@{}l" + "cccc" * len(GRAPHS) + r"@{}}", r"\toprule",
         " & " + " & ".join(r"\multicolumn{4}{c}{" + n + "}" for _, n in GRAPHS) + r" \\",
         r"\cmidrule(lr){2-5}\cmidrule(lr){6-9}", " & " + " & ".join(n for _ in GRAPHS for _, n in DES) + r" \\"]
    hws, nan, used = [], 0, set()
    for mech, p, title in BLOCKS:
        L += [r"\midrule", r"\multicolumn{9}{@{}l}{\textbf{" + title + "}} \\\\"]
        sub = {(gr, k): df[(df.fam == gr) & (df.kind == k) & (df.mech == mech) & (df.p == p)] for gr, _ in GRAPHS for k, _ in DES}
        used |= {c for s in sub.values() for c in s.cell.unique()}
        assert all(s.cell.nunique() == 1 for s in sub.values()), "expected one cell per graph, design, mech, p"
        for e, nm in EST:
            cs = []
            for gr, _ in GRAPHS:
                for k, _ in DES:
                    s, hw, _n = entry(sub[(gr, k)], e); cs.append(s); hws.append(hw)
            L.append(nm + " & " + " & ".join(cs) + r" \\")
        for lab, f in (("support-gap distance", lambda g: g.gap_dist.mean()), ):
            L.append(lab + " & " + " & ".join(f"{f(sub[(gr, k)]):.2f}" for gr, _ in GRAPHS for k, _ in DES) + r" \\")
        ok = {key: ((g.ols_frac - g.truth).abs() <= 1.96 * g.se_hc).dropna() for key, g in sub.items()}
        L.append(r"OLS, fraction: HC1 coverage (\%) & " + " & ".join(f"{100 * ok[(gr, k)].mean():.0f}" for gr, _ in GRAPHS for k, _ in DES) + r" \\")
        nan += sum(int(s[e].isna().sum()) for s in sub.values() for e, _ in EST)
    L += [r"\bottomrule", r"\end{tabular}"]
    L[0] = f"% real graphs; one fixed graph each; largest 95% half-width of an RMSE entry {np.nanmax(hws):.3f} (assignment-and-noise layer only)"
    L = style.tex_wrap(L, sep=2)
    open(out, "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    print(load.dropped_note(root, "real", sorted(used)))
    print(f"cells={len(BLOCKS) * len(GRAPHS) * len(DES)} G={sorted(df.groupby('cell').gi.nunique().unique())} R={sorted(df.groupby('cell').rep.nunique().unique())}"
          f" undefined estimates (NaN) = {nan}; largest 95% half-width = {np.nanmax(hws):.3f}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
