"""Figures 1-4 and LaTeX tables from results/summary_*.csv, results/profile.csv, results/hypotheses_H1_cells.csv.
Outputs paper/figs/*.pdf and paper/tables/*.tex.  Run after analyze.py and hypotheses.py."""
import numpy as np, pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42, "axes.grid": True, "grid.alpha": 0.25, "grid.linewidth": 0.5})
G1 = pd.read_csv("/work/results/summary_G1.csv"); G2 = pd.read_csv("/work/results/summary_G2.csv")
prof = pd.read_csv("/work/results/profile.csv").set_index("source")
OI = dict(blue="#0072B2", orange="#E69F00", green="#009E73", verm="#D55E00", purple="#CC79A7", sky="#56B4E9", black="#222222", grey="#888888")
STY = {"cal_iso": (OI["blue"], "-", "o", "cross-fit isotonic (ours)"), "cal_poly3": (OI["green"], "--", "s", "cross-fit cubic"),
       "strat5": (OI["orange"], ":", "^", "post-stratified PPI (5)"), "oracle": (OI["grey"], "-.", None, "oracle calibration"),
       "ppipp": (OI["black"], "-", "D", "PPI++"), "classical": (OI["verm"], "-", "v", "classical"), "ppi": (OI["purple"], "-", "x", "PPI ($\\lambda$=1)"),
       "cal_iso_insample": (OI["sky"], "--", "P", "isotonic, no cross-fit")}
LABEL = {"synB_b2": "synth. binary (b=2)", "synG_c1": "synth. Gaussian, non-monotone (c=1)", "galaxies@oc3": "galaxies, over-confident f",
         "gene_expression@exp": "gene expr., convex-distorted f", "housing_bal": "housing, class-balanced clf", "wine_xfer": "wine, red$\\to$white",
         "galaxies": "galaxies (stock)", "alphafold": "alphafold (stock)", "census_income": "census income (stock)", "forest": "forest (stock)",
         "plankton": "plankton, binary f", "gene_expression": "gene expression (stock)", "housing_reg": "housing, regional GBM",
         "synB_b1": "synth. binary, calibrated", "synG_c0": "synth. Gaussian, linear", "census_healthcare": "census healthcare (stock)"}

def rstar(src, n, N):
    r = prof.loc[src]; eta2 = r.eta2 if (src.startswith("syn") or pd.isna(r.get("eta2_cv"))) else r.eta2_cv
    w = N / (N + n); return np.sqrt((1 - w * eta2) / (1 - w * r.rho2))

# ------------------------------------------------ Fig 1: observed oracle/PPI++ ratio vs r*
h1 = pd.read_csv("/work/results/hypotheses_H1_cells.csv")
grp = lambda s: ("synthetic" if s.startswith("syn") else "distorted real f" if "@" in s else "trained predictor" if s in ("housing_bal", "housing_reg", "wine_xfer")
                 else "stock real f")
h1["group"] = h1.source.map(grp)
fig, ax = plt.subplots(figsize=(3.3, 3.1))
for (g, c, m) in [("synthetic", OI["blue"], "o"), ("distorted real f", OI["orange"], "s"), ("trained predictor", OI["green"], "^"), ("stock real f", OI["verm"], "D")]:
    d = h1[h1.group == g]; ax.scatter(d.rstar, d.obs, s=12, c=c, marker=m, label=f"{g} ({len(d)})", alpha=0.8, linewidths=0)
lim = [h1[["obs", "rstar"]].min().min() - 0.02, 1.02]
ax.plot(lim, lim, "k-", lw=0.8); ax.fill_between(lim, [l - 0.01 for l in lim], [l + 0.01 for l in lim], color="k", alpha=0.08, lw=0)
ax.set_xlabel("predicted ratio $r^*$ (theory)"); ax.set_ylabel("observed width ratio, oracle / PPI++"); ax.legend(frameon=False, loc="upper left")
ax.set_xlim(lim); ax.set_ylim(lim); fig.tight_layout(); fig.savefig("/work/paper/figs/fig1_theory_vs_obs.pdf"); plt.close(fig)

