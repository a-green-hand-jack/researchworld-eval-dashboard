"""Fig 2 (claim C1): noise calibration of reversals of the top pairs. For each of the 15 pairs among the top six items of every leaderboard,
the fraction of bootstrap resamples that reverse the full-fit order (p_flip_obs) against the prediction Phi(-z) (p_flip_pred),
averaged within bins of the prediction (>= 10 pairs per point); dashed line = y=x.
Series: model SE (vote-level bootstrap, filled), cluster SE (cluster bootstrap, hollow), split-half (top chosen on one half,
flip judged on the other, crosses), and the same full-fit/model-SE series on the BT-twin (outcomes re-simulated from the fitted BT,
grey line: what a correctly specified model gives under this procedure).
Input: calibration.csv.gz, calibration_summary.csv (slope of the model-SE series, shown only where it is estimable)."""
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import common
from style import DESIGNS, TEXT_IN, apply, MUTED

apply()
C = common.need(common.read("calibration.csv.gz"), ["data", "design", "replicate_id", "selection", "p_flip_obs", "p_flip_pred", "se_kind"], "calibration")
S = common.need(common.read("calibration_summary.csv"), ["design", "se_kind", "selection", "data", "slope", "slope_ci_lo", "slope_ci_hi"], "calibration_summary")
FULL, SPLIT = "full-fit top pairs", "split-half (chosen on A, flip judged on B)"
order = ["crowd", "expert", "llm_judge", "sports"]
edges = np.array([0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5])


def binned(d):
    b = np.digitize(d.p_flip_pred, edges[1:-1])
    xs, ys = [], []
    for i in range(len(edges) - 1):
        m = b == i
        if m.sum() >= 10:
            xs.append(d.p_flip_pred[m].mean()); ys.append(d.p_flip_obs[m].mean())
    return xs, ys


fig, axes = plt.subplots(1, 4, figsize=(TEXT_IN, 1.6), sharex=True, sharey=True)
for ax, design in zip(axes, order):
    d = C[C.design == design]
    st = DESIGNS[design]
    ax.plot([0, 0.5], [0, 0.5], ls="--", color=MUTED, lw=0.8)
    x, y = binned(d[(d.data == "bt-twin") & (d.selection == FULL) & (d.se_kind == "vote")])
    ax.plot(x, y, color="#aaaaaa", lw=2.2, zorder=1)
    x, y = binned(d[(d.data == "observed") & (d.selection == FULL) & (d.se_kind == "cluster")])
    ax.plot(x, y, color=st["color"], marker=st["marker"], ms=4, mfc="white", lw=0.8, ls=":", zorder=2)
    x, y = binned(d[(d.data == "observed") & (d.selection == SPLIT)])
    ax.plot(x, y, color=st["color"], marker="x", ms=3.5, mew=0.9, lw=0.7, ls="-.", zorder=2)
    dm = d[(d.data == "observed") & (d.selection == FULL) & (d.se_kind == "vote")]
    x, y = binned(dm)
    ax.plot(x, y, color=st["color"], marker=st["marker"], ms=4, zorder=3)
    if len(x) < 3:  # nothing to calibrate against: say so instead of drawing one point
        ax.text(0.5, 0.62, f"no calibration range\n(full fit): max predicted {dm.p_flip_pred.max():.2f},\nmax observed {dm.p_flip_obs.max():.2f}",
                transform=ax.transAxes, ha="center", va="center", fontsize=7)
    else:
        s = S[(S.design == design) & (S.data == "observed") & (S.selection == "full-fit") & (S.se_kind == "vote")].drop_duplicates("design")
        if len(s) and np.isfinite(s.slope_ci_hi.iloc[0]) and s.slope_ci_hi.iloc[0] < 5:
            ax.text(0.04, 0.80, f"slope {s.slope.iloc[0]:.2f}", transform=ax.transAxes, fontsize=7, color=MUTED)
    ax.set_title(st["label"].split(" (")[0], fontsize=8)
    ax.set_xlim(0, 0.5); ax.set_ylim(0, 0.5); ax.set_aspect("equal")
    ax.text(0.97, 0.05, f"{dm.replicate_id.nunique()} boards", transform=ax.transAxes, ha="right", fontsize=7, color=MUTED)
    ax.set_xticks([0, 0.25, 0.5]); ax.set_yticks([0, 0.25, 0.5])
    ax.set_xticklabels(["0", ".25", ".5"]); ax.set_yticklabels(["0", ".25", ".5"])
axes[0].set_ylabel("observed flip rate")
fig.legend(handles=[Line2D([], [], color=MUTED, marker="o", ms=4, label="model SE"),
                        Line2D([], [], color=MUTED, marker="o", ms=4, mfc="white", ls=":", label="cluster SE"),
                        Line2D([], [], color=MUTED, marker="x", ms=3.5, ls="-.", label="split-half"),
                        Line2D([], [], color="#aaaaaa", lw=2.2, label="BT twin")],
           loc="upper center", ncol=4, fontsize=7, handlelength=1.8, columnspacing=1.2, bbox_to_anchor=(0.5, -0.02))
fig.supxlabel(r"predicted flip probability $\Phi(-z)$", fontsize=8, y=0.03)
fig.tight_layout(w_pad=0.6)
common.save_fig(fig, "fig2_calibration")
