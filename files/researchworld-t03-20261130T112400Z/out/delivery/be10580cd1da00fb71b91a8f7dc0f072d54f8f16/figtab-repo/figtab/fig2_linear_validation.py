"""Fig 2 (claim C0, appendix): predicted vs simulated run-to-run reproducibility on games with known Shapley values.

Reads linear_validation (analysis, E1): one row per (game, arm, n_samples) with the analytic
prediction (`*_pred`, from the exact covariance of the sampling estimator) and the simulated value
(`*_sim`, R runs of the real estimator). Left: top-1 equal; right: top-3 Jaccard. Points on the
diagonal = the measures behave as theory says. The table carries no interval for `*_sim`; the spread of
the points around the diagonal across games is what is drawn, and mean |pred - sim| is printed.
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402

ARMS = {"E": ("plain permutation sampling", style.OI["orange"], "o"),
        "D": ("antithetic permutation", style.OI["blue"], "s")}
PANELS = [("top1", "top-1 equal"), ("jac3", "top-3 Jaccard")]


def main(results_dir, out):
    style.apply()
    lv, src = io.load(results_dir, "linear_validation")
    lv = lv[(lv.n_samples > 0) & lv.arm.isin(ARMS)]
    fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_W, style.TEXT_W * 0.5), sharex=True, sharey=True)
    for ax, (key, title) in zip(axes, PANELS):
        ax.plot([0, 1], [0, 1], color=style.MUTED, lw=0.7, ls=(0, (3, 2)), zorder=1)
        for arm, (label, c, mk) in ARMS.items():
            g = lv[lv.arm == arm]
            ax.scatter(g[f"{key}_pred"], g[f"{key}_sim"], s=9, marker=mk, color=c, alpha=0.55,
                       linewidths=0, label=label, zorder=2)
        err = (lv[f"{key}_pred"] - lv[f"{key}_sim"]).abs().mean()
        ax.set_title(f"{title}: mean |pred. - sim.| = {err:.3f}", fontsize=style.PT)
        ax.set_xlim(0, 1.02); ax.set_ylim(0, 1.02)
        ax.set_xlabel("predicted reproducibility")
    axes[0].set_ylabel("simulated reproducibility")
    axes[0].legend(loc="lower right", frameon=False, markerscale=1.6)
    fig.tight_layout()
    fig.savefig(out)
    print(f"Fig2 <- {src}; games={lv.game.nunique()}, points={len(lv)}; no per-point interval in the table")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("results_dir"); ap.add_argument("out")
    main(**vars(ap.parse_args()))
