"""Fig 2 (fig2_theory_vs_sim): does the floor predict the realised gain?
(a) predicted ratio (floor / PPI++, closed form of Prop. 1) vs simulated ratio (CalPPI / PPI++, same draws), one marker per (cell, level), coloured by data set;
(b) kappa = N/(n+N) dependence at the median level (mean for the census sets): predicted curve and simulated points for every N-sweep in floor.csv.
Reads results/floor.csv only. Writes paper/figures/fig2_theory_vs_sim.pdf (figure*, 6.75 in)."""
import sys, pathlib
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, str(pathlib.Path(__file__).parent))
import style

ROOT = pathlib.Path(__file__).resolve().parents[2]
style.apply()
f = pd.read_csv(ROOT / "results/floor.csv")
s = f[f.simulated_ratio.notna()].copy()
COL = {"acs_income": "#0072B2", "california_housing": "#D55E00", "census_income": "#009E73", "gene_expression": "#CC79A7",
       "synth_lin": "#7F7F7F", "synth_lin_het": "#6A3D9A", "census_education": "#E69F00", "census_healthcare": "#56B4E9", "galaxies": "#000000",
       "synth_tanh": "#B2182B", "synth_sq": "#C9A800", "synth_step_t5": "#5E9E00", "synth_lin_het2": "#A65628"}
NAME = {"acs_income": "ACS income", "california_housing": "California housing", "census_income": "census income",
        "gene_expression": "gene expression", "synth_lin": "synthetic linear", "synth_lin_het": "synthetic heterosc.", "census_education": "census education",
        "census_healthcare": "census health", "galaxies": "galaxies",
        "synth_tanh": "synthetic tanh", "synth_sq": "synthetic square", "synth_step_t5": "synthetic step", "synth_lin_het2": "synthetic heterosc. 2"}
unknown = set(s.dataset) - set(COL)
assert not unknown, unknown
MK = {"quantile": "D", "mean": "o"}

fig, (ax, bx) = plt.subplots(1, 2, figsize=(style.TEXT_W, 3.25), gridspec_kw={"width_ratios": [1, 1.05], "wspace": 0.38, "bottom": 0.31})
lim = (0.44, 1.1)
ax.plot(lim, lim, color="0.3", lw=0.8, zorder=1)
for (ds, est), d in s.groupby(["dataset", "estimand"]):
    ax.errorbar(d.predicted_ratio, d.simulated_ratio, yerr=[d.simulated_ratio - d.simulated_lo, d.simulated_hi - d.simulated_ratio],
                fmt=MK[est], color=COL[ds], ms=3.4 if est == "quantile" else 4, mew=0, lw=0.5, capsize=0, ls="none", alpha=0.85, zorder=2)
ax.set_xlim(lim); ax.set_ylim(lim); ax.set_aspect("equal")
ax.set_xlabel("predicted ratio, floor / PPI++")
ax.set_ylabel("simulated ratio, CalPPI / PPI++")
ax.set_title("(a) every cell and level", fontsize=8, loc="left")
# legend by data set, then by estimand
h = [plt.Line2D([], [], marker="s", ls="", color=COL[d], ms=4, mew=0) for d in COL if d in set(s.dataset)]
l = [NAME[d] for d in COL if d in set(s.dataset)]
h += [plt.Line2D([], [], marker=MK[e], ls="", color="0.4", ms=3.6, mew=0) for e in ("mean", "quantile")]
l += ["mean", "quantile"]
fig.legend(h, l, loc="lower left", ncol=5, frameon=False, handletextpad=0.1, columnspacing=0.9, labelspacing=0.2, fontsize=8, bbox_to_anchor=(0.01, 0.0))

# panel b: N-sweeps
sw = s.groupby(["dataset", "estimand", "q_or_t", "n"], dropna=False).kappa.nunique()
sw = sw[sw >= 3].reset_index()
sel = []
for (ds, est), g in sw.groupby(["dataset", "estimand"]):
    if est == "quantile":
        qs = np.sort(g.q_or_t.unique()); sel.append((ds, est, qs[np.argmin(abs(qs - 0.5))], g.n.iloc[0]))
    else:
        sel.append((ds, est, np.nan, g.n.iloc[0]))
for ds, est, q, n in sel:
    d = s[(s.dataset == ds) & (s.estimand == est) & (s.n == n)]
    if est == "quantile": d = d[np.isclose(d.q_or_t, q)]
    d = d.sort_values("kappa")
    bx.plot(d.kappa, d.predicted_ratio, color=COL[ds], lw=0.8, ls="--", zorder=1)
    bx.errorbar(d.kappa, d.simulated_ratio, yerr=[d.simulated_ratio - d.simulated_lo, d.simulated_hi - d.simulated_ratio],
                fmt=MK[est], color=COL[ds], ms=3.8, mew=0, lw=0.6, capsize=0, ls="none", zorder=2)
    print("panel b:", ds, est, q, "n=", n, "N=", sorted(d.N.astype(int)))
bx.set_xlabel(r"$\kappa = N/(n+N)$")
bx.set_ylabel("ratio to PPI++")
bx.set_title("(b) dependence on $N$ (median level, or the mean)", fontsize=8, loc="left")
bx.legend([plt.Line2D([], [], color="0.3", ls="--", lw=0.8), plt.Line2D([], [], color="0.3", marker="o", ls="", ms=3.6, mew=0)],
          ["predicted", "simulated CalPPI"], loc="lower left", frameon=False, handlelength=1.6, handletextpad=0.3, fontsize=8)
fig.savefig(ROOT / "paper/figures/fig2_theory_vs_sim.pdf")
r = np.corrcoef(s.predicted_ratio, s.simulated_ratio)[0, 1]
dq = (s.simulated_ratio - s.predicted_ratio)
print(f"pairs {len(s)} (quantile {int((s.estimand=='quantile').sum())}, mean {int((s.estimand=='mean').sum())}); corr {r:.3f}; sim-pred median {dq.median():+.3f}, max {dq.max():+.3f} at {s.loc[dq.idxmax(),'dataset']}")
