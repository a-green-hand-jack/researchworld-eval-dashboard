"""Fig. 2 (claims C1, C2): price vs the per-task cap B, per rule, on the three boards; and the share of
targets for which a plan exists.

usage: make_fig2.py --results DIR --out DIR [--incumbent own]

Top row: least total boost (points; 'depth') vs B, median and inter-quartile range over the eligible
top-30 targets (`common.eligible`, the set of `headline.json`). A target without a plan at the cap
counts as infinite price, so a line starts at the first B where at least half of the targets have a
plan, and the band is drawn only where the upper quartile (and so the whole band) is finite. Bottom row:
the share of targets with a plan, which is what decides where the lines of the top row start. 'none' is the
ceiling run (no per-task cap, the scores' own ceilings only). The band is the spread over targets, not
a confidence interval. Appendix figure `fig_app_frontier.pdf`: median breadth frontier at B = 10.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FixedLocator, NullFormatter, ScalarFormatter

import common
import style

DRAWN = ["mean", "median", "min", "borda", "plurality", "copeland"]
BOARDS = [("helm_mmlu", "HELM"), ("ollb_bench", "OLLB $m{=}6$"), ("ollb_sub", "OLLB $m{=}39$")]
BTICKS = [2, 5, 10, 20, 100]
BLAB = ["2", "5", "10", "20", "none"]


def qband(x):
    x = np.asarray(x, float)
    return np.percentile(x, [25, 50, 75], method="inverted_cdf")


def plain_log(ax, ticks):
    ax.set_yscale("log")
    ax.yaxis.set_major_locator(FixedLocator(ticks))
    ax.yaxis.set_major_formatter(ScalarFormatter()); ax.yaxis.set_minor_formatter(NullFormatter())


def bcap(ax):
    ax.set_xscale("log")
    ax.xaxis.set_major_locator(FixedLocator(BTICKS)); ax.set_xticklabels(BLAB)
    ax.xaxis.set_minor_formatter(NullFormatter()); ax.minorticks_off()


def price_panel(ax, g, rules, ybot, ytop):
    for r in rules:
        d = g[g.rule == r]
        xs, lo, md, hi = [], [], [], []
        for B, h in d.groupby("B"):
            v = h.depth_star.values.astype(float)       # inf where no plan
            a, b, c = qband(v)
            if np.isfinite(b):
                xs.append(B); lo.append(a); md.append(b); hi.append(c if np.isfinite(c) else np.nan)
        if not xs:
            continue
        st = style.RULE_STYLE[r]
        ax.plot(xs, md, label=style.RULE_LABEL[r], **st)
        ax.fill_between(xs, np.maximum(lo, ybot), hi, color=st["color"], alpha=0.08, lw=0)
    ax.set_ylim(ybot, ytop)


def feas_panel(ax, g, rules):
    for r in rules:
        d = g[g.rule == r].groupby("B").feasible.mean()
        ax.plot(d.index, d.values, **style.RULE_STYLE[r])
    ax.set_ylim(-0.05, 1.05); ax.set_yticks([0, 0.5, 1]); ax.set_yticklabels(["0", ".5", "1"])


def frontier_figure(fr, pr, rules, out, inputs, B, inc):
    fig, axes = plt.subplots(1, 3, figsize=(style.venue()["text_width_in"], 2.2), sharey=False)
    for ax, (board, title) in zip(axes, BOARDS):
        f = fr[(fr.board == board) & (fr.incumbent == inc) & np.isclose(fr.B, B)].copy()
        f["dep"] = np.where(f.feasible.astype(bool), f.depth, np.inf)
        m = int(f.m.iloc[0])
        top = 0
        for r in rules:
            # on the m = 39 board the frontier is computed for the hierarchical mean (`meanh`), not the flat mean
            rr = "meanh" if (board == "ollb_sub" and r == "mean") else r
            if board == "ollb_sub":
                # targets not already first under the rule: the 30 targets of the file
                first = f[(f.rule == rr) & (f.k == 0) & f.feasible.astype(bool) & (f.depth == 0)].target
                tg = set(f[f.rule == rr].target) - set(first)
            else:
                tg = set(pr[(pr.board == board) & (pr.rule == r)].target)
            g = f[(f.rule == rr) & f.target.isin(tg)].pivot(index="target", columns="k", values="dep")
            md = np.array([qband(g[k].values)[1] for k in g.columns])
            ok = np.isfinite(md)
            if ok.any():
                top = max(top, md[ok].max())
                ax.plot(g.columns.values[ok] / m, md[ok], markevery=max(1, ok.sum() // 5), label=style.RULE_LABEL[r], **style.RULE_STYLE[r])
        ax.set_yscale("log"); ax.set_xlim(0, 1)
        ax.yaxis.set_major_formatter(ScalarFormatter()); ax.yaxis.set_minor_formatter(NullFormatter())
        ax.yaxis.set_major_locator(FixedLocator([3, 10, 30, 100, 300]))
        ax.set_title(f"({'abc'[BOARDS.index((board, title))]}) {title}" + (", hier. mean" if board == "ollb_sub" else ""), loc="left", fontsize=7.5)
        ax.set_xlabel("breadth fraction $k/m$")
    axes[0].set_ylabel(f"total boost (points), $B{{=}}{B:g}$")
    seen = {}
    for ax in axes:
        for hh, ll in zip(*ax.get_legend_handles_labels()):
            seen.setdefault(ll, hh)
    order = [style.RULE_LABEL[r] for r in rules if style.RULE_LABEL[r] in seen]
    fig.legend([seen[x] for x in order], order, ncol=len(order), loc="lower center", bbox_to_anchor=(0.5, -0.1), columnspacing=0.9, handlelength=1.8)
    fig.tight_layout()
    common.save_fig(fig, out, "fig_app_frontier", inputs, note=f"median over eligible targets; incumbent={inc}; B={B:g}; OLLB m=39 mean = hierarchical mean (meanh)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--incumbent", default="own")
    a = ap.parse_args()
    style.apply()
    pr, pp = common.load(a.results, "price")
    fr, pf = common.load(a.results, "frontier")
    pr = pr[(pr.unit == "points") & (pr.incumbent == a.incumbent)]
    el = common.eligible(pr)
    fig = plt.figure(figsize=(style.venue()["text_width_in"], 3.3))
    gs = fig.add_gridspec(2, 3, height_ratios=[2.3, 1], wspace=0.32, hspace=0.12)
    tops = {"helm_mmlu": 800, "ollb_bench": 80, "ollb_sub": 400}
    bots = {"helm_mmlu": 8, "ollb_bench": 2.5, "ollb_sub": 6}
    ticks = {"helm_mmlu": [10, 30, 100, 300], "ollb_bench": [3, 10, 30], "ollb_sub": [10, 30, 100]}
    notes = []
    for j, (board, title) in enumerate(BOARDS):
        g = el[el.board == board]
        ax1 = fig.add_subplot(gs[0, j]); ax2 = fig.add_subplot(gs[1, j], sharex=ax1)
        price_panel(ax1, g, DRAWN, bots[board], tops[board]); plain_log(ax1, ticks[board]); bcap(ax1)
        feas_panel(ax2, g, DRAWN); bcap(ax2)
        ax1.set_title(f"({'abc'[j]}) {title}" + (", flat mean" if board == "ollb_sub" else ""), loc="left", fontsize=7.5)
        ax1.tick_params(labelbottom=False)
        ax2.set_xlabel("per-task cap $B$ (points)")
        if j == 0:
            ax1.set_ylabel("least total boost (points)"); ax2.set_ylabel("share with\na plan")
        notes.append(f"{board}: {g.groupby('rule').target.nunique().min()}-{g.groupby('rule').target.nunique().max()} targets")
    h, l = ax1.get_legend_handles_labels()
    fig.legend(h, l, ncol=len(l), loc="lower center", bbox_to_anchor=(0.5, -0.09), columnspacing=0.9, handlelength=1.8)
    common.save_fig(fig, a.out, "fig2_frontier", [pp], note="; ".join(notes) + f"; incumbent={a.incumbent}; unit=points")
    frontier_figure(fr, el, DRAWN, a.out, [pf, pp], 10.0, a.incumbent)


if __name__ == "__main__":
    main()
