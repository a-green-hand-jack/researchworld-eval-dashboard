"""Fig 4 (yardstick): explainer repeat-run noise against other sources of variation in the same attribution, on the same
instances: P(top-3 sets differ) and relative L2, per cell (a, b); the pooled ratio rho = explainer q3 / retraining q3
with its hierarchical-bootstrap CI and the per-cell ratios (c).

Reads yardstick_summary.csv and yardstick_ratio.csv (written by analysis's 08_summaries.py) from RESULTS_DIR.
Nothing is recomputed here. usage: fig4_yardstick.py RESULTS_DIR OUT_DIR
"""
import sys, os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style
from common import read_results, DATASET_LABEL

# source -> (label, marker, face, colour); filter "rashomon" is the primary retraining variant
SOURCES = [("explainer_default_rowD", "explainer, library default (row D)", "o", "#000000"),
           ("explainer_default_rowP", "explainer, same budget, no $\\ell_1$ (row P)", "o", "0.55"),
           ("background_resample", "background resample", "s", "0.35"),
           ("seed_retrain", "seed-only retrain", "^", "0.35"),
           ("bootstrap_retrain", "bootstrap retrain", "D", "0.35")]


def main(results_dir, out_dir):
    style.apply()
    Y = read_results(results_dir, "yardstick_summary.csv")
    Rt = read_results(results_dir, "yardstick_ratio.csv")
    Y = Y[(Y["filter"] == "-") | (Y["filter"] == "rashomon")].copy()
    Y = Y[Y.source.isin([s for s, *_ in SOURCES])]
    cells = Y[["dataset", "model"]].drop_duplicates().sort_values(["dataset", "model"]).values.tolist()
    n = len(cells)
    if n == 0:
        raise ValueError("yardstick_summary.csv has no cells")
    fig = plt.figure(figsize=(style.TEXT_WIDTH_IN - 0.1, 1.5 + 0.2 * n))
    gs = GridSpec(1, 3, figure=fig, width_ratios=[1, 1, 1.1], wspace=0.12, left=0.19, right=0.985, top=0.80, bottom=0.30)
    axq, axl, axr = fig.add_subplot(gs[0]), fig.add_subplot(gs[1]), fig.add_subplot(gs[2])
    ypos = {tuple(c): i for i, c in enumerate(cells)}
    for ax, col, lab in ((axq, "q3", "$P$(top-3 sets differ)"), (axl, "relL2", "relative $\\ell_2$ difference")):
        for src, _, mk, colr in SOURCES:
            g = Y[Y.source == src]
            for _, r in g.iterrows():
                y = ypos[(r.dataset, r.model)]
                ax.plot(r[col], y, mk, color=colr, ms=4.5, mfc=colr if src != "explainer_default_rowP" else "white",
                        mec=colr, zorder=3)
                if col == "q3" and pd.notna(r.get("q3_lo", np.nan)):
                    ax.hlines(y, r.q3_lo, r.q3_hi, color=colr, lw=0.9, zorder=2)
        ax.set_xlabel(lab)
        ax.set_ylim(n - 0.5, -0.5)
        ax.grid(axis="y", lw=0.3, color="0.85")
    axq.set_yticks(range(n))
    axq.set_yticklabels([f"{DATASET_LABEL.get(d, d)} {m.upper()}" for d, m in cells])
    axl.set_yticks(range(n)); axl.set_yticklabels([])
    axq.axvline(0.05, color="0.6", lw=0.6, ls=":"); axq.axvline(0.10, color="0.6", lw=0.6, ls=":")
    axq.set_title("(a) top-3 flips", loc="left", fontsize=style.MIN_PT)
    axl.set_title("(b) $\\ell_2$ change", loc="left", fontsize=style.MIN_PT)
    # (c) ratio: pooled with CI, per-cell values as small marks
    Rt = Rt.reset_index(drop=True)
    labs = []
    for i, r in Rt.iterrows():
        colr = "#000000" if r.explainer_row == "rowD" else "0.55"
        mk = "D" if r.retrain_variant == "boot" else "^"
        axr.errorbar(r.rho, i, xerr=[[r.rho - r.lo], [r.hi - r.rho]], fmt=mk, color=colr, ms=5, capsize=2, lw=1, zorder=3)
        pc = [float(x) for x in str(r.per_cell_ratio).split(";") if x]
        axr.plot(pc, [i] * len(pc), "|", color=colr, ms=6, alpha=0.7, zorder=2)
        labs.append(f"{'row D' if r.explainer_row == 'rowD' else 'row P'} / "
                    f"{'bootstrap' if r.retrain_variant == 'boot' else 'seed-only'}")
    axr.axvline(1.0, color="0.3", lw=0.8)
    axr.set_xscale("log")
    axr.set_yticks(range(len(Rt))); axr.set_yticklabels(labs); axr.yaxis.tick_right()
    axr.set_ylim(len(Rt) - 0.5, -0.5)
    axr.set_xlabel("ratio $\\rho$ = explainer / retrain $q_3$")
    axr.set_title("(c) pooled ratio, 95% CI", loc="left", fontsize=style.MIN_PT)
    handles = [plt.Line2D([], [], marker=mk, color=colr, ls="", ms=4.5, mfc=colr if s != "explainer_default_rowP" else "white", label=l)
               for s, l, mk, colr in SOURCES]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, fontsize=style.MIN_PT, bbox_to_anchor=(0.5, 0.0))
    os.makedirs(out_dir, exist_ok=True)
    style.save(fig, os.path.join(out_dir, "fig4_yardstick.pdf"))
    print("wrote fig4_yardstick.pdf for", n, "cells")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
