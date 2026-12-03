"""F4b (appendix): the H-regime diagnostic. ESS ratio of SADE, SRS + difference estimator and Best-k from sources
against S/k on Open-LLM main (family-blocked split, group level as delivered in hregime.csv: geometric mean over
the 4 benchmarks, log-scale family-bootstrap CI), one line per number of sources S, points at k = 10, 20, 50, 100.
If S/k alone governed the ratio, the lines would lie on one curve. S = 58 is the Open-LLM subsample at HELM's
source count. Each panel states theta = beta_S + beta_k of the matching-free regression (T6; 0 if S/k alone
governed the ratio) with its CI and delivered verdict, with and without the S = 10 cells. HELM and low-signal are not drawn: S is confounded with the group there (Outline item 8).
Exploratory (Brief rev. 10-12); Best-k is exploratory (dagger).
"""
import matplotlib.pyplot as plt
import matplotlib.ticker as mt
import numpy as np
import style
from common import *
from f4_regime_k_S import shade

S_ORDER = ["10", "30", "58", "100", "all"]
S_SHADE = {"10": 0.35, "30": 0.5, "58": 0.65, "100": 0.82, "all": 1.0}
METHODS = ["SADE", "SRS_DIFF", "BESTK"]
TITLE = {"SADE": "SADE", "SRS_DIFF": "SRS + difference est.", "BESTK": "Best-$k$ from sources†"}
G = "openllm_main"


def fmt(x):
    return f"{x:.3f}".replace("-", "\u2212")


def theta_note(reg, m):
    """theta = beta_S + beta_k of the matching-free regression (T6), as delivered, with its verdict."""
    t = cell(reg, method=m, sensitivity="all_S", param="theta").iloc[0]
    w = cell(reg, method=m, sensitivity="without_S10", param="theta").iloc[0]
    return (f"{t['verdict']}\n\u03b8 = {fmt(t['estimate'])}\n[{fmt(t['ci_lo'])}, {fmt(t['ci_hi'])}]\n"
            f"no S=10: {fmt(w['estimate'])}\n[{fmt(w['ci_lo'])}, {fmt(w['ci_hi'])}]")


def main():
    a = parser(__doc__).parse_args()
    style.apply()
    h = load(a.results, "hregime", a.pilot)
    h = cell(h, level="group", group=G, split="interp")
    reg = load(a.results, "hregime_regression", a.pilot)
    fig, axes = plt.subplots(1, len(METHODS), figsize=(style.TEXT_WIDTH, 2.5), sharex=True, sharey=True)
    for ax, m in zip(axes, METHODS):
        for S in S_ORDER:
            r = cell(h, method=m, S=S).sort_values("S_over_k")
            if r.empty:
                continue
            c = shade(GROUP_COLOR[G], S_SHADE[S])
            ax.fill_between(r["S_over_k"], np.exp(r["ci_lo"]), np.exp(r["ci_hi"]), color=c, alpha=0.25, lw=0)
            ax.plot(r["S_over_k"], r["ess_ratio"], "-o", color=c, ms=3, label=f"S={S}")
        ax.axhline(1.0, color="black", lw=0.8)
        ax.axhline(1.25, color="black", lw=0.8, ls=(0, (3, 2)))
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_title(TITLE[m], loc="left", fontsize=style.LABEL)
        ax.text(0.97, 0.04, theta_note(reg, m), transform=ax.transAxes, ha="right", va="bottom", fontsize=7,
                linespacing=1.2, bbox=dict(fc="white", ec="none", alpha=0.0, pad=1.0))
        ax.set_xlabel("$S/k$")
    ax = axes[0]
    ax.set_ylim(0.05, 12)  # room under the lines for the regression note
    ax.set_yticks([0.25, 0.5, 1, 2, 4, 8])
    ax.yaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.yaxis.set_minor_formatter(mt.NullFormatter())
    for ax in axes:
        ax.set_xticks([0.1, 0.3, 1, 3, 10])
        ax.xaxis.set_major_formatter(mt.FuncFormatter(lambda v, _: f"{v:g}"))
        ax.xaxis.set_minor_formatter(mt.NullFormatter())
    axes[0].set_ylabel("ESS ratio")
    hh, ll = axes[0].get_legend_handles_labels()
    fig.legend(hh, ll, loc="outside upper center", ncol=len(ll), frameon=False, handletextpad=0.3, columnspacing=1.0)
    stamp(fig, a.pilot)
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
