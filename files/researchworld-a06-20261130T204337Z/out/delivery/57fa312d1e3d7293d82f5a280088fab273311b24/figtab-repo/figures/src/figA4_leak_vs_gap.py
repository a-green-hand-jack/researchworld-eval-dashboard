"""Appendix Fig. A4: demonstration leakage beside the selection gap at the same n (C6 beside C2), constructed case.

Reads: results/leak_vs_gap.csv (experiment-repo; items 400-999, the five I0-F0 configurations only; K = 5 candidates; 4000 replicates;
est/lo/hi in accuracy points). Three series against the search-set size n:
  selection gap       `selection_gap`, selected of the 5 configurations, no leakage in the search items;
  gap with leak       `gap_with_leak`, the same search when the demonstrations of the leaky configurations are drawn from the search items;
  leak term, 8 demos  `leak_term_(k/n)Delta` of configuration I0-F0-E8 (k = 8 demonstrations taken from the search items): (k/n) times
                      the measured per-item self-vs-other gain; band = its interval.
This is a K = 5 comparison on five configurations, not the K = 20 operating point of Fig. 1; the leak is constructed (its size is set by k).
Writes: the PDF named by the second argument.
Usage: figA4_leak_vs_gap.py LEAK_VS_GAP.csv OUT.pdf
"""
import os, sys
import pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style


def series(d, quantity, config):
    x = d[(d.quantity == quantity) & (d.config == config)].sort_values("n")
    return x.n.values, x.est.values, x.lo.values, x.hi.values


def main(src, out):
    style.setup()
    d = pd.read_csv(src)
    fig, ax = plt.subplots(figsize=style.fig_size(0.8, 0.5))
    OI = style.OI
    for q, cfg, lab, col, mk, ls in [("selection_gap", "selected of 5", "selection gap ($K=5$)", OI["vermillion"], "o", "-"),
                                     ("gap_with_leak", "selected of 5", "gap with leak in the search items", OI["black"], "s", "--"),
                                     ("leak_term_(k/n)Delta", "I0-F0-E8", "leak term, 8 demonstrations", OI["blue"], "^", "-")]:
        n, e, lo, hi = series(d, q, cfg)
        ax.fill_between(n, lo, hi, color=col, alpha=0.2, lw=0)
        ax.plot(n, e, color=col, marker=mk, ls=ls, label=lab)
    ax.set_xscale("log"); ax.minorticks_off()
    ax.set_xticks(sorted(d.n.unique())); ax.set_xticklabels([str(int(v)) for v in sorted(d.n.unique())])
    ax.set_xlabel("search-set size $n$ (items)")
    ax.set_ylabel("accuracy points")
    ax.set_ylim(0, None)
    ax.legend(frameon=False, loc="upper right")
    ax.text(0.03, 0.04, "items 400–999, five I0-F0 configurations;\nleak constructed with $k=8$ demonstrations", transform=ax.transAxes,
            fontsize=style.MIN_FONT_PT, va="bottom")
    fig.savefig(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
