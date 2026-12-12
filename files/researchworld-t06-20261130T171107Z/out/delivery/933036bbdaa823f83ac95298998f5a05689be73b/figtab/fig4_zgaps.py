"""Fig 4 (claim C3(i)): how crowded the top is. z-gap between rank 1 and rank 2 (z = delta*sqrt(I), model SE)
per leaderboard, size-matched cells of Fig 1. One dot per replicate; bar = median and inter-quartile range;
dotted line z = 1.96. Input: zgaps.csv (rank_pair 1-2, z_gap)."""
import numpy as np
import matplotlib.pyplot as plt
import common
from style import DESIGNS, TEXT_IN, apply, MUTED

apply()
B = common.need(common.read("zgaps.csv"), ["design", "cell", "rank_pair", "z_gap", "replicate_id"], "zgaps")
B = B[B.rank_pair == "1-2"]
BLOCKS = common.BLOCKS
fig, ax = plt.subplots(figsize=(TEXT_IN * 0.62, 2.2))
rng = np.random.default_rng(0)  # jitter only; gaps < 0.01 are drawn at 0.01
x = 0
ticks, labs = [], []
for block in BLOCKS:
    for design, group, lab in block:
        v = B[(B.design == design) & (B.cell == group)].z_gap.clip(lower=1e-2).values
        st = DESIGNS[design]
        ax.scatter(x + rng.uniform(-0.22, 0.22, len(v)), v, s=7, color=st["color"], marker=st["marker"], alpha=0.55, linewidths=0)
        med, q1, q3 = common.summary(v)
        ax.plot([x, x], [q1, q3], color="k", lw=1.4)
        ax.plot([x - 0.25, x + 0.25], [med, med], color="k", lw=1.4)
        ticks.append(x); labs.append(lab); x += 1
    x += 0.6
ax.text(0.30, 1.02, r"$n\approx$1000, $m{=}6$", transform=ax.transAxes, ha="center", fontsize=7, color=MUTED)
ax.text(0.83, 1.02, common.block2_label(), transform=ax.transAxes, ha="center", va="bottom", fontsize=7, color=MUTED)
ax.axhline(1.96, ls=":", color=MUTED, lw=0.8)
ax.text(1.01, 1.96, "1.96", transform=ax.get_yaxis_transform(), fontsize=7, color=MUTED, ha="left", va="center")
ax.set_yscale("log"); common.plain_log(ax.yaxis); ax.set_ylabel("z-gap, rank 1 vs 2")
ax.set_xticks(ticks); ax.set_xticklabels(labs)
ax.grid(axis="y", lw=0.4)
fig.tight_layout()
common.save_fig(fig, "fig4_zgaps")
