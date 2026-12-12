"""Fig. 1: RMSE of the FA predictor against k, blocks A and E (e1_{A,E}_curves.csv)."""
from common import *

SEL = ["random", "aopt_comp", "greedy_ridge", "kmedoids", "pivqr"]

fig, axes = plt.subplots(1, 2, figsize=(FULL_W, 2.35), sharey=True, layout="constrained")
for ax, blk, title in zip(axes, "AE", ["block A (95 models, 177 tasks)", "block E (82 models, 68 tasks)"]):
    d = read(f"e1_{blk}_curves.csv")
    fa = d[d.method == "fa"]
    ks = sorted(fa.k.unique())
    for s in SEL:
        x = fa[fa.selector == s].sort_values("k")
        st = STYLE[s]
        ax.plot(x.k, x.rmse, color=st["color"], marker=st["marker"], ls=st["ls"], label=st["label"],
                ms=3.5, zorder=3 if s != "random" else 2)
        if s == "random":   # the interval is over held-out models (unit of replication)
            ax.fill_between(x.k, x.rmse_lo, x.rmse_hi, color=st["color"], alpha=0.15, lw=0)
    x = fa[fa.selector == "oracle"].sort_values("k")
    ax.plot(x.k, x.rmse, color="black", ls="--", lw=1.0, label=STYLE["oracle"]["label"])
    m = d[(d.method == "mean") & (d.selector == "random")]
    ax.axhline(m.rmse.mean(), color="#999999", lw=0.9, ls="-.", label="predict history mean")
    logk_axis(ax, ks)
    ax.set_xlabel("benchmarks run, $k$")
    ax.set_title(title, fontsize=8.5)
    ax.set_ylim(0.25, 1.08)
axes[0].set_ylabel("RMSE (history-standardised)")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="outside lower center", ncol=4, handlelength=2.4)
save(fig, "fig_error_curves")
