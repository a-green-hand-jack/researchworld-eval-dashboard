"""Fig. 3 (claim C4, headline; R4): does the median-type / mean-type breadth ratio move with m?

usage: make_fig3.py --results DIR --out DIR [--variant inf1]

All numbers are read from `m_effect_fit` (analysis' own fit rows), nothing is refit here.
One panel per rule group (pooled median-type = the R4 quantity, median, plurality, Copeland); x = m
on a log axis, y = ratio of the group's breadth fraction k*/m to that of the mean family
(mean + z-mean), from the `by_m` column. One curve per budget b = 1, 2, 4 task standard deviations,
all on the same axes (the sign of the slope changes with b). Filled markers: HELM random subject
subsets (m = 5 ... 57); hollow markers: OLLB, bundled plans at m = 6 and free plans at m = 39 (two
granularities of the same models, reference rule `meanh` at m = 39), joined by a dotted line.
Below each panel: the slope of the HELM ratio per unit ln m with its cluster-bootstrap CI (analysis').
`variant` is the infeasible-handling variant (inf1: an infeasible cell counts as breadth fraction 1).
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np

import common
import style

PAIRS = [("pooled", "median-type / mean+zmean", "median-type / meanh+zmean", "median-type (pooled)"),
         ("median", "median / mean+zmean", "median / meanh+zmean", "median"),
         ("plurality", "plurality / mean+zmean", "plurality / meanh+zmean", "plurality"),
         ("copeland", "copeland / mean+zmean", "copeland / meanh+zmean", "Copeland")]
BSTYLE = {1.0: dict(color="#5B2A86", marker="o", ls="--"),
          2.0: dict(color="#1F9E89", marker="s", ls="-"),
          4.0: dict(color="#D9A100", marker="^", ls="-.")}


def by_m(s):
    return {int(k): float(v) for k, v in (kv.split(":") for kv in s.split(";"))}


def pick(fit, regime, pair, stat, b, variant):
    d = fit[(fit.regime == regime) & (fit.variant == variant) & (fit.rule_pair == pair) & (fit.statistic == stat) & np.isclose(fit.B_sigma, b)]
    assert len(d) == 1, (regime, pair, stat, b, len(d))
    return d.iloc[0]


def num(x):
    return f"{x:+.2f}".replace("-", "−")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--variant", default="inf1")
    a = ap.parse_args()
    style.apply()
    fit, pf = common.load(a.results, "m_effect_fit")
    curve, pc = common.load(a.results, "m_effect_curve")
    fig, axes = plt.subplots(1, 4, figsize=(5.5, 2.3), sharex=True)
    fs = style.venue()["min_font_pt"]
    for ax, (key, ph, po, lab) in zip(axes, PAIRS):
        for b, st in BSTYLE.items():
            r = pick(fit, "helm_subset", ph, "slope_ratio_vs_ln_m", b, a.variant)
            bm = by_m(r.by_m)
            x = sorted(bm)
            ax.plot(x, [bm[i] for i in x], color=st["color"], marker=st["marker"], ls=st["ls"], ms=3)
            cv = curve[(curve.regime == "helm_subset") & (curve.variant == a.variant) & (curve.rule_pair == ph) & (curve.statistic == "ratio") & np.isclose(curve.B_sigma, b) & (curve.n_draws > 1)].sort_values("m")
            ax.fill_between(cv.m, cv.q10, cv.q90, color=st["color"], alpha=0.10, lw=0)
            ro = pick(fit, "ollb_free_vs_bundled", po, "ratio_m39_minus_m6", b, a.variant)
            om = by_m(ro.by_m)
            ax.plot(sorted(om), [om[i] for i in sorted(om)], color=st["color"], marker=st["marker"], mfc="white", mew=0.9, ls=":", lw=0.9, ms=4)
            ax.text(0.5 + 0.0, -0.5 - 0.115 * list(BSTYLE).index(b), f"{num(r.slope)} [{num(r.ci_lo)},{num(r.ci_hi)}]".replace("+", ""),
                    transform=ax.transAxes, ha="center", va="top", fontsize=fs, color=st["color"])
        ax.axhline(1, color="k", lw=0.6)
        ax.set_xscale("log"); ax.set_xticks([5, 15, 50]); ax.set_xticklabels(["5", "15", "50"]); ax.minorticks_off(); ax.set_xlim(4.2, 70)
        ax.set_xlabel("tasks $m$"); ax.set_title(lab, loc="left", fontsize=fs + 0.5)
    axes[0].set_ylabel("breadth ratio to mean family", fontsize=fs + 0.5)
    fig.text(0.1, 0.285, "HELM slope of the ratio per unit $\\ln m$ [95% CI]:", ha="left", va="top", fontsize=fs)
    h = [plt.Line2D([], [], color=s["color"], marker=s["marker"], ls=s["ls"], ms=3, label=f"$b={b:g}\\sigma$") for b, s in BSTYLE.items()]
    h += [plt.Line2D([], [], color="0.3", marker="o", ls="-", ms=3, label="HELM subsets"),
          plt.Line2D([], [], color="0.3", marker="o", mfc="white", ls=":", ms=4, label="OLLB $m=6,39$")]
    fig.legend(handles=h, ncol=5, loc="lower center", bbox_to_anchor=(0.55, -0.02), columnspacing=1.0, handletextpad=0.3)
    fig.subplots_adjust(left=0.1, right=0.995, top=0.9, bottom=0.46, wspace=0.28)
    common.save_fig(fig, a.out, "fig3_meffect", [pf, pc],
                    note=f"variant={a.variant}; ratio by m from by_m of slope_ratio_vs_ln_m rows (HELM subsets) and ratio_m39_minus_m6 rows "
                         "(OLLB, reference meanh+zmean at m=39); printed numbers: slope and CI of slope_ratio_vs_ln_m for b=1,2,4 sigma, "
                         "cluster bootstrap by analysis; OLLB change with CI is in the appendix table")


if __name__ == "__main__":
    main()
