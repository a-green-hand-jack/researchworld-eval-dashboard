"""Fig. 3 (C2, the main result): how the paired efficiency contrast between scores moves with boundary mass, per generator.

Reads experiment-repo's analysis outputs (code/analysis/contrasts.py on results/tidy/volume.parquet):
  results/contrasts_regime.csv   one row per (value, contrast, generator, regime, n_cal, reference measure, delta_dim): paired mean,
                                 95% t interval (lo, hi), margin delta, three-way verdict (equivalent / different / inconclusive)
  results/interaction_h2.csv     slope of the contrast on realised boundary mass per (contrast, generator, n_cal, measure), bootstrap CI
Plotted: value = log_eff_massmatched ("eff"), reference measure = lam_half (the primary), delta_dim = 0.025.
A = eff(raw, lambda=0) - eff(raw, lambda=1) and B = eff(raw, lambda=1/2) - eff(raw, lambda=1): paired differences of the
log-volume ratio to the mass-matched oracle on identical data, predictor and splits. Positive = the lambda=1 region is smaller.
Nothing is computed here beyond choosing rows, offsets for legibility and counting the slope rows the file marks.

usage: python3 figures/fig3_efficiency.py [results_dir] [out.pdf]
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
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "fig3_efficiency.pdf")
MEASURE, DELTA_DIM = "lam_half", 0.025
GENERATORS = [("LN-hom", "LN-hom"), ("LN-het", "LN-het"), ("DIR", "DIR"), ("MIX", "MIX (native to no score)")]
CONTRASTS = [("A[raw]", fs.LAMBDA_COLOURS["0"], r"$\lambda{=}0$ vs. $\lambda{=}1$"),
             ("B[raw]", fs.LAMBDA_COLOURS["0.5"], r"$\lambda{=}\frac{1}{2}$ vs. $\lambda{=}1$")]
NCALS = [100, 500, 2000]
LEVELS = np.array([0.03, 0.1, 0.3, 0.6])
MARK = {100: "o", 500: "s", 2000: "^"}
OFFSET = {100: -0.012, 500: 0.0, 2000: 0.012}     # horizontal offsets in boundary-mass units, legibility only
FACE = {"different": None, "inconclusive": "white", "equivalent": "#cccccc"}   # None = filled with the series colour


def main():
    c = pd.read_csv(os.path.join(RES, "contrasts_regime.csv"))
    c = c[(c.value == "eff") & (c.reference_measure == MEASURE) & np.isclose(c.delta_dim, DELTA_DIM)]
    dz = pd.read_csv(os.path.join(RES, "c5_deltaz.csv"))
    sl_path = os.path.join(RES, "interaction_h2.csv")
    sl = pd.read_csv(sl_path) if os.path.exists(sl_path) else None
    fs.apply(fs.NARROW_WIDTH_IN)
    fig, axes = plt.subplots(2, 2, figsize=(fs.NARROW_WIDTH_IN, 3.45), sharex=True, sharey=True)
    fig.subplots_adjust(left=0.115, right=0.995, top=0.93, bottom=0.31, hspace=0.5, wspace=0.12)
    delta = c.delta.iloc[0]
    for ax, (gen, title) in zip(axes.ravel(), GENERATORS):
        ax.axhspan(-delta, delta, color="#e6e6e6", lw=0, zorder=0)
        ax.axhline(0, color="k", lw=0.5, zorder=1)
        for cname, col, _ in CONTRASTS:
            for n_cal in NCALS:
                d = c[(c.contrast == cname) & (c.generator == gen) & (c.n_cal == n_cal) & (c.verdict != "undefined")]
                d = d.sort_values("b_real_mean")
                if d.empty:
                    continue
                x = d.b_real_mean.values + OFFSET[n_cal]
                ax.plot(x, d["mean"], color=col, lw=0.7, ls={100: "-", 500: "--", 2000: ":"}[n_cal], zorder=2)
                ax.errorbar(x, d["mean"], yerr=[d["mean"] - d.lo, d.hi - d["mean"]], fmt="none", ecolor=col, elinewidth=0.7,
                            capsize=1.2, zorder=2)
                for xi, yi, v in zip(x, d["mean"], d.verdict):
                    face = FACE.get(v)
                    ax.plot([xi], [yi], marker=MARK[n_cal], ms=3.8, mec=col, mew=0.8, mfc=col if face is None else face, ls="none",
                            zorder=3)
        # zero-floor band: range of A (n_cal=500, 100 replications) over delta_z in {1e-6, 1e-4, 1e-3, 1e-2}, drawn at the
        # realised b of the main run's n_cal=500 point of the same regime level
        main = c[(c.contrast == "A[raw]") & (c.generator == gen) & (c.n_cal == 500)].drop_duplicates("regime")
        lev = dz[dz.generator == gen].assign(level=lambda d: LEVELS[np.abs(d.b_target.values[:, None] - LEVELS).argmin(1)])
        for lv, g in lev.groupby("level"):
            m = main[main.regime == f"{gen}|b{lv:g}"]
            if len(m):
                ax.plot([m.b_real_mean.iloc[0]] * 2, [g.A_mean.min(), g.A_mean.max()], color=fs.LAMBDA_COLOURS["0"], lw=3.2,
                        alpha=0.3, solid_capstyle="butt", zorder=1.5)
        ax.set_title(title, loc="left")
        if sl is not None:
            s = sl[(sl.contrast == "A[raw]") & (sl.generator == gen) & (sl.reference_measure == MEASURE)]
            if len(s):
                k = int(((s.lo > 0) & (s.slope > 0)).sum())
                ax.text(0.03, 0.97, f"slope of A on $b$: CI $>0$ at {k}/{len(s)} $n_{{\\rm cal}}$", transform=ax.transAxes,
                        fontsize=fs.MIN_FONT_PT, va="top")
    axes[0, 0].set_ylim(-0.45, 0.78)
    axes[0, 0].set_yticks([-0.4, -0.2, 0, 0.2, 0.4, 0.6])
    for ax in axes[1]:
        ax.set_xlabel("realised boundary mass $b$")
    for ax in axes[:, 0]:
        ax.set_ylabel("paired $\\Delta$ log-eff.")
    handles = [Line2D([], [], color=col, marker="o", ms=3.8, label=lab) for _, col, lab in CONTRASTS]
    handles += [Line2D([], [], color=fs.LAMBDA_COLOURS["0"], lw=3.2, alpha=0.3, label=r"range of A over $\delta_z$")]
    handles += [Line2D([], [], color="#555555", marker=MARK[n], ms=3.8, ls={100: "-", 500: "--", 2000: ":"}[n], lw=0.7,
                       label=f"$n_{{\\rm cal}}={n}$") for n in NCALS]
    handles += [Line2D([], [], color="k", marker="o", ms=3.8, ls="none", mfc="k", label="CI excludes 0"),
                Line2D([], [], color="k", marker="o", ms=3.8, ls="none", mfc="white", label="inconclusive"),
                Line2D([], [], color="k", marker="o", ms=3.8, ls="none", mfc="#cccccc", label=r"equivalent ($\pm\delta$)")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, columnspacing=1.2, handlelength=2.0,
               bbox_to_anchor=(0.5, 0.0))
    fig.savefig(OUT)
    n = c[c.contrast.isin([x[0] for x in CONTRASTS])]
    print(f"delta = {delta:.3f} (delta_dim {DELTA_DIM}); verdict counts over {len(n)} regime x n_cal x contrast rows:")
    print(n.groupby(["contrast", "verdict"]).size().to_string())
    s = dz.groupby(["generator", "b_target"]).A_mean.agg(["min", "max"])
    s["range"] = s["max"] - s["min"]
    print("range of A over delta_z (n_cal=500, 100 replications), largest per generator:")
    print(s.groupby("generator").range.max().round(3).to_string())
    print(f"cells with range > delta: {int((s.range > delta).sum())} of {len(s)}")
    if sl is not None:
        s = sl[sl.contrast.isin([x[0] for x in CONTRASTS]) & (sl.reference_measure == MEASURE)]
        print("slope of the contrast on b, CI excludes 0 (sign), per contrast x generator, over n_cal:")
        s = s.assign(sign=np.sign(s.slope) * s.excludes_0.astype(int))
        print(s.groupby(["contrast", "generator"]).sign.agg(lambda v: " ".join(f"{int(x):+d}" for x in v)).to_string())


if __name__ == "__main__":
    main()
