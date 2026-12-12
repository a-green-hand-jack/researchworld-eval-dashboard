"""Fig. 3 (claim C4, headline): does the breadth gap between median-type and mean-type rules move with m?

usage: make_fig3.py --results DIR --out DIR [--variant inf1]

One panel per per-task cap b (the primary, pre-registered one is 2 sigma) in {1, 2, 4} sigma (the sign of the slope depends on it, so all three are
shown). y: breadth-fraction ratio k*/m of the median-type rules (median, plurality, Copeland)
over the mean-type rules (mean, z-mean), log scale, 1 = parity; x: number of tasks m, log scale.
HELM: random task subsets of the same models (m = 5 ... 57), points are the values of
`m_effect_by_m` (band: 95% percentile bootstrap over subset draws; none at m = 57, a single draw). OLLB: m = 6 (benchmark level, bundled) and m = 39 (sub-task
level, free), the same pair as R4. The printed slope and its cluster-bootstrap CI are the R4
statistic for the aggregate (black). `variant` is the file's: 'inf1' counts an infeasible plan
as breadth fraction 1 (the variant of the verdict), 'feasible' drops those cells.
"""
import argparse

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.ticker import NullFormatter

import common
import style

PAIRS = [("median-type", "median-type", dict(color="0.0", marker="o", ls="-", lw=1.8)),
         ("median", "median", style.RULE_STYLE["median"]),
         ("plurality", "plurality", style.RULE_STYLE["plurality"]),
         ("copeland", "Copeland", style.RULE_STYLE["copeland"])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--variant", default="inf1")
    a = ap.parse_args()
    style.apply()
    f, p = common.load(a.results, "m_effect_fit")
    f = f[(f.variant == a.variant)]
    bm, pbm = common.load(a.results, "m_effect_by_m")
    bm = bm[(bm.variant == a.variant) & (bm.statistic == "ratio")]

    def per_m(regime, b, pair):
        """(m, value, lo, hi) rows of `m_effect_by_m`; lo/hi are NaN where the interval is undefined (HELM m = 57: one draw)."""
        g = bm[(bm.regime == regime) & (bm.B_sigma == b) & (bm.rule_pair == pair)].sort_values("m")
        return g[["m", "value", "ci_lo", "ci_hi"]].to_numpy().T
    fig, axes = plt.subplots(1, 3, figsize=style.size("full", 0.4), sharey=True)
    for ax, b in zip(axes, (1.0, 2.0, 4.0)):
        for key, label, st in PAIRS:
            st = dict(st); lw = st.pop("lw", 1.0)
            h = f[(f.regime == "helm_subset") & (f.B_sigma == b) & (f.statistic == "slope_ratio_vs_ln_m") &
                  (f.rule_pair == f"{key} / mean+zmean" if key != "median-type" else f.rule_pair == "median-type / mean+zmean")]
            if h.empty:
                continue
            m_, v_, lo_, hi_ = per_m("helm_subset", b, h.rule_pair.iloc[0])
            ax.plot(m_, v_, lw=lw, ms=2.8, markevery=1, label=label, **st)
            if key == "median-type":
                ok = ~np.isnan(lo_)
                ax.fill_between(m_[ok], lo_[ok], hi_[ok], color=st["color"], alpha=0.2, lw=0)
            o = f[(f.regime == "ollb_free_vs_bundled") & (f.B_sigma == b) & (f.statistic == "ratio_m39_minus_m6") &
                  (f.rule_pair == (f"{key} / meanh+zmean"))]
            if len(o):
                m2, v2, lo2, hi2 = per_m("ollb_free_vs_bundled", b, o.rule_pair.iloc[0])
                st2 = dict(st); st2["marker"] = "D" if key == "median-type" else st["marker"]
                st2["ls"] = (0, (1, 1.5)); st2["markerfacecolor"] = "white"
                ax.plot(m2, v2, lw=lw * 0.8, ms=3.2, **st2)
                if key == "median-type":
                    ax.errorbar(m2, v2, yerr=[v2 - lo2, hi2 - v2], fmt="none", ecolor=st["color"], elinewidth=0.9, capsize=1.8)
            if key == "median-type":
                ax.text(0.04, 0.96, f"HELM {h.slope.iloc[0]:+.2f} [{h.ci_lo.iloc[0]:+.2f}, {h.ci_hi.iloc[0]:+.2f}]".replace("-", "\u2212"),
                        transform=ax.transAxes, va="top", ha="left", fontsize=7)
                if len(o):
                    ax.text(0.04, 0.88, f"OLLB $\\Delta$ {o.slope.iloc[0]:+.2f} [{o.ci_lo.iloc[0]:+.2f}, {o.ci_hi.iloc[0]:+.2f}]".replace("-", "\u2212"),
                            transform=ax.transAxes, va="top", ha="left", fontsize=7)
        ax.axhline(1, color="k", lw=0.6)
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xticks([5, 15, 57]); ax.set_xticklabels(["5", "15", "57"]); ax.xaxis.set_minor_formatter(NullFormatter())
        ax.set_yticks([0.3, 1, 3, 10]); ax.set_yticklabels(["0.3", "1", "3", "10"]); ax.yaxis.set_minor_formatter(NullFormatter())
        ax.set_ylim(0.25, 16)
        ax.set_title(f"({'abc'[(1.0, 2.0, 4.0).index(b)]}) $b={b:g}\\sigma$" + (" (primary)" if b == 2.0 else ""), loc="left",
                     fontweight="bold" if b == 2.0 else "normal")
        ax.set_xlabel("tasks $m$")
    axes[0].set_ylabel("breadth ratio (rule / mean-type)")
    h, l = axes[0].get_legend_handles_labels()
    h += [plt.Line2D([], [], color="0.3", ls="-"), plt.Line2D([], [], color="0.3", ls=(0, (1, 1.5)), marker="D", mfc="white", ms=3.2)]
    h += [plt.Rectangle((0, 0), 1, 1, color="0.0", alpha=0.2, lw=0)]
    l += ["HELM subsets", "OLLB $m=6\\to39$", "95% CI of median-type (none at $m=57$)"]
    fig.legend(h, l, ncol=3, loc="lower center", bbox_to_anchor=(0.5, -0.2), columnspacing=1.0, handlelength=1.8)
    fig.tight_layout()
    common.save_fig(fig, a.out, "fig3_mscale", [p, pbm],
                    note=f"variant={a.variant}; HELM: solid, OLLB m=6 -> 39 (bundled -> free): dotted, open markers")


if __name__ == "__main__":
    main()
