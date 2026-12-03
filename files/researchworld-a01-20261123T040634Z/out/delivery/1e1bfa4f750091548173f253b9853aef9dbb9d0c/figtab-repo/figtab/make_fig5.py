"""Appendix figure `fig_app_predictors` (claim C6), and Fig. 5 `fig5_calibration` (claim C8): what predicts price within a rule, and is the boost cap B in the observed range.

usage: make_fig5.py --results DIR --out DIR [--B 10]

(a) leave-one-family-out R^2 of log price on the rule's own gap to the incumbent, per rule and board
(`predictors_within`, cluster-bootstrap CI); (b) change in R^2 when dispersion and correlation are
added to the gap (CI of the paired difference), same rows; (c) observed gains of fine-tuned models
over their base model, per parent-size bucket (`calibration_summary`): median task gain and 90th
percentile with CI, against the cap grid B of the price experiments as horizontal lines.
The cross-board fit of the pre-registered R3 (`predictors`) is not drawn: its R^2 is dominated by
the scale mismatch between boards (see Table 3).
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import common
import style

RULES = ["mean", "zmean", "median", "min", "borda", "plurality", "copeland"]
BOARDS = [("helm_mmlu", "o", "HELM"), ("ollb_bench", "s", "OLLB $m{=}6$"), ("ollb_sub", "D", "OLLB $m{=}39$")]
BUCKETS = ["<3B", "3-9B", "9-20B", "20-40B", ">40B"]
XMIN = -0.3


def dots(ax, df, col, lo, hi, rules, clip=None):
    for i, r in enumerate(rules):
        for j, (b, mk, _) in enumerate(BOARDS):
            g = df[(df.board == b) & (df.rule == r)]
            if g.empty or not np.isfinite(g[col].iloc[0]):
                continue
            v, a, c = g[col].iloc[0], g[lo].iloc[0], g[hi].iloc[0]
            y = i + (j - 1) * 0.24
            col_ = style.RULE_STYLE[r]["color"]
            a2 = max(a, clip) if clip is not None and np.isfinite(a) else a
            ax.plot([a2, c], [y, y], color=col_, lw=1.0)
            if clip is not None and np.isfinite(a) and a < clip:
                ax.plot([clip], [y], marker="<", color=col_, ms=3)
            ax.plot([v], [y], marker=mk, color=col_, ls="none", ms=3.5, mfc=col_)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--B", type=float, default=10.0)
    a = ap.parse_args()
    style.apply()
    w, pw = common.load(a.results, "predictors_within")
    cs, pc = common.load(a.results, "calibration_summary")
    w = w[np.isclose(w.B, a.B)]
    fig, axes = plt.subplots(1, 2, figsize=style.size("full", 0.45), gridspec_kw=dict(wspace=0.12))
    gap = w[w.model == "gap"]
    both = w[w.model == "gap+disp+corr"]
    dots(axes[0], gap, "r2_lofo", "ci_lo", "ci_hi", RULES, clip=XMIN)
    axes[0].set_xlim(XMIN, 1.02); axes[0].axvline(0.9, color="0.4", lw=0.6, ls=":")
    axes[0].set_title("(a) gap only: held-out R²", loc="left", fontsize=7)
    dots(axes[1], both, "delta_vs_gap", "delta_ci_lo", "delta_ci_hi", RULES)
    axes[1].axvline(0, color="k", lw=0.6)
    axes[1].set_title("(b) added by disp., corr.", loc="left", fontsize=7)
    axes[1].set_xlim(-0.85, 0.85)
    for ax in axes[:2]:
        ax.set_yticks(range(len(RULES)))
        ax.set_yticklabels([style.RULE_LABEL[r].split(" (")[0] for r in RULES] if ax is axes[0] else [])
        ax.invert_yaxis(); ax.grid(axis="y", alpha=0)
    axes[0].set_xlabel("R²"); axes[1].set_xlabel("ΔR²")
    hb = [plt.Line2D([], [], marker=mk, color="0.3", ls="none", ms=3.5) for (_, mk, _) in BOARDS]
    fig.legend(hb, [nm for (_, _, nm) in BOARDS], ncol=3, loc="lower left", bbox_to_anchor=(0.3, -0.2), columnspacing=0.9, handletextpad=0.2)
    common.save_fig(fig, a.out, "fig_app_predictors", [pw], note=f"B={a.B:g}; within-board leave-one-family-out")

    calibration(cs, a.out, pc)


def calibration(cs, out, pc):
    """Share of tasks (a) and of fine-tuned children (b) whose observed gain over the base model is at least B."""
    cols = ["#440154", "#3B528B", "#21908C", "#5DC863", "#E6B800"]
    mks = ["o", "s", "^", "D", "v"]
    Bs = [1, 2, 5, 10, 20, 30]
    fig, axes = plt.subplots(1, 2, figsize=style.size("full", 0.4), sharey=True)
    n = cs[cs.statistic == "median_task_gain"].set_index("size_bucket")
    for ax, stat, title in zip(axes, ("share_task_gain_ge_{}", "share_child_maxgain_ge_{}"),
                               ("(a) tasks with gain $\\geq B$", "(b) children with a task gain $\\geq B$")):
        for c, mk, bkt in zip(cols, mks, BUCKETS):
            v, lo, hi = [], [], []
            for B in Bs:
                g = cs[(cs.size_bucket == bkt) & (cs.statistic == stat.format(B))]
                v.append(g.value.iloc[0]); lo.append(g.ci_lo.iloc[0]); hi.append(g.ci_hi.iloc[0])
            ax.plot(Bs, v, color=c, marker=mk, ms=3.2, label=f"{bkt} (n={int(n.n_children[bkt])}, {int(n.n_bases[bkt])} bases)")
            ax.fill_between(Bs, lo, hi, color=c, alpha=0.08, lw=0)
        ax.set_xscale("log"); ax.set_xticks(Bs); ax.set_xticklabels([str(b) for b in Bs]); ax.minorticks_off()
        ax.set_xlabel("per-task gain $B$ (points)"); ax.set_title(title, loc="left", fontsize=7.5)
        ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("share observed")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.2), columnspacing=0.9, handletextpad=0.3)
    fig.tight_layout(w_pad=0.6)
    common.save_fig(fig, out, "fig5_calibration", [pc], note="share of task gains / of children's best task gain at least B, by parent-size bucket; bands: 95% CI (bootstrap by base model)")


if __name__ == "__main__":
    main()
