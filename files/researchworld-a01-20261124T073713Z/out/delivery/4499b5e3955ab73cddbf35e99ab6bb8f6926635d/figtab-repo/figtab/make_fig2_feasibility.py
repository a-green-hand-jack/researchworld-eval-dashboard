"""Fig. 2 (claims C2, C5-adjacent): price of first place per rule over all targets, three boards.

usage: make_fig2.py --results DIR --out DIR [--incumbent own]

Top row: share of targets for which first place is feasible at per-task cap B (the
empirical CDF of the minimum feasible cap B*, own incumbent). Bottom row: breadth fraction
k*/m at the least feasible breadth, median over the targets that are feasible at B, band
= interquartile range over targets; points with fewer than 5 feasible targets are not drawn.
Targets: HELM all 79 models, OLLB top 30. B = 100 points is the board ceiling (no cap).
"""
import argparse

import matplotlib.ticker
import numpy as np

import common
import style

RULES = ["mean", "median", "min", "borda", "plurality", "copeland"]
BOARDS = ["helm_mmlu", "ollb_bench", "ollb_sub"]
MIN_N = 5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--incumbent", default="own")
    a = ap.parse_args()
    style.apply()
    pr, p = common.load(a.results, "price")
    pr = pr[pr.incumbent == a.incumbent]
    fig, axs = style.figure(3.3, 2, 3, sharex="col")
    Bs = sorted(pr.B.unique())
    for j, board in enumerate(BOARDS):
        d = pr[pr.board == board]
        m = int(d.m.iloc[0]); n = d.target.nunique()
        axs[0, j].set_title(f"{style.BOARD_LABEL[board]}\n{n} targets", loc="left", fontsize=style.venue()["min_font_pt"] + 0.5)
        for r in RULES:
            st = style.RULE_STYLE[r]
            dr = d[d.rule == r]
            bstar = dr.groupby("target").B_star.first().sort_values().values
            xs = np.concatenate([[bstar.min()], bstar])
            axs[0, j].step(xs, np.arange(len(xs)) / len(bstar), where="post", color=st["color"], ls=st["ls"],
                           label=style.RULE_LABEL[r])
            ks, lo, hi, xb = [], [], [], []
            for B in Bs:
                f = dr[(dr.B == B) & dr.feasible.astype(bool)]
                if len(f) < MIN_N:
                    continue
                v = f.k_star.values / m
                xb.append(B); ks.append(np.median(v)); lo.append(np.quantile(v, .25)); hi.append(np.quantile(v, .75))
            if xb:
                axs[1, j].plot(xb, ks, color=st["color"], ls=st["ls"], marker=st["marker"])
                axs[1, j].fill_between(xb, lo, hi, color=st["color"], alpha=0.07, lw=0)
        for i in (0, 1):
            axs[i, j].set_xscale("log")
        axs[1, j].set_xticks(Bs); axs[1, j].set_xticklabels([f"{b:g}" for b in Bs])
        axs[1, j].xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        axs[0, j].set_xlim(Bs[0] * 0.8, 120); axs[0, j].set_ylim(0, 1.02)
        axs[1, j].set_ylim(0, 1.02)
        axs[1, j].set_xlabel("per-task cap $B$ (points)")
    axs[0, 0].set_ylabel("share feasible")
    axs[1, 0].set_ylabel("least breadth / $m$")
    for i in (0, 1):
        for j in (1, 2):
            axs[i, j].tick_params(labelleft=False)
    h, l = axs[0, 0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside lower center", ncol=6, columnspacing=0.9, handlelength=1.8)
    common.save_fig(fig, a.out, "fig2_price", [p],
                    note=f"incumbent={a.incumbent}; top: ECDF of B_star over targets; bottom: median and IQR of k_star/m over "
                         f"feasible targets, drawn when at least {MIN_N} targets are feasible; B=100 is no cap")


if __name__ == "__main__":
    main()
