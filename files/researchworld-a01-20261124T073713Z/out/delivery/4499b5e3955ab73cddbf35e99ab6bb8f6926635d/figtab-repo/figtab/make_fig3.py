"""Fig. 3 (claim C4, R4): does the breadth ratio median-type / mean-type move with m? The sign depends on the budget.

usage: make_fig3.py --results DIR --out DIR

y = ratio of the breadth fractions k*/m of the median-type rules (median, plurality, Copeland) over the mean
family (HELM: mean + z-score mean; OLLB: official weighted mean + z-score mean), variant `inf1` (a target whose
first place is infeasible at the budget counts as breadth m, fraction 1). One line per budget b = 1, 2, 4 sigma
(sigma = the board's noise unit, see the text). Band / bar = CI from `m_effect_by_m` (HELM: bootstrap over the
random subset draws within m; OLLB: cluster bootstrap by family; HELM m = 57 is the full board, one draw, no CI).
Legend entries carry the slope per ln m (HELM) and the change m = 6 -> 39 (OLLB) with CIs from `m_effect_fit`.
"""
import argparse

import matplotlib.ticker
import numpy as np

import common
import style

BUD = {1.0: dict(color="#0072B2", marker="o", ls="-"), 2.0: dict(color="#000000", marker="s", ls="--"),
       4.0: dict(color="#D55E00", marker="^", ls="-.")}
HELM_PAIR = "median-type / mean+zmean"
OLLB_PAIR = "median-type / meanh+zmean"


def fmt(x):
    return f"{x:+.2f}".replace("-", "−")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    style.apply()
    e, p = common.load(a.results, "m_effect_by_m")
    f, p2 = common.load(a.results, "m_effect_fit")
    e = e[(e.variant == "inf1") & (e.statistic == "ratio")]
    f = f[f.variant == "inf1"]
    fig, (ax1, ax2) = style.figure(2.55, 1, 2, sharey=True, gridspec_kw=dict(width_ratios=[1.35, 1]))
    for bs, st in BUD.items():
        h = e[(e.regime == "helm_subset") & (e.rule_pair == HELM_PAIR) & np.isclose(e.B_sigma, bs)].sort_values("m")
        s = f[(f.regime == "helm_subset") & (f.rule_pair == HELM_PAIR) & (f.statistic == "slope_ratio_vs_ln_m") & np.isclose(f.B_sigma, bs)].iloc[0]
        lab = f"{bs:g}$\\sigma$: slope {fmt(s.slope)} [{fmt(s.ci_lo)}, {fmt(s.ci_hi)}]"
        ax1.plot(h.m, h.value, color=st["color"], ls=st["ls"], marker=st["marker"], label=lab)
        c = h.dropna(subset=["ci_lo"])
        ax1.fill_between(c.m, c.ci_lo, c.ci_hi, color=st["color"], alpha=0.14, lw=0)
        o = e[(e.regime == "ollb_free_vs_bundled") & (e.rule_pair == OLLB_PAIR) & np.isclose(e.B_sigma, bs)].sort_values("m")
        d = f[(f.regime == "ollb_free_vs_bundled") & (f.rule_pair == OLLB_PAIR) & (f.statistic == "ratio_m39_minus_m6") & np.isclose(f.B_sigma, bs)].iloc[0]
        x = np.log([6, 39])
        ax2.errorbar(o.m.values, o.value.values, yerr=[o.value - o.ci_lo, o.ci_hi - o.value], color=st["color"], ls=st["ls"],
                     marker=st["marker"], capsize=2, lw=1.1, elinewidth=0.9,
                     label=f"{bs:g}$\\sigma$: change {fmt(d.slope)} [{fmt(d.ci_lo)}, {fmt(d.ci_hi)}]")
    for ax in (ax1, ax2):
        ax.axhline(1, color="k", lw=0.8)
        ax.set_xscale("log")
        ax.xaxis.set_minor_locator(matplotlib.ticker.NullLocator())
        ax.set_xlabel("number of tasks $m$")
    ax1.set_xticks([5, 9, 15, 25, 41, 57]); ax1.set_xticklabels(["5", "9", "15", "25", "41", "57"])
    ax2.set_xticks([6, 39]); ax2.set_xticklabels(["6\n(bundled)", "39\n(sub-tasks)"]); ax2.set_xlim(4.5, 52)
    ax1.set_ylabel("breadth ratio, median-type / mean-type")
    ax1.set_title("(a) HELM MMLU, random subsets of tasks", loc="left", fontsize=style.venue()["min_font_pt"] + 0.5)
    ax2.set_title("(b) OLLB, same models", loc="left", fontsize=style.venue()["min_font_pt"] + 0.5)
    ax1.set_ylim(0.5, 3.6)
    ax1.legend(loc="upper left", title="budget; slope of ratio per $\\ln m$", title_fontsize=style.venue()["min_font_pt"], handlelength=2.2, borderaxespad=0.2)
    ax2.legend(loc="upper left", title="budget; change 6 → 39", title_fontsize=style.venue()["min_font_pt"], handlelength=2.2, borderaxespad=0.2)
    common.save_fig(fig, a.out, "fig3_m_effect", [p, p2],
                    note="variant inf1; ratio of breadth fractions median-type/mean-type per m from m_effect_by_m (CI per m), slopes from m_effect_fit; "
                         "HELM m=57 single draw without CI; OLLB mean family uses the official weighted mean (meanh) + zmean")


if __name__ == "__main__":
    main()
