"""Fig. 6a (C5/H4, appendix): REG-L when the analyst's graph is wrong (grid e11).
Reads results/summary/h4_table.csv: each true edge is dropped with probability q and as many random pairs are added; outcomes follow the true graph.
Top row: normalised bias of REG-L (95% CI = 1.96 se); bottom row: normalised RMSE of REG-L (solid, bootstrap 95% CI) and of the oracle REG-O (dashed), DM at 0.50.
Left: 1-hop convex response; right: 2-hop convex response. The linear responses are checked to lie within the printed distance of the convex ones."""
import os, sys
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as S

ROOT = os.path.join(os.path.dirname(__file__), "..", "..")
OUT = os.path.join(ROOT, "figures", "fig6a_h4.pdf")
h = pd.read_csv(os.path.join(ROOT, "results", "summary", "h4_table.csv"))
GR = [("er", "ER"), ("ba", "BA"), ("egofb", "ego-Facebook")]
COLS = [("convex", "(a) 1-hop response"), ("2hop-convex", "(b) 2-hop response")]
for a, b in [("convex", "linear"), ("2hop-convex", "2hop-linear")]:
    x = h[h.mechanism == a].set_index(["graph", "est", "q"]); y = h[h.mechanism == b].set_index(["graph", "est", "q"])
    d = (x.rmse_norm - y.rmse_norm).abs().max(); e = (x.bias_norm - y.bias_norm).abs().max()
    print(f"{a} vs {b}: max |dRMSE| {d:.3f}, max |dbias| {e:.3f}")
dm = h[h.est == "REG-L"].assign(dm=lambda d: d.rmse_norm / d.rmse_vs_dm).dm
print(f"DM normalised RMSE over cells: {dm.min():.3f}-{dm.max():.3f}")

S.apply()
fig, axs = S.fig("text", aspect=0.62, nrows=2, ncols=2, sharex=True)
for j, (mech, title) in enumerate(COLS):
    for g, lab in GR:
        c, mk = S.FAMILY_COLORS[lab], S.FAMILY_MARKERS[lab]
        l = h[(h.graph == g) & (h.mechanism == mech) & (h.est == "REG-L")].sort_values("q")
        o = h[(h.graph == g) & (h.mechanism == mech) & (h.est == "REG-O")].sort_values("q")
        ax = axs[0, j]
        ax.fill_between(l.q, l.bias_norm - 1.96 * l.bias_norm_se, l.bias_norm + 1.96 * l.bias_norm_se, color=c, alpha=0.2, lw=0)
        ax.plot(l.q, l.bias_norm, color=c, marker=mk, ms=3, label=lab)
        ax = axs[1, j]
        ax.fill_between(l.q, l.rmse_norm_lo, l.rmse_norm_hi, color=c, alpha=0.2, lw=0)
        ax.plot(l.q, l.rmse_norm, color=c, marker=mk, ms=3)
        ax.plot(o.q, o.rmse_norm, color=c, marker=mk, ms=3, ls="--", mfc="white", lw=0.9)
    axs[0, j].axhline(0, color="0.5", lw=0.5); axs[0, j].set_title(title, loc="left")
    axs[1, j].axhline(0.5, color="k", ls=":", lw=0.8); axs[1, j].set_xlabel("fraction $q$ of edges mis-recorded")
    axs[1, j].set_ylim(0, 0.62); axs[0, j].set_ylim(-0.42, 0.04)
axs[1, 0].text(0.0, 0.52, "DM", fontsize=7.5, va="bottom")
axs[0, 0].set_ylabel("normalised bias of REG-L"); axs[1, 0].set_ylabel("normalised RMSE")
hh, ll = axs[0, 0].get_legend_handles_labels()
from matplotlib.lines import Line2D
hh += [Line2D([], [], color="0.3", ls="-"), Line2D([], [], color="0.3", ls="--", marker="o", ms=3, mfc="white")]
ll += ["REG-L", "REG-O (oracle)"]
fig.legend(hh, ll, loc="outside lower center", ncols=5, fontsize=7.5, handletextpad=0.3, columnspacing=1.0)
fig.savefig(OUT)
print("min font pt", S.min_font_pt(fig), "->", OUT)
