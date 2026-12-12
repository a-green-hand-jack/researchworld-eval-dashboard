"""Fig. 4 (C4): conditional coverage of the raw Euclidean score, the learned-scale score and the Mondrian score, by slab.

Reads experiment-repo's files:
  results/tidy/slabs.parquet        one row per (replication, score, slab): conditional coverage in the slab, number of test x in it
  results/h4_gap_contrasts.csv      paired worst-slab-gap contrasts per (generator, regime, n_cal, score, slab family) with 95% interval,
                                    margin 0.01 on coverage, three-way verdict (code/analysis/h4_gap.py)
  results/h4_gap_rate.csv           slope of log worst-slab gap on log n_cal per (generator, regime, score, slab family, method), bootstrap CI
Panels (a-c): conditional coverage in the three entropy slabs, mean over replications and the central 95% of replications, for the
central grid cell (b target 0.1, n_cal 500) of the three generators the claim is stated on. (d): paired gap contrast per regime
at n_cal = 500 (all 16 regimes, no selection). (e): the rate in all 4 generators at b target 0.1.
Score = Euclidean (lambda = 1, 'the raw L2 score' of the claim). Slabs with fewer than 100 test x in a replication are dropped there,
as in h4_gap.py; the count of dropped rows is printed.

usage: python3 figures/fig4_conditional.py [results_dir] [out.pdf]
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figstyle as fs

HERE = os.path.dirname(os.path.abspath(__file__))
RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "results")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "fig4_conditional.pdf")
FAM = "alpha_power_lam1"
SLAB = "entropy"
SHOWN_GENERATORS = ["LN-het", "DIR", "MIX"]
B_CELL, N_CELL = 0.1, 500
MIN_SLAB = 100
METHODS = [("raw|split", "raw", fs.LAMBDA_COLOURS["1"], "o", "-"),
           ("learned_scale|split", "learned scale", fs.LAMBDA_COLOURS["0"], "s", "--"),
           ("raw|mondrian_entropy_terciles", "Mondrian", fs.OTHER_COLOURS["mondrian"], "^", ":")]
CONTRASTS = [("raw - learned_scale [equal n_cal]", "raw $-$ learned scale", fs.LAMBDA_COLOURS["0"], "s"),
             ("raw - mondrian", "raw $-$ Mondrian", fs.OTHER_COLOURS["mondrian"], "^")]
SLAB_LABELS = ["low", "mid", "high"]       # relative entropy of the predicted composition: [0,.5), [.5,.8), [.8,1]


def slab_panels(axes):
    sl = pd.read_parquet(os.path.join(RES, "tidy", "slabs.parquet"))
    sl = sl[(sl.score_family == FAM) & (sl.slab_type == SLAB) & sl.regime.str.endswith(f"|b{B_CELL}") & (sl.n_cal == N_CELL)]
    sl["key"] = sl.score_scale + "|" + sl.calibration
    dropped = int((sl.n_in_slab < MIN_SLAB).sum())
    sl = sl[sl.n_in_slab >= MIN_SLAB]
    alpha = float(sl.alpha.iloc[0])
    for ax, gen in zip(axes, SHOWN_GENERATORS):
        ax.axhline(1 - alpha, color="k", lw=0.6)
        for j, (key, lab, col, mk, ls) in enumerate(METHODS):
            g = sl[(sl.generator == gen) & (sl.key == key)]
            xs, m, lo, hi = [], [], [], []
            for sid, h in g.groupby("slab_id"):
                xs.append(sid + (j - 1) * 0.12)
                m.append(h.conditional_coverage.mean())
                lo.append(h.conditional_coverage.quantile(0.025))
                hi.append(h.conditional_coverage.quantile(0.975))
            xs, m, lo, hi = map(np.array, (xs, m, lo, hi))
            ax.errorbar(xs, m, yerr=[m - lo, hi - m], color=col, marker=mk, ms=3.8, ls=ls, lw=0.8, elinewidth=0.8, capsize=1.5,
                        label=lab)
        ax.set_xticks(range(3))
        ax.set_xticklabels(SLAB_LABELS)
        ax.set_xlim(-0.4, 2.4)
        ax.set_title(f"({'abc'[SHOWN_GENERATORS.index(gen)]}) {gen}", loc="left")
        ax.set_xlabel("entropy slab")
    axes[0].set_ylabel("conditional coverage")
    handles = [Line2D([], [], color=col, marker=mk, ms=3.8, ls=ls, lw=0.8, label=lab) for _, lab, col, mk, ls in METHODS]
    axes[0].figure.legend(handles=handles, loc="upper center", ncol=3, frameon=False, handlelength=2.0, columnspacing=1.5,
                          bbox_to_anchor=(0.5, 0.665))
    return dropped


def forest(ax):
    c = pd.read_csv(os.path.join(RES, "h4_gap_contrasts.csv"))
    c = c[(c.score_family == FAM) & (c.slab_type == SLAB) & (c.n_cal == N_CELL)]
    regimes = sorted(c.regime.unique(), key=lambda r: (["LN-hom", "LN-het", "DIR", "MIX"].index(r.split("|")[0]), float(r.split("b")[-1])))
    y = {r: len(regimes) - 1 - i for i, r in enumerate(regimes)}
    delta = 0.01
    ax.axvspan(-delta, delta, color="#e6e6e6", lw=0, zorder=0)
    ax.axvline(0, color="k", lw=0.5)
    for k, (cname, lab, col, mk) in enumerate(CONTRASTS):
        d = c[(c.contrast == cname) & (c.verdict != "undefined")]
        for _, r in d.iterrows():
            yy = y[r.regime] + (0.18 if k == 0 else -0.18)
            ax.plot([r.lo, r.hi], [yy, yy], color=col, lw=0.8)
            face = col if r.verdict == "different" else ("white" if r.verdict == "inconclusive" else "#cccccc")
            ax.plot([r["mean"]], [yy], marker=mk, ms=3.5, mec=col, mfc=face, mew=0.8, ls="none")
    ax.set_yticks([y[r] for r in regimes])
    ax.set_yticklabels([r.replace("|b", " ").replace("LN-hom", "LN-hom") for r in regimes], fontsize=fs.MIN_FONT_PT)
    ax.set_xlabel("worst-slab gap difference")
    ax.set_title("(d) raw $-$ method, $n_{\\rm cal}=500$", loc="left")
    cc = c[c.contrast.isin([x[0] for x in CONTRASTS])]
    print(cc.groupby(["contrast", "verdict"]).size().to_string())
    return delta, len(regimes), cc.verdict.value_counts().to_dict()


def rates(ax):
    r = pd.read_csv(os.path.join(RES, "h4_gap_rate.csv"))
    r = r[(r.score_family == FAM) & (r.slab_type == SLAB) & r.regime.str.endswith(f"b{B_CELL}")]
    gens = ["LN-hom", "LN-het", "DIR", "MIX"]
    for j, (key, lab, col, mk, ls) in enumerate(METHODS):
        for i, g in enumerate(gens):
            d = r[(r.generator == g) & (r.method == key)]
            if d.empty:
                continue
            x = i + (j - 1) * 0.2
            ax.errorbar([x], d.slope_logG_logn, yerr=[d.slope_logG_logn - d.lo, d.hi - d.slope_logG_logn], color=col, marker=mk,
                        ms=3.8, capsize=1.5, elinewidth=0.8, ls="none")
    ax.axhline(0, color="k", lw=0.5)
    ax.set_xticks(range(4))
    ax.set_xticklabels(gens, fontsize=fs.MIN_FONT_PT, rotation=25, ha="right", rotation_mode="anchor")
    ax.set_ylabel(r"slope of $\log G$ on $\log n_{\rm cal}$")
    ax.set_title(f"(e) rate, $b$ target {B_CELL}", loc="left")


def main():
    fs.apply(fs.NARROW_WIDTH_IN)
    fig = plt.figure(figsize=(fs.NARROW_WIDTH_IN, 3.86))
    w = 1.5 / fs.NARROW_WIDTH_IN
    top = [fig.add_axes([x0, 0.77, w, 0.18]) for x0 in (0.105, 0.4, 0.695)]
    for a in top[1:]:
        a.sharey(top[0])
        a.tick_params(labelleft=False)
    dropped = slab_panels(top)
    axd = fig.add_axes([0.2, 0.12, 0.31, 0.43])
    axe = fig.add_axes([0.67, 0.15, 0.32, 0.39])
    delta, nreg, vc = forest(axd)
    rates(axe)
    fig.savefig(OUT)
    print(f"slab rows with < {MIN_SLAB} test x dropped in (a-c): {dropped}; gap margin {delta}; regimes in (d): {nreg}; verdicts: {vc}")


if __name__ == "__main__":
    main()
