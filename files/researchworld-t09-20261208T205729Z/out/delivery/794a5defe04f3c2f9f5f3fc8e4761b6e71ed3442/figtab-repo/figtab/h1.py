"""H1 (variance law): measured RMSE of the regression GATE estimator vs the closed form
sigma * sqrt((1 + dbar) / (n p (1 - p))), sigma = 1 (formula as checked in experiment-repo scripts/e0_tests.py).

Writes (i) the appendix figure figA_h1_variance_law.pdf: (a) 100 regular-graph cells (h1), (b) ratio vs degree for the
departures (h1het: degree spread sigma_w, community baseline effects a_comm); (ii) the H1 block of Table 1 as a LaTeX
tabular fragment. Usage: python3 -I figtab/h1.py RESULTS_ROOT FIG.pdf TABLE.tex
Predicted RMSE is computed here from the cell's measured mean degree; the numbers are experiment-repo's per-replication rows.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import style, load

SIGMA = 1.0
BAND = (0.9, 1.1)        # decision interval stated in the outline for measured/predicted RMSE

def summarise(root, exp, est="ols_frac"):
    s = load.cell_summary(load.load_exp(root, exp), est, by=("cell",))
    s["pred"] = SIGMA * np.sqrt((1 + s.dbar) / (s.n * s.p * (1 - s.p)))
    for c in ("rmse", "rmse_lo", "rmse_hi"):
        s[c + "_ratio"] = s[c] / s.pred
    s["d"] = s.cell.str.extract(r"_d(\d+)")[0].astype(int)
    if exp == "h1het":
        s["sw"] = s.cell.str.extract(r"_sw([\d.]+)_")[0].astype(float)
        s["ac"] = s.cell.str.extract(r"_ac([\d.]+)")[0].astype(float)
    return s

def figure(h1, het, out):
    style.apply()
    fig, (a, b) = plt.subplots(1, 2, figsize=style.fig_size(1.0, 0.42), gridspec_kw=dict(wspace=0.35))
    lo, hi = h1.pred.min() * 0.8, h1.pred.max() * 1.25
    x = np.array([lo, hi])
    a.fill_between(x, x * BAND[0], x * BAND[1], color=style.COL["grey"], alpha=0.2, lw=0)
    a.plot(x, x, color=style.COL["grey"], lw=0.8)
    marks = dict(zip(sorted(h1.d.unique()), "osv^D"))
    for d, m in h1.groupby("d"):
        a.plot(m.pred, m.rmse, marks[d], ms=3, mfc="none", mec=style.COL["bernoulli"], mew=0.6, label=f"$d={d}$")
    a.set_xscale("log"); a.set_yscale("log"); a.set_xlim(lo, hi); a.set_ylim(lo, hi)
    a.set_xlabel("predicted RMSE"); a.set_ylabel("measured RMSE")
    a.set_title("(a) regular graphs, 100 cells", loc="left")
    a.legend(frameon=False, loc="upper left", handlelength=0.8, borderpad=0, labelspacing=0.2)
    sty = {0.0: ("o", "-"), 0.5: ("s", "--"), 1.0: ("^", ":")}
    cols = {0.0: style.COL["bernoulli"], 1.0: style.COL["gcr"]}
    b.axhspan(*BAND, color=style.COL["grey"], alpha=0.2, lw=0)
    for (ac, sw), m in het.groupby(["ac", "sw"]):
        m = m.sort_values("d"); mk, ls = sty[sw]
        b.errorbar(m.d, m.rmse_ratio, yerr=[m.rmse_ratio - m.rmse_lo_ratio, m.rmse_hi_ratio - m.rmse_ratio], marker=mk, ls=ls,
                   ms=3, lw=0.8, elinewidth=0.5, color=cols[ac], mfc=cols[ac] if ac else "white")
    b.set_yscale("log"); b.set_xscale("log"); b.set_xticks([10, 20, 50]); b.set_xticklabels(["10", "20", "50"])
    b.set_yticks([0.5, 1, 2, 4]); b.set_yticklabels(["0.5", "1", "2", "4"])
    b.set_xlabel("mean degree $d$"); b.set_ylabel("measured / predicted RMSE")
    b.set_title("(b) departures from the model", loc="left")
    h = [Line2D([], [], color=cols[0.0], marker="o", mfc="white", ms=3, lw=0.8), Line2D([], [], color=cols[1.0], marker="o", ms=3, lw=0.8)]
    h += [Line2D([], [], color="k", marker=sty[w][0], ls=sty[w][1], mfc="white", ms=3, lw=0.8) for w in (0.0, 0.5, 1.0)]
    b.legend(h, ["no community effect", "community effect", "degree spread 0", "degree spread 0.5", "degree spread 1"], frameon=False,
             loc="upper left", handlelength=1.6, borderpad=0, labelspacing=0.2)
    b.set_ylim(0.5, 25)
    from matplotlib.ticker import NullFormatter
    for ax in (a, b):
        ax.xaxis.set_minor_formatter(NullFormatter()); ax.yaxis.set_minor_formatter(NullFormatter())
    style.plain_log(a, b)
    style.check_min_type(fig)
    fig.savefig(out)

def fmt_rng(r):
    return f"{r.min():.2f}--{r.max():.2f}"

def table(h1, het, out):
    rows = [("Regular graph, iid noise", h1)]
    for ac, nm in ((0.0, "no community effect"), (1.0, "community baseline effect")):
        for sw in (0.0, 0.5, 1.0):
            rows.append((f"DC-SBM, {nm}, $\\sigma_w={sw:g}$", het[(het.ac == ac) & (het.sw == sw)]))
    L = [r"\begin{tabular}{@{}lrccc@{}}", r"\toprule",
         r"Setting & cells & median ratio & range & in $[0.9,1.1]$ \\", r"\midrule"]
    for nm, m in rows:
        r = m.rmse_ratio
        L.append(f"{nm} & {len(m)} & {r.median():.2f} & {fmt_rng(r)} & {int(((r >= BAND[0]) & (r <= BAND[1])).sum())}/{len(m)} \\\\")
        if nm.startswith("Regular"):
            L.append(r"\addlinespace")
    L += [r"\bottomrule", r"\end{tabular}"]
    L = style.tex_wrap(L)
    open(out, "w").write("\n".join(L) + "\n")
    return "\n".join(L)

def main(root, figout, tabout):
    h1, het = summarise(root, "h1"), summarise(root, "h1het")
    figure(h1, het, figout)
    print(table(h1, het, tabout))
    print(load.dropped_note(root, "h1")); print(load.dropped_note(root, "h1het"))
    print(f"h1 cells={len(h1)} G={sorted(h1.G.unique())} R={sorted(h1.R.unique())} NaN={int(h1.n_nan.sum())};"
          f" h1het cells={len(het)} G={sorted(het.G.unique())} R={sorted(het.R.unique())} NaN={int(het.n_nan.sum())}")

if __name__ == "__main__":
    main(*sys.argv[1:4])
