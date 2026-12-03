"""Fig. 3: do the reported scores corrupt the comparisons drawn from them? (C3, false-claim side; confirmation part.)

Reads: results/oc.csv (a, b: claim rate of the rule "reported difference > 0" against the true difference, binned, with 95%
Monte-Carlo interval; `split == confirm`, pooled over the K, N cells of the pair type; `n_rep` replicates per bin) and
results/decisions.csv (c: false-claim rate of the same rule for the positive control at N = 100 against the number K of
configurations the tuned arm searched; interval `lo`, `hi`).
Reports: naive (both arms on the search items), R3 selection bootstrap, CF closed-form log correction, split (search on 0.8 N,
difference on a 0.2 N reserve) with the fixed method colours of style.py.
Writes: the PDF named by the second argument.
Usage: fig3_oc.py OC.csv DECISIONS.csv OUT.pdf
"""
import os, sys
import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

REPORT = [("naive", "R0 naive"), ("R3", "R3 sel. bootstrap"), ("CF", "R4 log correction"), ("split", "R1 split")]
BINS = [-0.515, -0.025, -0.015, -0.005, 0.005, 0.015, 0.025, 0.515]
RULE = "est>0pt"


def oc_panel(ax, o, ptype, title):
    """ptype tuned_vs_ref: both signs of the true difference; tuned_vs_best: true difference <= 0 only (see below)."""
    x = o[(o.ptype == ptype) & (o.claim_rule == RULE) & (o.split == "confirm")]
    # bins with fewer than 100 replicates are not drawn (the interval would not mean anything)
    x = x[x.n_rep >= 100]
    if ptype == "tuned_vs_best":
        # positive control: the reference is the pool's best configuration on all items, so a replicate with true difference > 0 has the
        # reference ahead on the search items and cannot claim (rate 0 by construction, experiment-repo#3); that bin is not power, not drawn
        x = x[x.true_delta_mid < 0]
    for rep, name in REPORT:
        z = x[x.report == rep].sort_values("true_delta_mid")
        xs = z.true_delta_mid.map(lambda m: m * 100 if abs(m) < 0.1 else 3.5 * np.sign(m))
        ax.errorbar(xs, z.claim_rate, yerr=[z.claim_rate - z.lo, z.hi - z.claim_rate], color=style.METHOD_COLOR[name],
                    marker=style.METHOD_MARKER[name], ms=3.5, lw=0.9, elinewidth=0.5, capsize=0,
                    mfc="none" if rep == "naive" else style.METHOD_COLOR[name], label=name)
    ticks = [-2, 0, 2] if ptype == "tuned_vs_ref" else [-2, 0]
    ax.set_xticks(ticks); ax.set_xticklabels({-2: "$-2$", 0: "0", 2: "2"}[t] for t in ticks)
    ax.set_ylim(0, 1.02)
    ax.axvspan(-4, 0, color="#f2f2f2", zorder=0)     # true difference <= 0: any claim is false
    ax.set_xlim(-4.2, 4.2 if ptype == "tuned_vs_ref" else 0.6)
    ax.set_xlabel("true difference (pt)")
    ax.set_title(title, loc="left", fontsize=style.MIN_FONT_PT)


def main(oc, dec, out):
    style.setup()
    o = pd.read_csv(oc); d = pd.read_csv(dec)
    fig, axes = plt.subplots(1, 3, figsize=style.fig_size(1.0, 0.43), gridspec_kw=dict(wspace=0.38))
    oc_panel(axes[0], o, "tuned_vs_ref", "(a) tuned vs untuned\nreference")
    oc_panel(axes[1], o, "tuned_vs_best", "(b) positive control: tuned\nvs the pool's best")
    axes[0].set_ylabel("claim rate, “reported diff. $>0$”")
    h = [mpl.lines.Line2D([], [], color=style.METHOD_COLOR[n], marker=style.METHOD_MARKER[n], ms=3.5, lw=0.9,
                          mfc="none" if r == "naive" else style.METHOD_COLOR[n], label=n) for r, n in REPORT]
    fig.legend(handles=h, frameon=False, loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.22), columnspacing=1.2, handletextpad=0.3)
    ax = axes[2]
    x = d[(d.split == "confirm") & (d.ptype == "tuned_vs_best") & (d.N == 100) & (d.claim_rule == RULE)]
    for rep, name in REPORT:
        z = x[x.report == rep].sort_values("Kratio")
        K = z.Kratio + 1
        ax.errorbar(K, z.false_claim, yerr=[z.false_claim - z.lo, z.hi - z.false_claim], color=style.METHOD_COLOR[name],
                    marker=style.METHOD_MARKER[name], ms=3.5, lw=0.9, elinewidth=0.5,
                    mfc="none" if rep == "naive" else style.METHOD_COLOR[name])
    ax.set_xscale("log"); ax.set_xticks([5, 10, 20, 40]); ax.set_xticklabels(["5", "10", "20", "40"]); ax.minorticks_off()
    ax.set_ylim(0, 1.02)
    ax.set_xlabel("$K$ searched by the tuned arm")
    ax.set_ylabel("false-claim rate")
    ax.set_title("(c) positive control,\n$N=100$", loc="left", fontsize=style.MIN_FONT_PT)
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:4])
