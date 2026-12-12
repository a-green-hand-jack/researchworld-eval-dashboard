"""Fig 1 (claim C2/C3): worst-case removal budget for top-1 (F1) per design, size-matched cells.
Left: k*/n (log). Right: B = k*/sqrt(I) (log). One dot per replicate; bar = median and inter-quartile range.
Input: replicates.csv (fact F1, arm RM: worst-case removal, greedy+local search upper bound; columns k_over_n, B, k_star)."""
import numpy as np
import matplotlib.pyplot as plt
import common
from style import DESIGNS, TEXT_IN, apply, MUTED

apply()
F = common.f1("RM")
F = F[F.status == "ok"]  # an exact tie at the top (k*=0, one NBA season) cannot sit on a log axis: counted below
n_tie = int((common.f1("RM").status != "ok").sum())
print(f"F1/RM rows not drawn (exact tie at top, k*=0): {n_tie}")
BLOCKS = common.BLOCKS
fig, axes = plt.subplots(1, 2, figsize=(TEXT_IN, 2.35))
rng = np.random.default_rng(0)  # jitter only
for ax, (col, ylab) in zip(axes, [("k_over_n", "$k$*/n"), ("B", r"$B=k$*/$\sqrt{I}$")]):
    x = 0
    ticks, labs, seps = [], [], []
    for bi, block in enumerate(BLOCKS):
        for design, group, lab in block:
            d = F[(F.design == design) & (F.cell == group)]
            v = d[col].values
            st = DESIGNS[design]
            ax.scatter(x + rng.uniform(-0.22, 0.22, len(v)), v, s=7, color=st["color"], marker=st["marker"],
                       alpha=0.55, linewidths=0, zorder=2)
            med, q1, q3 = common.summary(v)
            ax.plot([x, x], [q1, q3], color="k", lw=1.4, zorder=3)
            ax.plot([x - 0.25, x + 0.25], [med, med], color="k", lw=1.4, zorder=3)
            ticks.append(x); labs.append(lab); x += 1
        seps.append(x - 0.5); x += 0.6
    ax.set_yscale("log"); common.plain_log(ax.yaxis)
    ax.set_xticks(ticks); ax.set_xticklabels(labs)
    ax.set_ylabel(ylab)
    ax.grid(axis="y", lw=0.4)
    # block annotation: matched size
    n0 = F[(F.design == "crowd") & (F.cell == "m6n1000")].n_battles.median()
    n1 = F[(F.design == "crowd") & (F.cell == "m30n1200")].n_battles.median()
    ax.text(0.20, 1.02, rf"$n\approx${int(n0)}, $m{{=}}6$", transform=ax.transAxes, ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.text(0.82, 1.02, common.block2_label(), transform=ax.transAxes, ha="center", va="bottom", fontsize=7, color=MUTED)
    ax.axvline(seps[0] + 0.3, color="#bbbbbb", lw=0.6)
fig.tight_layout(w_pad=1.5)
common.save_fig(fig, "fig1_headline")
