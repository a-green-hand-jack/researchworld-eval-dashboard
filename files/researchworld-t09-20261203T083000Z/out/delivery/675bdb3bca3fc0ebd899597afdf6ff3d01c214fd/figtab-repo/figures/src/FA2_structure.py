"""FA2 (E5): relative RMSE on the fraction outcome (Bernoulli 0.5, n=2000) vs graph structure and baseline smoothness, 5 graph instances x 60 replicates per point."""
import numpy as np
from common import *

setup()
c = cells("E5")
c = c[(c.o_shape == "fraction".replace("fraction", "frac")) & (c.design == "bern_0.5")]
EST = ["reg_frac", "reg_sel", "oracle"]
fig, axes = plt.subplots(1, 4, figsize=(FULL, 2.2), sharey=True)
def curve(ax, d, xcol, est, **kw):
    r = d[d.est == est].sort_values(xcol)
    _, col, mk = STYLE[est]
    ax.errorbar(r[xcol], r.rrmse, yerr=1.96 * r.rmse_se / r.tau.abs(), color=col, marker=mk, ms=3.5, lw=1, capsize=1.2, label=STYLE[est][0], **kw)
g = c[c.g_part == "graph"]
base_ok = (c.o_comm_sd == 0.5) & (c.o_smooth_sd == 0.0)
d = pd.concat([g[g.graph == "sbm"], c[(c.graph == "sbm") & base_ok & (c.g_part == "baseline") & np.isclose(c.g_mix.astype(float), 0.1)]])
for e in EST: curve(axes[0], d, "g_mix", e)
axes[0].set_xscale("log"); axes[0].set_xlabel("SBM mixing"); axes[0].set_ylabel("relative RMSE")
d = g[g.graph == "ws"].assign(b=lambda x: x.g_beta.astype(float) + 0.003)
for e in EST: curve(axes[1], d, "b", e)
axes[1].set_xscale("log"); axes[1].set_xlabel(r"WS rewiring $\beta$")
d = g[g.graph == "ba"]
for e in EST: curve(axes[2], d, "deg_nom", e)
axes[2].set_xlabel("BA degree"); axes[2].set_xticks([4, 10, 20])
d = c[(c.graph == "er") & (c.g_part == "baseline")]
for comm, ls in [(0.0, "-"), (1.0, "--"), (2.0, ":")]:
    dd = d[np.isclose(d.o_comm_sd, comm)]
    for e in ["reg_frac", "oracle"]:
        r = dd[dd.est == e].sort_values("o_smooth_sd"); _, col, mk = STYLE[e]
        axes[3].errorbar(r.o_smooth_sd, r.rrmse, yerr=1.96 * r.rmse_se / r.tau.abs(), color=col, marker=mk, ms=3, lw=1, ls=ls, capsize=1)
axes[3].set_xlabel("smooth baseline SD")
axes[3].text(0.04, 0.95, "line style: community\nbaseline SD 0 / 1 / 2\n(solid / dashed / dotted)", transform=axes[3].transAxes, fontsize=6, va="top")
axes[0].set_ylim(0, 0.7)
h, l = axes[0].get_legend_handles_labels()
fig.tight_layout(w_pad=0.5, rect=(0, 0.1, 1, 1))
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=6.5)
save(fig, "FA2_structure")
