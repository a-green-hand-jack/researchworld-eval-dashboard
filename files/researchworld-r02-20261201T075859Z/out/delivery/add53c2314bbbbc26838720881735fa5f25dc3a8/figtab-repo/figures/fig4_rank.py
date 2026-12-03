"""Fig. 4 (claims C4 and C6): do method rankings change with the reference measure, and where do
the real data sit among the synthetic cells?

One panel, boundary-proximity axis shared by synthetic and real sets (x broken between the
synthetic range and CIFAR-10H, whose targets are vertex-near).
Grey: per synthetic cell with an oracle, mean over calibration redraws of Kendall tau between the
ranking of all methods by Lebesgue and by TRUNCATED Aitchison (min y >= 1e-2) log-volume, -inf ranked
best (rank_synth.csv, regret_kind == "trunc"): the same quantity as for the real sets. 95 % percentile
interval over redraws; x = median log10 min conditional mean (cells.csv).
The full-Aitchison tau (regret_kind == "nominal", infinite volumes ranked worst) is not drawn; its
mean by regime is recorded in the sidecar.
Blue: real sets, Kendall tau-b between the rankings by Lebesgue and by TRUNCATED Aitchison
log-volume (min y >= 1e-2), all methods, eps = 1e-3, mean over splits with bootstrap 95 % CI
(real_rank.csv); x = median log10 min yhat of the point prediction, the analogue of the
conditional mean (real_proximity.csv).
tau = 1: same ranking under both measures; tau < 0: flipped.
Usage: python figures/fig4_rank.py RESULTS_DIR OUTDIR
"""
import sys
import numpy as np
import matplotlib.pyplot as plt
sys.path.insert(0, __file__.rsplit("/", 1)[0])
import style, common

results, out = sys.argv[1], sys.argv[2]
style.apply(exact_width=True)
r = common.read(results, "rank_synth.csv")
cells = common.read(results, "cells.csv")
rr = common.read(results, "real_rank.csv")
full = r[(r.regret_kind == "nominal") & r.kendall_tau_lebesgue_vs_aitchison.notna()]
r = r[(r.regret_kind == "trunc") & r.kendall_tau_lebesgue_vs_aitchison.notna()]
g = r.groupby("dataset").kendall_tau_lebesgue_vs_aitchison
s = common.pd.DataFrame({"tau": g.mean(), "lo": g.quantile(0.025), "hi": g.quantile(0.975),
                         "n": g.size()}).reset_index().merge(cells[["dataset", "bp_log10_min_mean"]], on="dataset")
s = s[s.n >= 8]                                   # fewer redraws: interval not meaningful, left out
INK, GREY = "#333333", "#999999"

lab = {"c10h_resnet20": "ResNet-20", "c10h_resnet32": "ResNet-32",
       "c10h_resnet44": "ResNet-44", "c10h_resnet56": "ResNet-56",
       "20ng_K5_mlp_on_tfidf_svd": "20NG topics K=5", "20ng_K10_mlp_on_tfidf_svd": "20NG topics K=10"}
prox_name = {"c10h_resnet20": "cifar10h_resnet20", "c10h_resnet32": "cifar10h_resnet32",
             "c10h_resnet44": "cifar10h_resnet44", "c10h_resnet56": "cifar10h_resnet56",
             "20ng_K5_mlp_on_tfidf_svd": "topics_K5", "20ng_K10_mlp_on_tfidf_svd": "topics_K10"}
pr = common.read(results, "real_proximity.csv").set_index("dataset")
d = rr[(rr.scope == "all methods") & (rr.eps == 1e-3)].copy()
d["x"] = d.dataset.map(lambda k: pr.loc[prox_name[k], "bp_log10_min_yhat"])
d["label"] = d.dataset.map(lab)

# x axis broken in two: synthetic cells and the 20NG topics (interior-like) on the left segment,
# CIFAR-10H (vertex-near, median log10 min yhat about -6) on the right segment
fig = plt.figure(figsize=(style.WIDTH_FULL_IN, 2.1))
gs = fig.add_gridspec(1, 2, width_ratios=[4.2, 1.0], wspace=0.05, left=0.095, right=0.99, top=0.95, bottom=0.23)
ax = fig.add_subplot(gs[0]); cx = fig.add_subplot(gs[1], sharey=ax)
ax.errorbar(s.bp_log10_min_mean, s.tau, yerr=[s.tau - s.lo, s.hi - s.tau], fmt="o", color=GREY,
            ms=3.0, elinewidth=0.5, ecolor="#bbbbbb", mec="none", alpha=0.9, label="synthetic cells")
