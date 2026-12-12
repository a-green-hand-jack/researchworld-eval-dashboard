"""Fig 3 (claim C2): the budget an instance needs varies by orders of magnitude, and the in-run margin predicts it.

(a) German d=20 XGBoost, seed 0: share of instances reliable (r_3 >= 0.95, R reruns, 95% bootstrap CI over instances) vs budget as a
    multiple of the shipped default (2088 coalitions), per arm.  1/16, 1/4, 1x on 100 instances (R=20); 4x on a 30-instance subset
    (R=10; hollow markers, dotted link).  Black square = the shipped default (with its l1 pre-selection), run at 1x only.
(b) the same cell, Covert-Lee arm: per-instance B* predicted from the run's margin and SE (x, in coalitions) vs B* read from the grid
    (y; smallest grid budget with r_3-hat >= 0.95).  Filled = B* bracketed by the grid; triangles = censored at the smallest (down)
    or the largest (up) grid budget, where the grid only gives a bound.  Dashed line y = x.  Spearman among bracketed.
Inputs: results/summary/cells_cis.csv, e3_bstar_inst.csv.gz, e3_bstar.csv.  Output: figures/fig3_budget.pdf
"""
import sys, os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(__file__))
import figstyle as fs
from data import read, need

K, CELL = 3, "german_gbdt_s0"
ARMS = [("shapK", "Kernel, no $\\ell$1", "#0072B2", "o"), ("shapP", "Permutation", "#009E73", "s"), ("covK", "Cov.--Lee", "#E69F00", "^"),
        ("lev", "Leverage", "#CC79A7", "D"), ("unb", "Cov.--Lee, known matrix", "#D55E00", "v")]


def main(out):
    fs.apply()
    ci = read("cells_cis.csv")
    need(ci, ["cell", "explainer", "budget_mult", "k", "n_inst", "R", "rel05", "rel05_lo", "rel05_hi"], "cells_cis")
    bi = read("e3_bstar_inst.csv.gz")
    bs = read("e3_bstar.csv")
    need(bi, ["cell", "explainer", "k", "bstar_emp", "bstar_pred", "censored"], "e3_bstar_inst")
    need(bs, ["cell", "explainer", "k", "n_bracketed", "spearman", "spearman_lo", "spearman_hi", "share_left", "share_right"], "e3_bstar")
    ci = ci[(ci.k == K) & ci.cell.isin([CELL, CELL + "_hi"])]
    fig, (a, b) = plt.subplots(1, 2, figsize=(fs.FULL, 2.7), gridspec_kw={"width_ratios": [1.05, 1]})
    dodge = {"shapK": 0.88, "shapP": 0.94, "covK": 1.0, "lev": 1.06, "unb": 1.13}
    for ex, lab, col, mk in ARMS:
        g = ci[(ci.explainer == ex) & (ci.cell == CELL)].sort_values("budget_mult")
        h = ci[(ci.explainer == ex) & (ci.cell == CELL + "_hi") & np.isclose(ci.budget_mult, 4.0)]
        if g.empty:
            continue
        x = g.budget_mult.values * dodge[ex]
        a.errorbar(x, g.rel05, yerr=[g.rel05 - g.rel05_lo, g.rel05_hi - g.rel05], color=col, marker=mk, ms=3.5, lw=1.0, capsize=1.5, elinewidth=0.6, label=lab)
        if not h.empty:
            r = h.iloc[0]
            a.plot([x[-1], 4 * dodge[ex]], [g.rel05.values[-1], r.rel05], color=col, lw=0.8, ls=":")
            a.errorbar([4 * dodge[ex]], [r.rel05], yerr=[[r.rel05 - r.rel05_lo], [r.rel05_hi - r.rel05]], color=col, marker=mk, mfc="white", ms=3.5, capsize=1.5,
                       elinewidth=0.6, ls="none")
    d0 = ci[(ci.explainer == "shapKdef") & (ci.cell == CELL)].iloc[0]
    a.errorbar([1.0 * 0.8], [d0.rel05], yerr=[[d0.rel05 - d0.rel05_lo], [d0.rel05_hi - d0.rel05]], color="k", marker="s", ms=4.5, capsize=1.5, elinewidth=0.6, ls="none", label="shipped default", zorder=5)
    a.set(xscale="log", xlabel="budget (multiple of the shipped default)", ylabel=f"share reliable ($r_{K}\\geq0.95$)", ylim=(-0.02, 1.03))
    a.set_xticks([1 / 16, 1 / 4, 1, 4]); a.set_xticklabels(["1/16", "1/4", "1", "4"]); a.minorticks_off()
    a.text(4.0, 0.03, "hollow: $n$=30,\n$R$=10", ha="right", va="bottom", fontsize=7, color="0.3")

    g = bi[(bi.cell == CELL) & (bi.explainer == "covK") & (bi.k == K)]
    lo, hi = g.bstar_emp.min(), g.bstar_emp.max()
    for cens, mk, mfc in (("none", "o", "#E69F00"), ("left", "v", "white"), ("right", "^", "white")):
        s = g[g.censored == cens]
        b.plot(s.bstar_pred, s.bstar_emp, marker=mk, ls="none", ms=3.5, mfc=mfc, mec="#E69F00", mew=0.7, alpha=0.9)
    xs = np.array([1.0, 1e8])
    b.plot(xs, xs, color="0.4", ls="--", lw=0.7)
    s = bs[(bs.cell == CELL) & (bs.explainer == "covK") & (bs.k == K)].iloc[0]
    b.text(0.98, 0.50, f"bracketed: $n$={int(s.n_bracketed)}, Spearman {s.spearman:.2f}\n({s.spearman_lo:.2f}--{s.spearman_hi:.2f})\ncensored low: {s.share_left:.0%}, high: {s.share_right:.0%}",
           transform=b.transAxes, va="top", ha="right", fontsize=7)
    b.set(xscale="log", yscale="log", xlabel="predicted $B^\\star$ (coalitions, from margin and SE)", ylabel="empirical $B^\\star$ (coalitions, grid)")
    b.minorticks_off()
    b.set_xticks([1, 1e2, 1e4, 1e6, 1e8]); b.set_xticklabels(["1", "1e2", "1e4", "1e6", "1e8"])
    b.set_ylim(80, 3500); b.set_yticks([130, 522, 2088]); b.set_yticklabels(["130", "522", "2088"])
    h, l = a.get_legend_handles_labels()
    h += [plt.Line2D([], [], color="#E69F00", marker="o", ls="none", ms=3.5), plt.Line2D([], [], color="#E69F00", marker="v", mfc="white", ls="none", ms=3.5)]
    l += ["(b) bracketed", "(b) censored (bound only)"]
    fig.legend(h, l, loc="outside lower center", ncol=4, fontsize=7, handlelength=1.6, columnspacing=0.9, labelspacing=0.2)
    for ax, t in ((a, "(a) German XGBoost"), (b, "(b) Cov.--Lee, same cell")):
        ax.set_title(t, loc="left")
    print("fig3", fs.save(fig, out, fs.FULL))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "fig3_budget.pdf")
