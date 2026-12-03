"""Appendix figure (selection check of Fig. 3): share of (subset, target) cases for which first place is feasible, against m, per rule.
The breadth ratios of Fig. 3 are computed only where first place is feasible under both rules; if feasibility itself changed with m the slopes could reflect selection.
Rows: HELM (random subsets of the 57 subjects), OLLB sub-tasks (random subsets of the 39 sub-tasks); columns: per-task budget B in task standard deviations.
Open marker: the full board (4 targets, one subset). Source: tables/R4b_feasible_share.csv."""
import pathlib, numpy as np, pandas as pd
from figcommon import *

A = args(__doc__)
RUL = ["mean", "median", "q75", "q25", "min", "borda", "plurality", "copeland", "geo"]
FULL_M = {"helm57": 57, "ollfine": 39}

def main():
    d = pd.read_csv(pathlib.Path(A.results) / "tables" / "R4b_feasible_share.csv")
    fig, axs = plt.subplots(2, 3, figsize=(FULL, 3.6), sharex="row", sharey=True, constrained_layout=True)
    for i, b in enumerate(["helm57", "ollfine"]):
        for j, sg in enumerate([0.5, 1.0, 2.0]):
            ax = axs[i, j]
            for r in RUL:
                s = d[(d.board == b) & (d.sig_budget == sg) & (d.rule == r)].sort_values("m")
                if s.empty: continue
                rnd = s[s.m < FULL_M[b]]; full = s[s.m == FULL_M[b]]
                st = STYLE[r]
                ax.plot(rnd.m, rnd.feasible_share, color=st["color"], marker=st["marker"], ls=st["ls"], ms=3.4, label=st["label"], zorder=3 if r == "mean" else 2)
                if len(full): ax.plot(full.m, full.feasible_share, color=st["color"], marker=st["marker"], mfc="white", mew=0.9, ms=4, ls="none", zorder=3)
            ax.set_ylim(-0.03, 1.03); ax.set_xscale("log")
            ms = sorted(d[d.board == b].m.unique()); ax.set_xticks(ms); ax.set_xticklabels([str(x) for x in ms]); ax.xaxis.set_minor_formatter(mpl.ticker.NullFormatter())
            if i == 0: ax.set_title(f"$B$ = {sg:g} sd")
            if i == 1: ax.set_xlabel("tasks, $m$")
        axs[i, 0].set_ylabel(f"{BOARDS[b][0]}\nfeasible share")
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=5, columnspacing=1.0, handlelength=2.2)
    save(fig, A.out, "figA_feasible_m")

if __name__ == "__main__":
    main()
