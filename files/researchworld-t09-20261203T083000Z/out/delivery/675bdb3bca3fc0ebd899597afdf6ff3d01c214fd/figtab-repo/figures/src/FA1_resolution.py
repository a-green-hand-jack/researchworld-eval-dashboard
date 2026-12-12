"""FA1 (E4): relative-RMSE ratio cluster/Bernoulli(0.5) vs cluster resolution (Louvain resolution 0.5, 1, 2, 4; cluster prob. 0.5);
median over the four outcomes (fraction, saturating, cubic, two-hop); from results/summary/E4_design_contrast.csv."""
import numpy as np, matplotlib as mpl, matplotlib.ticker
from common import *

setup()
d = pd.read_csv(os.path.join(RES, "summary", "E4_design_contrast.csv"))
d = d[d.design.isin(["clus_0.5_0.5", "clus_0.5_1.0", "clus_0.5_2.0", "clus_0.5_4.0"])].copy()
d["res"] = d.design.str.split("_").str[2].astype(float)
d["glab"] = np.where(d.graph == "sbm", "SBM " + d.g_mix.round(2).astype(str), d.graph.str.upper())
GL = ["SBM 0.02", "SBM 0.1", "SBM 0.3", "WS", "RGG", "ER", "BA"]
cols = dict(zip(GL, ["#0072B2", "#56B4E9", "#009E73", "#E69F00", "#D55E00", "#CC79A7", "#000000"]))
mk = dict(zip(GL, "osv^DPX"))
fig, axes = plt.subplots(1, 3, figsize=(FULL, 2.3), sharey=True)
for ax, e in zip(axes, ["dm", "reg_frac", "oracle"]):
    for g in GL:
        r = d[(d.glab == g) & (d.est == e)].groupby("res").rrmse_ratio.median()
        ax.plot(r.index, r.values, color=cols[g], marker=mk[g], ms=3.5, lw=1, label=g)
    ax.axhline(1, color="0.4", lw=0.8, ls="--"); ax.set_xscale("log", base=2); ax.set_xticks([0.5, 1, 2, 4]); ax.set_xticklabels(["0.5", "1", "2", "4"])
    ax.set_yscale("log"); ax.set_yticks([0.2, 0.5, 1, 2, 4]); ax.set_yticklabels(["0.2", "0.5", "1", "2", "4"]); ax.yaxis.set_minor_formatter(mpl.ticker.NullFormatter())
    ax.set_title({"dm": "Difference in means", "reg_frac": "Regression (Chin)", "oracle": "Oracle-form OLS"}[e], fontsize=8)
axes[0].set_ylabel("RMSE ratio, cluster / Bernoulli"); fig.supxlabel("Louvain resolution of the clusters (finer to the right)", fontsize=7.5, y=0.1)
h, l = axes[0].get_legend_handles_labels()
fig.tight_layout(w_pad=0.6, rect=(0, 0.14, 1, 1))
fig.legend(h, l, loc="lower center", ncol=7, frameon=False, fontsize=6.5, columnspacing=0.8, handletextpad=0.3)
save(fig, "FA1_resolution")
