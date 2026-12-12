"""Fig 3 (fig3_quantile_headroom): CalPPI width relative to PPI++ / A* / packaged-equivalent PPI across quantile levels,
with the coverage of the arms below, per continuous-Y real set. Reads results/paired.csv, results/cells.csv (status == run only).
Usage: fig3_quantile_headroom.py [n N]  (default 200 2000). Writes paper/figures/fig3_quantile_headroom[_n<n>].pdf."""
import sys, pathlib
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import style

ROOT = pathlib.Path(__file__).resolve().parents[2]
n = int(sys.argv[1]) if len(sys.argv) > 1 else 200
N = int(sys.argv[2]) if len(sys.argv) > 2 else 2000
style.apply()
P = pd.read_csv(ROOT / "results/paired.csv")
C = pd.read_csv(ROOT / "results/cells.csv")
P = P[(P.estimand == "quantile") & (P.n == n) & (P.N == N) & (P.status == "run") & (P.method == "calppi")
      & (P.interval == style.PRIMARY_RULE)]
C = C[(C.estimand == "quantile") & (C.n == n) & (C.N == N) & (C.status == "run") & (C.interval == style.PRIMARY_RULE)]
sets = [d for d in style.CONT_SETS if d in set(P.dataset)]
missing = [d for d in style.CONT_SETS if d not in sets]
print("sets drawn:", sets, "| not in results (not drawn):", missing)
REFS = [("ppi++", "ppi++", style.PRIMARY_RULE, "-"), ("A_star", "A_star", style.PRIMARY_RULE, "-"),
        ("ppi", "ppi", style.PLAIN_RULE, ":")]
w = style.TEXT_W if n else style.COL_W
fig, axes = plt.subplots(2, len(sets), figsize=(style.TEXT_W, 3.5), sharex=True, squeeze=False,
                         gridspec_kw=dict(height_ratios=[1.25, 1], hspace=0.12, wspace=0.28))
for j, d in enumerate(sets):
    a = axes[0, j]
    for key, ref, rint, ls in REFS:
        r = P[(P.dataset == d) & (P.ref_method == ref) & (P.ref_interval == rint)].sort_values("q_or_t")
        col, mk, _ = style.METHODS[key]
        lab = {"ppi++": "vs PPI++", "A_star": "vs A*", "ppi": "vs PPI, plain rule"}[key]
        a.errorbar(r.q_or_t + {"ppi++": -0.008, "A_star": 0.0, "ppi": 0.008}[key], r.ratio_of_means,
                   yerr=[r.ratio_of_means - r.ratio_lo, r.ratio_hi - r.ratio_of_means],
                   color=col, marker=mk, ms=3.2, lw=0.9, ls=ls, capsize=1.2, elinewidth=0.6, label=lab)
        pr = r[r.is_primary == True]
        a.plot(pr.q_or_t + {"ppi++": -0.008, "A_star": 0.0, "ppi": 0.008}[key], pr.ratio_of_means, ls="none", marker="o",
               mfc="none", mec="k", ms=6.5, mew=0.7, label="primary level" if (key == "ppi++") else None)
    a.axhline(1, color="0.3", lw=0.8)
    a.set_title(style.SET_LABEL[d], fontsize=style.MIN_PT)
    a.set_ylim(0.5, 1.12)
    if j == 0:
        a.set_ylabel("CalPPI width / reference width")
    b = axes[1, j]
    for key in ["ppi++", "A_star", "calppi"]:
        r = C[(C.dataset == d) & (C.method == key)].sort_values("q_or_t")
        col, mk, _ = style.METHODS[key]
        off = {"ppi++": -0.008, "A_star": 0.0, "calppi": 0.008}[key]
        b.errorbar(r.q_or_t + off, r.coverage, yerr=[r.coverage - r.cov_lo, r.cov_hi - r.coverage],
                   color=col, marker=mk, ms=3.2, lw=0, capsize=1.2, elinewidth=0.6, label=style.LABELS[key])
    b.axhline(0.95, color="0.3", lw=0.8)
    b.set_ylim(0.88, 0.985)
    b.set_xlabel("quantile level $q$")
    if j == 0:
        b.set_ylabel("coverage")
h, l = axes[0, 0].get_legend_handles_labels()
from matplotlib.lines import Line2D
col, mk, _ = style.METHODS["calppi"]
h.append(Line2D([], [], color=col, marker=mk, ms=3.2, lw=0)); l.append("CalPPI (coverage rows)")
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, 0.945), columnspacing=1.0, handletextpad=0.3)
out = ROOT / f"paper/figures/fig3_quantile_headroom{'' if (n, N) == (200, 2000) else f'_n{n}'}.pdf"
fig.savefig(out)
print("wrote", out)
