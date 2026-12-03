"""Main-text figure `fig3_slopes` (claims C4 and C11, R4 and R7): the effect of the number of tasks m is two quantities that disagree.

usage: make_fig3_slopes.py --results DIR --out DIR [--mode own]

HELM random subsets of m subjects (cells = subset draws). For each cap b (in task standard deviations, a sqrt(2) grid):
the slope over ln m of the ratio median-type / mean-type, (a) of the breadth fraction k/m and (b) of the depth per task
(least total boost over m, in sigma units). Matched feasibility: only the targets feasible under every compared rule at that b;
unconditional: an infeasible plan counts as k/m = 1 (`inf1`, k/m only; depth per task is undefined without a plan).
Bands are 95% intervals (cell bootstrap, `aprime_slopes`); the grey band is the +-0.05 equivalence margin of R7; b = 2 sigma is the
primary cap of R4. Median-type = median, plurality, Copeland pooled; mean family = mean, z-mean. Numbers come from `aprime_slopes`.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np

import common
import style

MARGIN = 0.05
TXT = lambda x: f"{x:+.2f}".replace("-", "−")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--mode", default="own")
    a = ap.parse_args()
    style.apply()
    s, p = common.load(a.results, "aprime_slopes")
    s = s[(s.regime == "helm_subset") & (s["mode"] == a.mode) & (s.rule_a == "median-type") & (s.operation == "ratio") & (s.mean_family == "mean+zmean")]
    fig, axes = plt.subplots(1, 2, figsize=style.size("full", 0.45), sharey=True)
    panels = [("k_over_m", "(a) breadth fraction $k/m$"), ("depth_sigma_per_task", "(b) depth per task (in $\\sigma$)")]
    for ax, (metric, title) in zip(axes, panels):
        ax.axhspan(-MARGIN, MARGIN, color="#bbbbbb", alpha=0.45, lw=0, zorder=0)
        ax.axhline(0, color="#555555", lw=0.6, zorder=1)
        ax.axvline(2.0, color="#555555", lw=0.6, ls=":", zorder=1)
        for variant, col, ls, mk, lab in (("inf1", "#7f7f7f", "--", "o", "unconditional"), ("matched", "#000000", "-", "s", "matched feasibility")):
            g = s[(s.metric == metric) & (s.variant == variant)].sort_values("b_sigma")
            if g.empty:
                continue
            ax.fill_between(g.b_sigma, g.ci_lo, g.ci_hi, color=col, alpha=0.18, lw=0)
            ax.plot(g.b_sigma, g.slope_per_ln_m, color=col, ls=ls, marker=mk, ms=2.6, lw=1.1, label=lab)
        ax.set_xscale("log", base=2)
        ax.set_xticks([0.25, 0.5, 1, 2, 4, 8, 16]); ax.set_xticklabels(["1/4", "1/2", "1", "2", "4", "8", "16"])
        ax.set_xlabel("per-task cap $b$ ($\\sigma$)")
        ax.set_title(title, fontsize=style.venue()["min_font_pt"] + 1, loc="left")
        ax.grid(alpha=0.25, lw=0.4)
        g = s[(s.metric == metric) & (s.variant == "matched") & (s.b_sigma == 2.0)].iloc[0]
        ax.text(0.03, 0.62 if metric == "k_over_m" else 0.93, f"at $2\\sigma$:\n{TXT(g.slope_per_ln_m)}\n[{TXT(g.ci_lo)}, {TXT(g.ci_hi)}]",
                transform=ax.transAxes, ha="left", va="top", fontsize=7)
    axes[0].set_ylabel("slope per $\\ln m$ of the ratio\nmedian-type / mean-type")
    axes[0].legend(loc="upper left", fontsize=7, frameon=False)
    common.save_fig(fig, a.out, "fig3_slopes", [p], note=f"mode={a.mode}; helm subsets; grey band = R7 equivalence margin +-{MARGIN}")


if __name__ == "__main__":
    main()
