"""Fig 4 (fig4_crossover): quantile (median level) width of CalPPI relative to PPI++ and to A* against labelled sample size n (log axis), with coverage below.
One column per (data set, level, N) with >= 3 values of n at status == run in results/cells.csv. Band = range of the paired CalPPI/PPI++ ratio over the other levels q.
No n* is drawn (the report reads the mean-width crossing as se under-reporting, experiment-repo#10). Rows with status != run are not drawn.
Writes paper/figures/fig4_crossover.pdf (3.25 in column for <= 2 panels, else 6.75 in)."""
import sys, pathlib
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import style

ROOT = pathlib.Path(__file__).resolve().parents[2]
style.apply()
COMPACT = "--compact" in sys.argv  # one row, width ratios only, 3.25 x 2.3 in -> fig4w_width_vs_n.pdf
P = pd.read_csv(ROOT / "results/paired.csv"); C = pd.read_csv(ROOT / "results/cells.csv")
# columns requested by the report: (dataset, estimand, level); N chosen = the N with the most run values of n
WANT = [("acs_income", "quantile", 0.5), ("california_housing", "quantile", 0.5), ("gene_expression", "quantile", 0.5)]
TITLE = {"acs_income": "ACS income", "california_housing": "California housing", "gene_expression": "gene expression"}

def rule(est): return "z" if est == "mean" else style.PRIMARY_RULE
cols = []
for ds, est, q in WANT:
    c = C[(C.dataset == ds) & (C.estimand == est) & (C.method == "calppi") & (C.status == "run") & (C.interval == rule(est))]
    if est == "quantile": c = c[np.isclose(c.q_or_t, q)]
    cnt = c.groupby("N").n.nunique()
    if cnt.empty or cnt.max() < 3:
        print(f"NOT DRAWN {ds} {est} {q}: n values at status run per N = {cnt.to_dict()}"); continue
    cols.append((ds, est, q, int(cnt.idxmax())))
assert cols, "no sweep with >= 3 n"
W = style.COL_W if (len(cols) <= 2 or COMPACT) else style.TEXT_W
if COMPACT: cols = cols[:2]
if COMPACT:
    fig, axes = plt.subplots(1, len(cols), figsize=(W, 1.85), squeeze=False, gridspec_kw=dict(wspace=0.4))
else:
    fig, axes = plt.subplots(2, len(cols), figsize=(W, 3.0 if len(cols) <= 2 else 3.5), sharex="col", squeeze=False,
                             gridspec_kw=dict(height_ratios=[1.25, 1], hspace=0.12, wspace=0.5 if len(cols) <= 2 else 0.32))
LOW = [0.88 if COMPACT else 0.8]  # lower limit of the width row: lowered below so no point or band is clipped
REFS = [("ppi++", "ppi++", "vs PPI++"), ("A_star", "A_star", "vs A*")]
for j, (ds, est, q, N) in enumerate(cols):
    a = axes[0, j]; b = None if COMPACT else axes[1, j]
    sel0 = lambda D: D[(D.dataset == ds) & (D.estimand == est) & (D.N == N) & (D.status == "run") & (D.interval == rule(est))
                       & ((D.q_or_t.round(2) == q) if est == "quantile" else True)]
    done = set(sel0(C[(C.method == "calppi")]).n)  # n whose cells are complete (status run); partial n are not drawn
    sel = lambda D, **k: D[(D.dataset == ds) & (D.estimand == est) & (D.N == N) & (D.status == "run") & (D.interval == rule(est))
                          & ((D.q_or_t.round(2) == q) if est == "quantile" else True) & D.n.isin(done)]
    for key, ref, lab in REFS:
        r = sel(P[(P.method == "calppi") & (P.ref_method == ref) & (P.ref_interval == rule(est))]).sort_values("n")
        col, mk, _ = style.METHODS[key]
        LOW.append(r.ratio_lo.min())
        a.errorbar(r.n, r.ratio_of_means, yerr=[r.ratio_of_means - r.ratio_lo, r.ratio_hi - r.ratio_of_means], color=col, marker=mk,
                   ms=3.4, lw=0.9, capsize=1.2, elinewidth=0.6, label=lab)
    Pq = P[(P.dataset == ds) & (P.estimand == est) & (P.N == N) & (P.status == "run") & (P.interval == rule(est)) & (P.method == "calppi")
           & (P.ref_method == "ppi++") & (P.ref_interval == rule(est)) & P.n.isin(done) & ~np.isclose(P.q_or_t, q)]
    g = Pq.groupby("n").ratio_of_means.agg(["min", "max"]).sort_index()
    if len(g): LOW.append(g["min"].min())
    a.fill_between(g.index, g["min"], g["max"], color=style.METHODS["ppi++"][0], alpha=0.15, lw=0)
    a.axhline(1, color="0.3", lw=0.8)
    a.set_xscale("log")
    a.set_title(f"{TITLE[ds]}\n$q{{=}}{q}$, $N{{=}}{N}$", fontsize=style.MIN_PT, linespacing=1.1)
    if j == 0: a.set_ylabel("CalPPI width ratio" if COMPACT else "CalPPI width / reference width")
    if COMPACT: a.set_xlabel("labelled sample size $n$"); continue
    for key in ["ppi++", "A_star", "calppi"]:
        r = sel(C[C.method == key]).sort_values("n")
        col, mk, _ = style.METHODS[key]
        b.errorbar(r.n, r.coverage, yerr=[r.coverage - r.cov_lo, r.cov_hi - r.coverage], color=col, marker=mk, ms=3.4, lw=0.7, capsize=1.2, elinewidth=0.6)
    b.axhline(0.95, color="0.3", lw=0.8); b.set_xscale("log"); b.set_ylim(0.80, 0.99)
    b.set_xlabel("labelled sample size $n$")
    if j == 0: b.set_ylabel("coverage")
ylo = np.floor((min(LOW) - 0.02) / 0.05) * 0.05 if min(LOW) < LOW[0] + 0.02 else LOW[0]
for a in axes[0]: a.set_ylim(ylo, 1.2)
print("width-row y lower limit", ylo)
h = [Line2D([], [], color=style.METHODS[k][0], marker=style.METHODS[k][1], ms=3.4, lw=0.9) for k in ("ppi++", "A_star")]
l = ["width, CalPPI vs PPI++", "width, CalPPI vs A*"]
h.append(plt.Rectangle((0, 0), 1, 1, color=style.METHODS["ppi++"][0], alpha=0.15, lw=0)); l.append("other $q$, vs PPI++")
h += [Line2D([], [], color=style.METHODS[k][0], marker=style.METHODS[k][1], ms=3.4, lw=0) for k in ("ppi++", "A_star", "calppi")]
l += ["coverage PPI++", "coverage A*", "coverage CalPPI"]
if COMPACT: h, l = h[:3], ["vs PPI++", "vs A*", "other $q$, vs PPI++"]
fig.legend(h, l, loc="upper center", ncol=3 if COMPACT else (2 if len(cols) <= 2 else 4), frameon=False, bbox_to_anchor=(0.5, -0.075 if COMPACT else 0.0), handletextpad=0.3, columnspacing=0.8, fontsize=8)
fig.savefig(ROOT / ("paper/figures/fig4w_width_vs_n.pdf" if COMPACT else "paper/figures/fig4_crossover.pdf"))
