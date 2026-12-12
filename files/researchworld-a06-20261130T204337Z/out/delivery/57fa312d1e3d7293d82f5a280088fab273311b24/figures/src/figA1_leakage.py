"""Appendix Fig. A1: leakage of search items that are also demonstrations (C6), real model, confirmation items.

Reads: results/leakage.csv (experiment-repo; metric `correct`; 300 confirmation items per number of demonstrations k in
{0,1,3,5,8}, configuration I0-F0 with the demonstration set of that size; delta_item = change in the share of items answered
correctly when the item itself, with its gold answer, is added as a demonstration instead of a random other pool item
(`self_vs_other_item`, primary) or instead of nothing (`self_vs_no_extra_demo`, check); lo/hi = 95% normal interval over items;
delta_mean = (min(k,n)/n) * delta_item = implied inflation of an n-item search-set score when the k demonstrations are search
items; this is the arithmetic of experiment-repo's run_leakage.py, not a separate measurement).
Writes: figures/figA1_leakage.pdf.
Usage: figA1_leakage.py [LEAKAGE.csv] [OUT.pdf]
"""
import os, sys
import pandas as pd
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style

KCOL = {1: style.OI["sky"], 3: style.OI["orange"], 5: style.OI["green"], 8: style.OI["vermillion"]}
KMARK = {1: "o", 3: "s", 5: "^", 8: "D"}


def main(src, out):
    style.setup()
    d = pd.read_csv(src)
    d = d[(d.split == "confirm") & (d.metric == "correct")]
    fig, (a, b) = plt.subplots(1, 2, figsize=style.fig_size(1.0, 0.42), gridspec_kw={"width_ratios": [1, 1.15]})
    # (a) effect on the item itself
    for contrast, off, filled, lab in (("self_vs_other_item", -0.12, True, "vs. random other item"),
                                       ("self_vs_no_extra_demo", 0.12, False, "vs. no extra demo")):
        x = d[(d.contrast == contrast) & (d.n == 100)].sort_values("n_demos")
        a.errorbar(x.n_demos + off, x.delta_item * 100, yerr=[(x.delta_item - x.delta_item_lo) * 100, (x.delta_item_hi - x.delta_item) * 100],
                   fmt="o", ms=4, color="#222222" if filled else "#777777", mfc="#222222" if filled else "white",
                   elinewidth=0.8, capsize=1.5, label=lab)
    a.set_xticks([0, 1, 3, 5, 8]); a.set_ylim(0, 70)
    a.set_xlabel("demonstrations $k$ in the configuration"); a.set_ylabel("gain in correct answers (pp)")
    a.set_title("(a) item as its own demonstration", loc="left", fontsize=style.MIN_FONT_PT + 1)
    a.legend(frameon=False, loc="lower left", handletextpad=0.1, borderaxespad=0.1)
    # (b) implied inflation of a search-set score
    ns = sorted(d.n.unique())
    for k in (1, 3, 5, 8):
        x = d[(d.contrast == "self_vs_other_item") & (d.n_demos == k)].sort_values("n")
        b.fill_between(x.n, x.lo * 100, x.hi * 100, color=KCOL[k], alpha=0.25, lw=0)
        b.plot(x.n, x.delta_mean * 100, color=KCOL[k], marker=KMARK[k], ms=3.5, label=f"$k={k}$")
    b.set_xscale("log"); b.set_xticks(ns); b.set_xticklabels([str(n) for n in ns]); b.minorticks_off()
    b.set_ylim(0, None)
    b.set_xlabel("search-set size $n$"); b.set_ylabel("implied inflation of score (pt)")
    b.set_title("(b) $k$ demonstrations = search items", loc="left", fontsize=style.MIN_FONT_PT + 1)
    b.legend(frameon=False, loc="upper right", handletextpad=0.2, borderaxespad=0.1)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    fig.savefig(out); fig.savefig(out.replace(".pdf", ".png"), dpi=200)


if __name__ == "__main__":
    a = sys.argv[1:]
    main(a[0] if len(a) > 0 else "results/leakage.csv", a[1] if len(a) > 1 else "figures/figA1_leakage.pdf")
