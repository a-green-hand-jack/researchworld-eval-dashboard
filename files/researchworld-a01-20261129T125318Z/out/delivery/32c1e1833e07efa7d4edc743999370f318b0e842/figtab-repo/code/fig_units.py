"""Appendix figure: does the depth ordering survive a change of the price of a point? Depth of each rule relative to the mean rule under six price schedules
(top-1 cap, 30 targets, per board). Schedules: price of raising task j by d = d (points), d/sd_j (task standard deviations), d/(1 - x_tj) (fraction of the target's headroom),
and the same three with the price squared (convex). Marker = geometric mean over targets of depth_rule / depth_mean; the line spans the six schedules;
a pale marker means the 95% family-cluster bootstrap interval of the log ratio contains 0. Source: tables/R2c_units_depth_ratio.csv."""
import pathlib, numpy as np, pandas as pd
from figcommon import *

A = args(__doc__)
BD = ["helm57", "ollfine", "ollbbh24", "oll6raw"]
RUL = ["median", "q25", "q75", "min", "borda", "copeland", "plurality", "geo"]
UN = {"pts": ("o", "#000000", "points"), "sig": ("s", "#0072B2", "sd units"), "head": ("^", "#D55E00", "headroom"),
      "pts2": ("o", "#000000", "points, convex"), "sig2": ("s", "#0072B2", "sd units, convex"), "head2": ("^", "#D55E00", "headroom, convex")}

def main():
    d = pd.read_csv(pathlib.Path(A.results) / "tables" / "R2c_units_depth_ratio.csv"); d = d[d.cap == "('top', 1)"]
    fig, axs = plt.subplots(2, 2, figsize=(FULL, 4.3), sharey=True, constrained_layout=True)
    for ax, b in zip(axs.flat, BD):
        for i, r in enumerate(RUL):
            s = d[(d.board == b) & (d.rule == r)]
            if s.empty: continue
            x = np.exp(s.mean_log_ratio)
            ax.plot([x.min(), x.max()], [i, i], color="#999999", lw=1.0, zorder=1)
            for _, v in s.iterrows():
                mk, col, _lab = UN[v.unit]; conv = v.unit.endswith("2"); ns = v.lo <= 0 <= v.hi
                ax.plot(np.exp(v.mean_log_ratio), i, marker=mk, color=col, ms=4.2 if not conv else 4.6, ls="none", mfc="white" if conv else col, mew=0.9,
                        alpha=0.35 if ns else 1.0, zorder=3)
        ax.axvline(1, color="k", lw=0.6); ax.set_xscale("log"); ax.set_xlim(0.007, 14)
        ax.set_xticks([0.01, 0.1, 1, 10]); ax.set_xticklabels(["0.01", "0.1", "1", "10"]); ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
        ax.set_yticks(range(len(RUL))); ax.set_yticklabels([STYLE[r]["label"] for r in RUL]); ax.grid(axis="y", visible=False)
        ax.set_title(f"{BOARDS[b][0]} ($m={BOARDS[b][1]}$)")
    axs[0, 0].invert_yaxis()
    for ax in axs[1]: ax.set_xlabel("depth ratio, rule / mean (log scale)")
    from matplotlib.lines import Line2D
    ordr = ["pts", "pts2", "sig", "sig2", "head", "head2"]
    h = [Line2D([], [], marker=UN[k][0], color=UN[k][1], ls="none", mfc="white" if k.endswith("2") else UN[k][1], mew=0.9, ms=4.4) for k in ordr]
    fig.legend(h, [UN[k][2] for k in ordr], loc="outside lower center", ncol=3, columnspacing=1.5, handletextpad=0.3)
    save(fig, A.out, "figA_depth_units")

if __name__ == "__main__":
    main()
