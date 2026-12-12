"""Fig. 2 (C1): coverage against the exact split-conformal law, and the tie panel.

Reads experiment-repo's result files (nothing is typed by hand here):
  results/h1_pit_tests.csv      one row per (cell, score) of the continuous grid: mean coverage given the calibration set,
                                the exact Beta mean, the z statistic of the difference, KS p-value of the PIT, Holm flags
                                (code/analysis/h1_pit.py on results/tidy/cases.parquet)
  results/h1_pit_tests_dm.csv   (optional) the same for the atomic Dirichlet-multinomial cells
  results/tidy/cases_ties.parquet   tie panel: randomised vs conservative ties, N in {10, 50, 100}
The only computation here is plotting arithmetic: the Bonferroni/Holm threshold from the number of tests in the file, the
paired difference (conservative - randomised) of the tie panel per replication, and its mean with a t interval.

usage: python3 figures/fig2_coverage.py [results_dir] [out.pdf]
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figstyle as fs

HERE = os.path.dirname(os.path.abspath(__file__))
RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "results")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "fig2_coverage.pdf")
FWER = 0.05
TIE_SCORE = ("alpha_power_lam1", "raw", "split")   # the tie panel shows the Euclidean raw score; others are in the appendix
GREY, RED = "#888888", "#D55E00"


def load_tests(name):
    p = os.path.join(RES, name)
    return pd.read_csv(p) if os.path.exists(p) else None


def panel_z(ax, cont, dm):
    m = int(cont.mean_p.notna().sum() + (dm.mean_p.notna().sum() if dm is not None else 0))
    zc = stats.norm.isf(FWER / (2 * m))
    ax.axhspan(-zc, zc, color="#dddddd", lw=0, zorder=0)
    rng = np.random.default_rng(0)       # horizontal jitter only, for legibility
    for df, marker, lab in ((cont, "o", "continuous"), (dm, "s", "atomic (DM)")):
        if df is None:
            continue
        d = df[df.calibration == "split"]
        x = np.log10(d.n_cal.values) + rng.uniform(-0.07, 0.07, len(d))
        rej = d.mean_p_holm_reject.fillna(False).astype(bool).values
        ax.scatter(x[~rej], d.mean_z.values[~rej], s=5, marker=marker, color=GREY, lw=0, alpha=0.6, label=lab, zorder=2)
        ax.scatter(x[rej], d.mean_z.values[rej], s=14, marker=marker, color=RED, lw=0, zorder=3)
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xlim(np.log10(70), np.log10(3000))
    ax.set_xticks(np.log10([100, 500, 2000]))
    ax.set_xticklabels(["100", "500", "2000"])
    ax.set_xlabel(r"$n_{\mathrm{cal}}$")
    ax.set_ylabel("$z$ of mean coverage")
    ax.set_title("(a) mean", loc="left")
    return m, zc


def panel_qq(ax, cont, dm):
    ps = [cont[cont.calibration == "split"].ks_p.dropna().values]
    if dm is not None:
        ps.append(dm[dm.calibration == "split"].ks_p.dropna().values)
    p = np.sort(np.concatenate(ps))
    m = len(p)
    u = (np.arange(1, m + 1) - 0.5) / m
    ax.plot([0, 1], [0, 1], color="k", lw=0.5)
    ax.plot(u, p, color=fs.LAMBDA_COLOURS["0"], lw=1.1)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("uniform quantile")
    ax.set_ylabel("sorted KS $p$")
    ax.set_title("(b) distribution", loc="left")
    ax.set_box_aspect(1)
    return m


def panel_ties(ax, ties):
    fam, sc, cal = TIE_SCORE
    t = ties[(ties.score_family == fam) & (ties.score_scale == sc) & (ties.calibration == cal)]
    key = ["regime", "N_votes", "n_cal", "rep", "seed"]
    w = t.pivot_table(index=key, columns="tie_rule", values="coverage_given_cal")
    w["excess"] = w["conservative"] - w["randomised"]
    tm = t[t.tie_rule == "conservative"].set_index(key).tie_mass_at_quantile
    w["tie_mass"] = tm
    ls = {100: "-", 500: "--"}
    mk = {100: "o", 500: "s"}
    print(f"tie panel pairs: {len(w)}; excess >= 0 in {int((w.excess >= 0).sum())}; excess <= tie fraction in "
          f"{100 * (w.excess <= w.tie_mass).mean():.1f}%")
    for n_cal, g in w.reset_index().groupby("n_cal"):
        rows = []
        for N, h in g.groupby("N_votes"):
            d = h.excess.values
            se = d.std(ddof=1) / np.sqrt(len(d))
            rows.append((N, d.mean(), stats.t.ppf(0.975, len(d) - 1) * se, h.tie_mass.mean()))
        r = np.array(rows)
        for N_, ex_, hw_, tm_ in rows:
            print(f"ties n_cal={n_cal} N={N_}: excess {ex_:.5f} +- {hw_:.5f} (95% t), tied fraction {tm_:.5f}, ratio {ex_ / tm_:.3f}")
        r = np.array(rows)
        ax.errorbar(r[:, 0], r[:, 1], yerr=r[:, 2], marker=mk[n_cal], ms=3.5, ls=ls[n_cal], color=fs.LAMBDA_COLOURS["1"],
                    capsize=1.5, label="_")
        ax.plot(r[:, 0], r[:, 3], marker=mk[n_cal], ms=3.5, mfc="none", ls=ls[n_cal], color="k", lw=0.8,
                label="_")
    ax.set_xscale("log")
    ax.set_xticks([10, 50, 100])
    ax.set_xticklabels(["10", "50", "100"])
    ax.minorticks_off()
    ax.set_xlabel("votes per item $N$")
    ax.set_ylabel("coverage excess")
    ax.set_title("(c) ties", loc="left")
    ax.set_ylim(bottom=0)


def main():
    cont = load_tests("h1_pit_tests.csv")
    dm = load_tests("h1_pit_tests_dm.csv")
    ties = pd.read_parquet(os.path.join(RES, "tidy", "cases_ties.parquet"))
    fs.apply(fs.TEXT_WIDTH_IN)
    fig = plt.figure(figsize=(fs.TEXT_WIDTH_IN, 2.6))
    w = 1.2 / fs.TEXT_WIDTH_IN
    ax = [fig.add_axes([x0, 0.37, w, 0.52]) for x0 in (0.09, 0.40, 0.76)]
    m, zc = panel_z(ax[0], cont, dm)
    panel_qq(ax[1], cont, dm)
    panel_ties(ax[2], ties)
    from matplotlib.lines import Line2D
    ora, blk = fs.LAMBDA_COLOURS["1"], "k"
    handles = [Line2D([], [], color=ora, marker="o", ms=3.5, label="excess over randomised"),
               Line2D([], [], color=blk, marker="o", ms=3.5, mfc="none", lw=0.8, label="calibration scores tied at quantile"),
               Line2D([], [], color="#777777", ls="-", marker="o", ms=3.5, label=r"$n_{\rm cal}=100$"),
               Line2D([], [], color="#777777", ls="--", marker="s", ms=3.5, label=r"$n_{\rm cal}=500$")]
    fig.legend(handles=handles, loc="lower right", ncol=2, frameon=False, bbox_to_anchor=(1.0, 0.0), columnspacing=1.0,
               handlelength=1.8, borderaxespad=0.2)
    fig.savefig(OUT)
    # what the figure drew, for the caption (printed, not typed)
    sp = cont[cont.calibration == "split"]
    print(f"split tests plotted: continuous {len(sp)}" + (f", atomic {int((dm.calibration == 'split').sum())}" if dm is not None else ""))
    print(f"Holm family size m = {m}, band = +-{zc:.3f}; mean-test rejections "
          f"{int(sp.mean_p_holm_reject.fillna(False).sum())}, KS rejections {int(sp.ks_p_holm_reject.fillna(False).sum())}")
    print(f"max |z| = {sp.mean_z.abs().max():.2f}; min KS p = {sp.ks_p.min():.3g}")


if __name__ == "__main__":
    main()
