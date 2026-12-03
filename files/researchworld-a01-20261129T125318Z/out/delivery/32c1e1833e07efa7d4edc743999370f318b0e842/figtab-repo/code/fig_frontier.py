"""Fig. 1: the breadth-depth frontier of one real target under each rule. Target = the model ranked 16 by the mean rule on HELM
(the middle of the 30 targets; fixed by this rule before looking at the curves; the rank-2 target is cheap or already first under several rules).
x = k, the most tasks that may be raised; y = C(k), the least total points added with at most k tasks raised, per task (C(k)/m, score points %, log axis).
Each curve starts at k*, the fewest tasks for which first place is feasible, and is non-increasing in k.
Panels: (a) cap = best score of any model on each task (top-1); (b) per-task budget B = 10 points.
Source: frontier_helm57.csv (experiment-repo; geometric mean: exact water-filling on a searched task set)."""
import pathlib, numpy as np, pandas as pd
from figcommon import *

A = args(__doc__, frac=0.7)
RANK, M = 16, 57
CAPS = [("('top', 1)", "cap: best score on each task"), ("('rel', 0.1)", "budget B = 10 points per task")]
ORDER = ["mean", "geo", "min", "median", "q75", "borda", "plurality", "copeland"]

def main():
    f = pd.read_csv(pathlib.Path(A.results) / "frontier_helm57.csv")
    f = f[f.rank_mean == RANK]
    target = f.target.iloc[0]
    fig, axs = plt.subplots(1, 2, figsize=(FULL * A.frac, 2.75), sharey=True, constrained_layout=True)
    rows = []
    for ax, (cap, ttl), letter in zip(axs, CAPS, "ab"):
        for r in ORDER:
            s = f[(f.cap == cap) & (f.rule == r)].sort_values("k")
            ok = s[s.status == "ok"]
            if ok.empty:
                ax.text(0.97, 0.96, f"{STYLE[r]['label']}: infeasible", transform=ax.transAxes, ha="right", va="top", fontsize=FS_SMALL, color=STYLE[r]["color"])
                rows.append(dict(cap=cap, rule=r, kstar=np.nan)); continue
            st = STYLE[r]
            y = ok.depth / M * 100
            ax.plot(ok.k, y, color=st["color"], ls=st["ls"], lw=1.1, zorder=3 if r in ("mean", "median") else 2)
            ax.plot(ok.k.iloc[0], y.iloc[0], marker=st["marker"], color=st["color"], ms=4.6, ls="none", label=st["label"], zorder=4)
            rows.append(dict(cap=cap, rule=r, kstar=int(ok.k.iloc[0]), depth_at_kstar=float(ok.depth.iloc[0]), depth_final=float(ok.depth.iloc[-1])))
        ax.set_yscale("log"); ax.set_xlim(-1, M + 1)
        ax.set_yticks([0.3, 1, 3, 10]); ax.set_yticklabels(["0.3", "1", "3", "10"]); ax.yaxis.set_minor_formatter(mpl.ticker.NullFormatter())
        ax.set_xlabel("tasks that may be raised, $k$"); ax.set_title(f"{letter}  {ttl}", fontweight="bold" if False else "normal")
    axs[0].set_ylabel("least points added, $C(k)/m$\n(score points %, log scale)")
    h, l = axs[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=4, handlelength=1.0, columnspacing=0.9, handletextpad=0.3, fontsize=FS_SMALL)
    out = pathlib.Path(A.out)
    if out.exists(): pd.DataFrame(rows).assign(target=target).to_csv(out / "data_frontier.csv", index=False)
    save(fig, A.out, "fig_frontier")

if __name__ == "__main__":
    main()
