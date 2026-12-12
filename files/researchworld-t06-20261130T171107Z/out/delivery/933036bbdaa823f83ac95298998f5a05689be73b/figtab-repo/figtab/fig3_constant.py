"""Fig 3 (claim C3): does the worst-case removal budget depend on design beyond z and information?
(a) k* against z*sqrt(I), F1 leaderboards of every cell, colour = design; dotted lines k = c z sqrt(I), c = 1, 2.
    NB z*sqrt(I) = delta*I is the model's own quantity, so the closeness to the lines is not itself a test.
(b) the matched design contrasts: ratio of the constant c (F1-min rows, log-scale) with its CI
    against the x1.5 equivalence band (arms RM, FL, INS). Input: replicates.csv (F1, RM: k_star, z, sqrt_I), design_effect.csv (matched contrasts, pre-specified rows: ratio, ratio_lo, ratio_hi, verdict)."""
import numpy as np
import matplotlib.pyplot as plt
import common
from style import DESIGNS, TEXT_IN, apply, MUTED

apply()
F = common.f1("RM")
F = F[(F.status == "ok") & (F.k_star > 0) & F.z.notna()].assign(x=lambda d: d.z * d.sqrt_I)
C = common.need(common.read("design_effect.csv"), ["kind", "arm", "comparison", "rows_used", "ratio", "ratio_lo", "ratio_hi", "verdict"], "design_effect")

fig, (a, b) = plt.subplots(1, 2, figsize=(TEXT_IN, 2.6), gridspec_kw=dict(width_ratios=[1, 1]))
for design, st in DESIGNS.items():
    d = F[F.design == design]
    a.scatter(d.x, d.k_star, s=5, color=st["color"], marker=st["marker"], alpha=0.5, linewidths=0, label=st["label"])
xx = np.array([F.x.min(), F.x.max()])
for c, ls in [(1, ":"), (2, "--")]:
    a.plot(xx, c * xx, color="k", lw=0.7, ls=ls, label=f"$k$*$={c}\\,z\\sqrt{{I}}$")
a.set_xscale("log"); a.set_yscale("log"); common.plain_log(a.xaxis, a.yaxis)
a.set_xlabel(r"$z\sqrt{I}$"); a.set_ylabel(r"$k$* (removals)")
a.legend(loc="upper left", fontsize=7, markerscale=1.6, handletextpad=0.2, borderaxespad=0.1, labelspacing=0.15, framealpha=1, edgecolor="none")

pre = C[C.kind.str.startswith("matched") & C.rows_used.str.contains("F1-min", na=False)]
labels = {
    "expert-vs-crowd (m=6, n=1000)": "expert vs crowd\n(m=6, n=1000)",
    "expert(n=1814)-vs-crowd (m=6, n=1000)": "expert (n=1814)\nvs crowd (n=1000)",
    "llm-judge-vs-crowd (GPT-4 keys-n1000 vs Arena m=6, n=1000; different item sets)": "GPT-4 vs crowd\n(m=6, n=1000; post hoc pair)",
    "sports-vs-crowd (m~27 vs 30, n~1.1k vs 1.2k)": "sports vs crowd\n(m≈30, n≈1.2k)",
    "sports-vs-expert (descriptive; m, n differ)": "sports vs expert\n(descriptive)",
}
rows = [k for k in labels if k in set(pre.comparison)]
arms = [("RM", "o"), ("FL", "s"), ("INS", "^")]
ys, yl = [], []
y = 0
for k in rows:
    for j, (arm, mk) in enumerate(arms):
        r = pre[(pre.comparison == k) & (pre.arm == arm)]
        if r.empty:
            continue
        r = r.iloc[0]
        yy = y - 0.25 * j
        b.plot([r.ratio_lo, r.ratio_hi], [yy, yy], color="k", lw=1.0)
        b.plot(r.ratio, yy, color="k", marker=mk, ms=3.5, mfc="k" if r.verdict.startswith("no design") else "white")
        if j == 0:
            ys.append(y - 0.25); yl.append(labels[k])
    y -= 1.2
b.axvspan(1 / 1.5, 1.5, color="#dddddd", zorder=0)
b.axvline(1, color=MUTED, lw=0.6)
b.set_xscale("log"); b.set_xlim(0.45, 9); b.set_xticks([0.5, 1, 2, 4]); b.set_xticklabels(["0.5", "1", "2", "4"]); b.minorticks_off()
b.set_yticks(ys); b.set_yticklabels(yl)
b.set_xlabel(r"ratio of $c$ (first / second design)")
from matplotlib.lines import Line2D
b.legend(handles=[Line2D([], [], color="k", marker=mk, ms=3.5, lw=0, label=arm) for arm, mk in arms] +
         [plt.Rectangle((0, 0), 1, 1, color="#dddddd", label="×1.5 band"),
          Line2D([], [], color="k", marker="o", mfc="white", ms=3.5, lw=0, label="CI not inside band")],
         loc="upper right", fontsize=7, handletextpad=0.3, borderaxespad=0.1, labelspacing=0.2)
fig.tight_layout(w_pad=1.0)
common.save_fig(fig, "fig3_constant")
