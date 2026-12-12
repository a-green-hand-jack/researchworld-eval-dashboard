"""Fig 5 (claim C4, quasi-causal): the same battles labelled by humans or by an LLM judge (equal n, equal items).
One row per (dataset, judge, board size); each dot = mean over the paired draws of log(judge) - log(human) of the quantity in the
panel, shown as the ratio judge / human, with the analysis's 95% interval (paired draws, cluster bootstrap); grey band = x1.5
equivalence margin. Panels: c = k*/(z sqrt(I)) for removal (RM) and flip (FL); k* (removal); z-gap rank 1 vs 2.
Right columns: share of draws in which the judge's board has the same top-1 as the human board, and the share expected for two\nindependent human boards of the same battles (hh_indep of paired_top1_baseline.csv; no value for MT-Bench).
Input: paired_labeller_contrasts.csv (mean, lo, hi are on the log scale), paired_top1_baseline.csv."""
import ast
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import common
from style import DESIGNS, TEXT_IN, apply, MUTED

apply()
P = common.need(common.read("paired_labeller_contrasts.csv"), ["source", "key", "arm", "pairs", "kind", "mean", "lo", "hi"], "paired_labeller_contrasts")
P = P.assign(key=P.key.map(ast.literal_eval))


GROUPS = {0: "MT-Bench, m=6", 1: "Arena-55k, 64 models", 2: "Arena-55k, model subsets"}


def row_of(r):
    if r.source == "mt":
        return ("GPT-4", 0)
    judge, kind, m = r.key
    j = judge.replace("-Instruct", "").replace("-v0.2", "").replace("-v0.1", "").replace("Meta-", "")
    return (j if kind == "boot" else f"{j}, m={m}", 1 if kind == "boot" else 2)


P[["row", "grp"]] = P.apply(lambda r: row_of(r), axis=1, result_type="expand")
rows = sorted(P.row.unique(), key=lambda s: (P[P.row == s].grp.iloc[0], s))
grp = {r: int(P[P.row == r].grp.iloc[0]) for r in rows}
y = {r: -i - 1.9 * grp[r] for i, r in enumerate(rows)}
panels = [("log c (judge - human)", "$c$ (removal, flip)", ["RM", "FL"]), ("log k* (judge - human)", "$k$* (removal)", ["RM"]),
          ("log zgap1 (judge - human)", "z-gap, rank 1 vs 2", [None])]
fig, axes = plt.subplots(1, 3, figsize=(TEXT_IN, 2.9), sharey=True, gridspec_kw=dict(width_ratios=[1, 1, 1], wspace=0.1))
st = DESIGNS["llm_judge"]
for ax, (kind, title, arms) in zip(axes, panels):
    for arm, mk, off in zip(arms, ["o", "s"], [0.12, -0.12] if len(arms) == 2 else [0]):
        d = P[(P.kind == kind) & ((P.arm == arm) if arm else P.arm.isna())]
        for _, r in d.iterrows():
            yy = y[r.row] + off
            col = DESIGNS["llm_judge"]["color"] if r.source == "mt" else DESIGNS["crowd"]["color"]
            ax.plot(np.exp([r.lo, r.hi]), [yy, yy], color=col, lw=1.0)
            ax.plot(np.exp(r["mean"]), yy, color=col, marker=mk, ms=3.5)
    ax.axvspan(1 / 1.5, 1.5, color="#dddddd", zorder=0)
    ax.axvline(1, color=MUTED, lw=0.6)
    ax.set_xscale("log"); ax.minorticks_off()
    ax.set_xticks([0.5, 1, 2, 4]); ax.set_xticklabels(["0.5", "1", "2", "4"])
    ax.set_xlim(0.45, 5)
    ax.set_title(title, fontsize=8)
axes[0].set_yticks([y[r] for r in rows]); axes[0].set_yticklabels(rows)
# group headers sit in the left margin (two lines, left of the axis) so they cover neither the band nor the axis
for g, txt in GROUPS.items():
    top = max(y[r] for r in rows if grp[r] == g)
    npairs = int(P[(P.source == ("mt" if g == 0 else "arena")) & P.row.isin([r for r in rows if grp[r] == g])].pairs.median())
    axes[0].text(-1.32, top + 1.0, f"{txt}\n({npairs} draws)", transform=axes[0].get_yaxis_transform(), fontsize=7, ha="left", va="center", style="italic", clip_on=False, linespacing=1.0)
axes[0].set_ylim(min(y.values()) - 0.7, 1.6)
axes[1].set_xlabel("ratio judge / human labels", x=0.5)
# top-1 agreement as two text columns right of the last panel: judge vs human (observed), and the agreement expected between
# two independent human bootstrap boards of the same battles (paired_top1_baseline.csv, hh_indep; not available for MT-Bench)
B = common.need(common.read("paired_top1_baseline.csv"), ["judge", "setting", "hh_indep"], "paired_top1_baseline")
B = B.assign(row=lambda d: d.apply(lambda r: row_of(pd.Series({"source": "arena", "key": (r.judge, "boot" if r.setting.startswith("64") else "grid",
                                                                                         int(r.setting.split("m=")[1].split(",")[0]) if "m=" in r.setting else 64)}))[0], axis=1))
base = dict(zip(B.row, B.hh_indep))
ag = P[P.kind == "top-1 identity agrees"]
X1, X2 = 1.05, 1.5
for _, r in ag.iterrows():
    axes[2].text(X1, y[r.row], f"{r['mean']:.2f}", transform=axes[2].get_yaxis_transform(), fontsize=7, va="center", color=MUTED)
    if r.row in base:
        axes[2].text(X2, y[r.row], f"{base[r.row]:.2f}", transform=axes[2].get_yaxis_transform(), fontsize=7, va="center", color=MUTED)
for x, t in ((X1, "judge/\nhuman"), (X2, "human/\nhuman")):
    axes[2].text(x, 1.02, t, transform=axes[2].transAxes, fontsize=7, va="bottom", color=MUTED)
axes[2].text(X1, 1.2, "top-1 agreement", transform=axes[2].transAxes, fontsize=7, va="bottom", color=MUTED)
from matplotlib.lines import Line2D
fig.legend(handles=[Line2D([], [], color="k", marker="o", ms=3.5, lw=0, label="removal"), Line2D([], [], color="k", marker="s", ms=3.5, lw=0, label="flip")],
           loc="upper left", ncol=2, fontsize=7, handletextpad=0.2, columnspacing=0.8, borderaxespad=0.1, bbox_to_anchor=(0.0, 1.0), frameon=False)
fig.subplots_adjust(left=0.215, right=0.77, bottom=0.18, top=0.87)
common.save_fig(fig, "fig5_paired")