REAL = "#0072B2"
for axx in (ax, cx):
    axx.axhline(1, color=GREY, lw=0.5, ls=":"); axx.axhline(0, color="k", lw=0.5)
    axx.grid(axis="y")
for axx, sub in ((ax, d[d.dataset.str.startswith("20ng")]), (cx, d[d.dataset.str.startswith("c10h")])):
    axx.errorbar(sub.x, sub.tau_mean, yerr=[sub.tau_mean - sub.tau_ci_lo, sub.tau_ci_hi - sub.tau_mean],
                 fmt="D", color=REAL, ms=4.2, elinewidth=1.0, mec="white", mew=0.5, zorder=4)
for _, t in d.iterrows():
    if t.dataset.startswith("20ng"):
        up = t.dataset.startswith("20ng_K10")
        ax.annotate(t.label, (t.x, t.tau_mean), xytext=(0, 7 if up else -12), textcoords="offset points",
                    ha="center", fontsize=style.MIN_PT, color=REAL,
                    bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.6))
c10 = d[d.dataset.str.startswith("c10h")].sort_values("tau_mean")
cx.annotate("CIFAR-10H,\nResNet-20/32/44/56", (c10.x.mean(), c10.tau_mean.max()), xytext=(0, -22), textcoords="offset points",
            ha="center", va="top", fontsize=style.MIN_PT, color=REAL,
                    bbox=dict(fc="white", ec="none", alpha=0.85, pad=0.6))
ax.set_xlim(-0.3, -2.6); cx.set_xlim(-5.4, -7.1)
ax.set_ylim(-0.3, 1.25)
ax.spines["right"].set_visible(False); cx.spines["left"].set_visible(False)
cx.tick_params(left=False, labelleft=False)
kw = dict(marker=[(-1, -1), (1, 1)], markersize=6, linestyle="none", color="k", mec="k", mew=0.6, clip_on=False)
ax.plot([1, 1], [0, 0], transform=ax.transAxes, **kw); cx.plot([0, 0], [0, 0], transform=cx.transAxes, **kw)
ax.set_xticks([-0.5, -1.0, -1.5, -2.0, -2.5]); cx.set_xticks([-6, -7])
ax.set_yticks([0, 0.5, 1.0])
fig.text(0.55, 0.03, r"boundary proximity: median $\log_{10}\min_i\,\mathbb{E}[y_i|x]$ (real sets: of $\hat y$), axis broken",
         ha="center", fontsize=8)
ax.set_ylabel("Kendall $\\tau$, Lebesgue vs Aitchison")
ax.legend(loc="lower left", frameon=False, handletextpad=0.1, borderaxespad=0.1)
fig.savefig(f"{out}/fig4_rank.pdf")
common.sidecar(f"{out}/fig4_rank", results, ["rank_synth.csv", "cells.csv", "real_rank.csv", "real_proximity.csv"],
               {"synthetic_cells_drawn": int(len(s)), "cells_dropped_fewer_than_8_redraws": int(g.size().lt(8).sum()),
                "min_redraws_drawn": int(s.n.min()),
                "frac_cells_mean_tau_below_0": float((s.tau < 0).mean()),
                "frac_redraws_best_family_reversal": float(r.best_family_reversal.mean()),
                "tau_mean_trunc": float(r.kendall_tau_lebesgue_vs_aitchison.mean()),
                "tau_mean_trunc_by_regime": r.groupby("regime").kendall_tau_lebesgue_vs_aitchison.mean().to_dict(),
                "tau_range_cell_means_trunc": [float(s.tau.min()), float(s.tau.max())],
                "tau_mean_full_aitchison": float(full.kendall_tau_lebesgue_vs_aitchison.mean()),
                "tau_mean_full_aitchison_by_regime": full.groupby("regime").kendall_tau_lebesgue_vs_aitchison.mean().to_dict(),
                "real_rows": d[["dataset", "n_splits", "x", "tau_mean", "tau_ci_lo", "tau_ci_hi"]].to_dict("records")})
