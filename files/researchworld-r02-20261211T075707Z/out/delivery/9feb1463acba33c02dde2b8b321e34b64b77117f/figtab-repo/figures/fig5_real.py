"""Fig. 5 (C8, real compositions): coverage, region size relative to the no-conformal region, and the paired lambda contrasts per case.

Reads experiment-repo's real-data analysis (code/analysis/real_analysis.py, DESIGN.md addendum A):
  results/real/real_summary.csv    one row per (case, n_cal, method): mean test coverage over the splits, its two CIs (over splits: mean +- 1.96 sd/sqrt(n_splits);
                                   item bootstrap), expected coverage, mean log lattice count and its mean difference to the no-conformal region
  results/real/real_lattice_fraction.csv  (family 'no conformal') gap = ln(lattice size) - log count of the no-conformal region: where a region that is the
                                   whole lattice sits in panel (b)
  results/real/real_contrasts.csv  paired contrasts of the log lattice count (A - B) with the split-based and item-bootstrap intervals and the three-way verdict
                                   (margin 0.025 per dimension: delta = 0.025 (K-1) on the log count)
Plotted at n_cal = 500 (every case has it). Nothing is computed here beyond choosing rows, dividing a contrast and its interval by K-1 to put
the margin of every case on one scale, and offsets for legibility. Dependent cases (same items, 2 predictors): drawn per case, never pooled.

usage: python3 figures/fig5_real.py [results/real] [out.pdf]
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
RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "results", "real")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "fig5_real.pdf")
NCAL = 500
ALPHA = 0.1
DELTA_DIM = 0.025
CASES = [("cifar10h-good", "CIFAR-10H (3000)"), ("cifar10h-weak", "CIFAR-10H (300)"),
         ("snli-deberta", "SNLI, DeBERTa"), ("snli-minilm", "SNLI, MiniLM"),
         ("mnli-deberta", "MNLI-m, DeBERTa"), ("mnli-minilm", "MNLI-m, MiniLM")]
FAIL = [("F1", "SNLI$\\to$MNLI, DeBERTa"), ("F2", "MNLI$\\to$SNLI, DeBERTa"),
        ("F1m", "SNLI$\\to$MNLI, MiniLM"), ("F2m", "MNLI$\\to$SNLI, MiniLM")]
# method key in real_summary.csv -> label, colour, marker (colour = score geometry as in Fig. 1-4)
METHODS = [("raw|0.0", r"raw $\lambda{=}0$", fs.LAMBDA_COLOURS["0"], "o"),
           ("raw|0.5", r"raw $\lambda{=}\frac{1}{2}$", fs.LAMBDA_COLOURS["0.5"], "^"),
           ("raw|1.0", r"raw $\lambda{=}1$", fs.LAMBDA_COLOURS["1"], "D"),
           ("raw|ell", "ellipsoid (Messoudi)", "#7a7a7a", "v"),
           ("box|bonf", "boxes, Bonferroni", "#CC79A7", "P"),
           ("nocf", "no conformal", fs.OTHER_COLOURS["no-conformal"], "x")]
FACE = {"different": None, "inconclusive": "white", "equivalent": "#cccccc"}
CONTRASTS = [("raw|0.0", "raw|1.0", fs.LAMBDA_COLOURS["0"], "o", r"$\lambda{=}0$ vs. $\lambda{=}1$"),
             ("raw|0.5", "raw|1.0", fs.LAMBDA_COLOURS["0.5"], "^", r"$\lambda{=}\frac{1}{2}$ vs. $\lambda{=}1$")]


def main():
    s = pd.read_csv(os.path.join(RES, "real_summary.csv"))
    s = s[s.n_cal == NCAL]
    ct = pd.read_csv(os.path.join(RES, "real_contrasts.csv"))
    ct = ct[ct.n_cal == NCAL]
    allc = [c for c in CASES + FAIL if c[0] in set(s.case)]
    n_main = sum(1 for c, _ in allc if not c.startswith("F"))
    ypos = {c: (i if i < n_main else i + 0.8) for i, (c, _) in enumerate(allc)}
    fs.apply(fs.NARROW_WIDTH_IN)
    fig, axes = plt.subplots(1, 3, figsize=(fs.NARROW_WIDTH_IN, 3.3), sharey=True,
                             gridspec_kw=dict(width_ratios=[1.15, 1, 1.05], wspace=0.1))
    fig.subplots_adjust(left=0.34, right=0.995, top=0.94, bottom=0.38)
    a, b, c = axes
    step = 0.11
    off = {k: (j - (len(METHODS) - 1) / 2) * step for j, (k, *_) in enumerate(METHODS)}
    for k, lab, col, mk in METHODS:
        d = s[s.method == k]
        for _, r in d.iterrows():
            if r.case not in ypos:
                continue
            y = ypos[r.case] + off[k]
            a.plot([r.cov_ci_split_lo, r.cov_ci_split_hi], [y, y], color=col, lw=2.2, solid_capstyle="butt", alpha=0.45)
            a.plot([r.cov_ci_item_lo, r.cov_ci_item_hi], [y, y], color=col, lw=0.8)
            a.plot([r["cov"]], [y], marker=mk, ms=3.6, color=col, mec=col, mew=0.8, ls="none")
            if k != "nocf" and pd.notna(r["logcount_vs_nocf"]):
                b.plot([r["vs_nocf_ci_split_lo"], r["vs_nocf_ci_split_hi"]], [y, y], color=col, lw=2.2, solid_capstyle="butt", alpha=0.45)
                b.plot([r["vs_nocf_ci_item_lo"], r["vs_nocf_ci_item_hi"]], [y, y], color=col, lw=0.8)
                b.plot([r["logcount_vs_nocf"]], [y], marker=mk, ms=3.6, color=col, mec=col, mew=0.8, ls="none")
    lf = pd.read_csv(os.path.join(RES, "real_lattice_fraction.csv"))
    lf = lf[(lf.n_cal == NCAL) & (lf.family == "no conformal")].set_index("case")
    for k, _ in allc:
        g = float(lf.loc[k, "gap_max"])
        b.plot([g, g], [ypos[k] - 0.42, ypos[k] + 0.42], color="k", lw=1.0, zorder=1)
    a.axvline(1 - ALPHA, color="k", lw=0.6, ls="--")
    a.set_xlabel("coverage")
    a.set_title("(a) coverage", loc="left")
    b.axvline(0, color="k", lw=0.6, ls="--")
    b.set_xlabel("log count $-$\nno-conf.")
    b.set_title("(b) size", loc="left")
    # (c) paired contrasts of the log count, per dimension, with the margin of every case on one scale
    c.axvspan(-DELTA_DIM, DELTA_DIM, color="#e6e6e6", lw=0, zorder=0)
    c.axvline(0, color="k", lw=0.5, zorder=1)
    for j, (A, B, col, mk, lab) in enumerate(CONTRASTS):
        d = ct[(ct.A == A) & (ct.B == B)]
        for _, r in d.iterrows():
            if r.case not in ypos:
                continue
            y = ypos[r.case] + (j - 0.5) * 0.18
            kd = r.K - 1
            c.plot([r.lo95 / kd, r.hi95 / kd], [y, y], color=col, lw=0.8, zorder=2)
            face = FACE.get(r.verdict)
            c.plot([r.diff_split / kd], [y], marker=mk, ms=3.6, mec=col, mew=0.8, mfc=col if face is None else face, ls="none", zorder=3)
    c.set_xlabel("$\\Delta$ per dimension\n($<0$: smaller)")
    c.set_title("(c) contrast", loc="left")
    a.set_yticks([ypos[k] for k, _ in allc])
    a.set_yticklabels([lab for _, lab in allc])
    a.set_ylim(max(ypos.values()) + 0.6, -0.6)
    for ax in axes:
        ax.tick_params(axis="y", length=0)
        ax.grid(axis="y", color="#eeeeee", lw=0.5, zorder=0)
        ax.set_axisbelow(True)
    if any(k.startswith("F") for k in ypos):
        for ax in axes:
            ax.axhline(n_main - 0.5 + 0.4, color="#999999", lw=0.5)
    h1 = [Line2D([], [], color=col, marker=mk, ms=3.6, lw=0, label=lab) for _, lab, col, mk in METHODS]
    h2 = [Line2D([], [], color="k", lw=1.0, label="(b) whole lattice"),
          Line2D([], [], color="#555555", lw=2.2, alpha=0.45, label="95% CI, splits (thick)"),
          Line2D([], [], color="#555555", lw=0.8, label="95% bootstrap, items (thin)")]
    h3 = [Line2D([], [], color="k", marker="o", ms=3.6, ls="none", mfc="k", label="(c) CI excludes 0"),
          Line2D([], [], color="k", marker="o", ms=3.6, ls="none", mfc="white", label="(c) inconclusive"),
          Line2D([], [], color="k", marker="o", ms=3.6, ls="none", mfc="#cccccc", label=r"(c) equivalent ($\pm\delta$)")]
    fig.legend(handles=h1 + h2 + h3, loc="lower center", ncol=3, frameon=False, columnspacing=0.6, handlelength=1.2,
               bbox_to_anchor=(0.5, 0.0), borderaxespad=0.1)
    fig.savefig(OUT)
    f = s[s.is_failure_case & ~s.method.isin(["nocf", "lac", "aps", "raps"])]
    print("failure cases, raw|1.0 coverage, item CI, breaks:")
    print(f[f.method == "raw|1.0"][["case", "cov", "cov_ci_item_lo", "cov_ci_item_hi", "breaks_item_ci"]].to_string())
    print("whole-lattice gap (ln lattice - no-conformal log count), as drawn in (b):", {k: round(float(lf.loc[k, "gap_max"]), 2) for k, _ in allc})
    print(f"cases drawn: {[k for k, _ in allc]}; contrast verdicts:")
    print(ct[ct.A.isin([x[0] for x in CONTRASTS]) & (ct.B == "raw|1.0")].groupby("A").verdict.value_counts().to_string())


if __name__ == "__main__":
    main()
