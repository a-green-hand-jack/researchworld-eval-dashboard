"""Fig. 4 (C4; H3): where is the first-order budget right? k*_exact / k*_lin against k*/N_eff,m.

fig4_linearity.pdf (main): (a) removal scatter, (b) share in band vs the k/N_eff threshold (out-of-sample claims, from
h3_threshold.csv; solid) and share of all claims below the threshold (dashed): what the H3 statement covers.
fig4b_flip.pdf (appendix): the same scatter for pooled flips.

k*_exact = verified budget of the search (k_best), k*_lin = first-order budget from the original fit's influences.
(a) removal, (b) pooled flip (b moves to the appendix if the story cuts it). Band: 1/1.5 .. 1.5 (H3, pre-stated).
Dashed vertical line: the threshold on k/N_eff,m estimated on the pilot (MT-Bench human + NBA 2015, ringed), from
hypotheses_detail.json. Claims whose k_lin is undefined (influences never reach the gap) are counted as outside the band
and drawn on the top strip at their k*/N_eff,m. In-band shares printed on the panels are the analysis' (out-of-sample claims).
"""
import json
import os
import numpy as np
import matplotlib.pyplot as plt
from . import style, common, data

BAND = 1.5  # pre-stated H3 factor
PILOT = ("mtbench_human", "nba_2015")


def scatter(ax, fam, act, title, det, show_x=True):
    df = data.cases(act)
    h = det[fam]
    ytop = 3.4  # strip of undefined k_lin
    ax.axhspan(1 / BAND, BAND, color="#BBBBBB", alpha=.35, lw=0)
    ax.axhline(1, color=style.INK, lw=.8)
    ax.axvline(h["k_over_Neff_star"], color=style.INK, lw=1, ls="--")
    ax.axhline(2.6, color=style.GRID, lw=.6)
    for d in data.DESIGNS:
        g = df[df.design == d]
        n = len(g)
        u = g[g.lin_undefined]
        g = g[~g.lin_undefined]
        ax.plot(g.k_over_Neff, g.ratio_exact_over_lin, ls="", marker=style.DESIGN_MARKER[d], ms=2.5 if n > 200 else 4,
                alpha=.22 if n > 200 else .85, mfc="none" if d != "crowd" else None, color=style.DESIGN_COLOR[d], rasterized=True)
        if len(u):
            ax.plot(u.k_over_Neff, np.full(len(u), ytop), ls="", marker=style.DESIGN_MARKER[d], ms=4, mfc="none",
                    color=style.DESIGN_COLOR[d])
    p = df[df.dataset.isin(PILOT) & ~df.lin_undefined]
    ax.plot(p.k_over_Neff, p.ratio_exact_over_lin, ls="", marker="o", ms=6.5, mfc="none", mec=style.INK, mew=.5)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_ylim(0.04, 5.2)
    ax.set_yticks([.1, .2, .5, 1, 2], ["0.1", "0.2", "0.5", "1", "2"]); ax.minorticks_off()
    ax.set_xlabel(r"$k^{*}/N_{\mathrm{eff,m}}$", labelpad=1); ax.set_title(title, loc="left", fontsize=style.MIN_FONT_PT, pad=3)
    ax.text(0.02, ytop * 1.06, r"strip: $k_{\mathrm{lin}}$ undefined" + f" ($n$={int(df.lin_undefined.sum())})", ha="left", va="bottom",
            fontsize=style.MIN_FONT_PT, transform=ax.get_yaxis_transform(), zorder=6, bbox=dict(fc="white", ec="none", pad=0.6))
    ax.set_ylabel(r"$k^{*}_{\mathrm{exact}}/k^{*}_{\mathrm{lin}}$", labelpad=1)


def legend(fig, y=0.0):
    from matplotlib.lines import Line2D
    extra = [Line2D([], [], ls="", marker="o", mfc="none", mec=style.INK, mew=.5, ms=6.5, label="pilot"),
             Line2D([], [], ls="--", color=style.INK, lw=1, label="pilot threshold")]
    hs = [Line2D([], [], ls="", marker=style.DESIGN_MARKER[d], color=style.DESIGN_COLOR[d], label=style.DESIGN_LABEL[d]) for d in data.DESIGNS]
    fig.legend(handles=hs + extra, loc="lower center", ncol=3, bbox_to_anchor=(0.5, y), handletextpad=.2, columnspacing=1.0)


def coverage(ax):
    th = data.load("h3_threshold.csv", ["family", "k_over_Neff_threshold", "scope", "n_below", "n_datasets",
                                        "share_of_claims_below", "frac_ok", "lo", "hi"])
    th = th[(th.scope == "out_of_sample") & np.isfinite(th.k_over_Neff_threshold)]
    ax.axhline(0.90, color=style.INK, lw=.8, ls=":")
    # neutral inks, not the design colours of panel (a): removal black circles, flip grey crosses
    for fam, col, mk in (("remove", style.INK, "o"), ("flip_pooled", "#8A8A8A", "X")):
        g = th[th.family == fam].sort_values("k_over_Neff_threshold")
        x = g.k_over_Neff_threshold.values
        ax.fill_between(x, g.lo, g.hi, color=col, alpha=.18, lw=0)
        ax.plot(x, g.frac_ok, color=col, marker=mk, ms=3.5)
        ax.plot(x, g.share_of_claims_below, color=col, ls="--", marker=mk, ms=3, mfc="none")
    ax.set_xscale("log"); ax.set_xlim(0.04, 6); ax.set_ylim(0.0, 1.04)
    ax.set_xlabel(r"threshold on $k^{*}/N_{\mathrm{eff,m}}$", labelpad=1)
    ax.set_ylabel("share of out-of-sample claims", labelpad=1)
    ax.set_title("(b) in band at, and claims covered by, a threshold", loc="left", fontsize=style.MIN_FONT_PT, pad=3)
    ax.text(0.047, 0.905, "rule 0.90", fontsize=style.MIN_FONT_PT, va="bottom")
    ax.minorticks_off()
    ax.set_xticks([.1, .3, 1, 3], ["0.1", "0.3", "1", "3"])
    from matplotlib.lines import Line2D
    hs = [Line2D([], [], color=style.INK, marker="o", ms=3.5, label="removal"),
          Line2D([], [], color="#8A8A8A", marker="X", ms=3.5, label="flip"),
          Line2D([], [], color=style.INK, label="in band"),
          Line2D([], [], color=style.INK, ls="--", label="share of claims")]
    ax.legend(handles=hs, loc="lower right", handlelength=1.8, labelspacing=.25, borderaxespad=.2)


def main():
    style.apply()
    det = json.load(open(os.path.join(data.RESULTS, "hypotheses_detail.json")))["H3"]
    fig, axs = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH_IN, 3.2))
    scatter(axs[0], "remove", "removal", "(a) removal, every claim", det)
    coverage(axs[1])
    legend(fig)
    fig.subplots_adjust(left=0.085, right=0.985, top=0.93, bottom=0.25, wspace=0.28)
    out = common.save(fig, "fig4_linearity.pdf")
    # appendix: the flip scatter
    fig, ax = plt.subplots(1, 1, figsize=(style.TEXT_WIDTH_IN, 2.9))
    scatter(ax, "flip_pooled", "flip_pooled", "pooled flip, every claim", det)
    legend(fig)
    fig.subplots_adjust(left=0.085, right=0.985, top=0.93, bottom=0.30)
    common.save(fig, "fig4b_flip.pdf")
    return out


if __name__ == "__main__":
    print(main())
