"""Fig. 2 inset / own panel: targeting multiplier = depth of the best untargeted plan divided by depth of the optimal targeted plan,
per target (the untargeted developer raises every task by the same amount, the smallest that wins; see E5 in REPRODUCE.md).
Dot = median over the 30 targets, bar = interquartile range; mean rule = 1 by construction. Source: tables/T8_targeting_multiplier.csv."""
import numpy as np, pandas as pd
from figcommon import *

A = args(__doc__, frac=0.8)
ROWS = ["mean", "geo", "borda", "copeland", "plurality", "q25", "median", "q75", "min"]
BD = ["helm57", "ollfine", "ollbbh24", "oll6raw"]

def main():
    T = pd.read_csv(pathlib.Path(A.results) / "tables" / "T8_targeting_multiplier.csv")
    fig, ax = plt.subplots(figsize=(FULL * A.frac, 2.9), constrained_layout=True)
    for i, r in enumerate(ROWS):
        for j, b in enumerate(BD):
            v = T[(T.dataset == b) & (T.rule == r)]
            if v.empty: continue
            v = v.iloc[0]; y = i + (j - 1.5) * 0.17
            ax.plot([v.q25, v.q75], [y, y], color=BOARD_COL[b], lw=1.0, zorder=2)
            ax.plot(v["median"], y, marker=BOARD_MARK[b], color=BOARD_COL[b], ms=4.2, ls="none", zorder=3)
    ax.axvline(1, color="k", lw=0.6)
    ax.set_xscale("log"); ax.set_xticks([1, 2, 5, 10, 20, 50]); ax.set_xticklabels(["1", "2", "5", "10", "20", "50"]); ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
    ax.set_yticks(range(len(ROWS))); ax.set_yticklabels([STYLE[r]["label"] for r in ROWS]); ax.invert_yaxis(); ax.grid(axis="y", visible=False)
    ax.set_xlabel("untargeted depth / optimal targeted depth (log)")
    from matplotlib.lines import Line2D
    fig.legend([Line2D([], [], marker=BOARD_MARK[b], color=BOARD_COL[b], lw=1.0, ms=4.2) for b in BD],
              [f"{BOARDS[b][0]} (m={BOARDS[b][1]})" for b in BD], loc="outside upper center", ncol=2, fontsize=FS_SMALL, handlelength=1.8, columnspacing=1.2)
    save(fig, A.out, "fig_targeting")

if __name__ == "__main__":
    main()