# ------------------------------------------------ Fig 2: width ratio vs n
panels = ["synB_b2", "synG_c1", "galaxies@oc3", "gene_expression@exp", "housing_bal", "wine_xfer", "galaxies", "alphafold", "census_income", "forest", "plankton", "synG_c0"]
fig, axs = plt.subplots(3, 4, figsize=(7.0, 4.9), sharex=True)
for ax, s in zip(axs.ravel(), panels):
    d = G1[(G1.source == s) & (G1.N == 5000)]
    for m in ["strat5", "cal_poly3", "cal_iso", "oracle"]:
        dm = d[d.method == m].sort_values("n"); c, ls, mk, lab = STY[m]
        ax.plot(dm.n, dm.ratio, color=c, ls=ls, marker=mk, ms=3, lw=1, label=lab)
        if m in ("cal_iso", "strat5"): ax.fill_between(dm.n, dm.ratio_lo, dm.ratio_hi, color=c, alpha=0.25, lw=0)
    ax.plot(d[d.method == "oracle"].sort_values("n").n, [rstar(s, n, 5000) for n in d[d.method == "oracle"].sort_values("n").n], color="k", lw=0.7, ls=(0, (1, 1)), label="theory $r^*$")
    ax.axhline(1, color="k", lw=0.5); ax.set_xscale("log"); ax.set_title(LABEL[s], fontsize=7)
    ymin = min(0.9, d[d.method.isin(["cal_iso", "oracle"])].ratio.min() - 0.02); ax.set_ylim(ymin, max(1.06, d[d.method.isin(["cal_iso", "strat5"])].ratio.max() + 0.01))
for ax in axs[-1]: ax.set_xlabel("labeled size $n$")
for ax in axs[:, 0]: ax.set_ylabel("width / PPI++ width")
h, l = axs[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=5, frameon=False)
fig.tight_layout(rect=(0, 0.05, 1, 1)); fig.savefig("/work/paper/figs/fig2_ratio_vs_n.pdf"); plt.close(fig)

# ------------------------------------------------ Fig 3: coverage vs n
panels3 = ["synB_b2", "synG_c1", "galaxies@oc3", "gene_expression@exp", "forest", "census_income"]
fig, axs = plt.subplots(2, 3, figsize=(7.0, 3.6), sharex=True)
for ax, s in zip(axs.ravel(), panels3):
    d = G1[(G1.source == s) & (G1.N == 5000)]
    for k, m in enumerate(["classical", "ppipp", "strat5", "cal_iso", "cal_iso_insample"]):
        dm = d[d.method == m].sort_values("n"); c, ls, mk, lab = STY[m]
        x = dm.n * (1 + 0.04 * (k - 2))
        ax.errorbar(x, dm.coverage, yerr=[dm.coverage - dm.cov_lo, dm.cov_hi - dm.coverage], color=c, marker=mk, ms=3, lw=0.8, capsize=0, label=lab)
    ax.axhline(0.95, color="k", lw=0.7); ax.set_xscale("log"); ax.set_title(LABEL[s], fontsize=7); ax.set_ylim(0.86, 0.97)
for ax in axs[-1]: ax.set_xlabel("labeled size $n$")
for ax in axs[:, 0]: ax.set_ylabel("empirical coverage")
h, l = axs[0, 0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=5, frameon=False)
fig.tight_layout(rect=(0, 0.07, 1, 1)); fig.savefig("/work/paper/figs/fig3_coverage_vs_n.pdf"); plt.close(fig)

# ------------------------------------------------ Fig 4: N sweep (n=500)
A = pd.concat([G1[G1.n == 500], G2[G2.n == 500]])
srcs = ["synB_b2", "synG_c1", "galaxies@oc3", "gene_expression@exp", "galaxies"]
fig, axs = plt.subplots(1, 5, figsize=(7.0, 1.9), sharey=False)
for ax, s in zip(axs, srcs):
    d = A[A.source == s]
    for m in ["cal_iso", "cal_poly3", "oracle"]:
        dm = d[d.method == m].sort_values("N"); c, ls, mk, lab = STY[m]
        ax.plot(dm.N, dm.ratio, color=c, ls=ls, marker=mk, ms=3, lw=1, label=lab)
        if m == "cal_iso": ax.fill_between(dm.N, dm.ratio_lo, dm.ratio_hi, color=c, alpha=0.25, lw=0)
    Ns = np.sort(d.N.unique()); ax.plot(Ns, [rstar(s, 500, N) for N in Ns], "k", lw=0.7, ls=(0, (1, 1)), label="theory $r^*$")
    ax.axhline(1, color="k", lw=0.5); ax.set_xscale("log"); ax.set_title(LABEL[s], fontsize=6.5); ax.set_xlabel("unlabeled size $N$")
axs[0].set_ylabel("width / PPI++ width")
h, l = axs[0].get_legend_handles_labels(); fig.legend(h, l, loc="lower center", ncol=4, frameon=False)
fig.tight_layout(rect=(0, 0.12, 1, 1)); fig.savefig("/work/paper/figs/fig4_N_sweep.pdf"); plt.close(fig)
print("figures written")
