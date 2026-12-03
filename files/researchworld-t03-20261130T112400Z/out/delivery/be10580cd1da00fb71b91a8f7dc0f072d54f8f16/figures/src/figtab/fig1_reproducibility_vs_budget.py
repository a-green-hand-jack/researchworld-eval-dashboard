"""Fig 1 (claim C1): share of non-tied instances whose single-run conclusion reproduces, vs budget.

Reads cell_summary. One panel per (dataset, model), rows ordered by d. Lines = clean arm B;
markers = the practitioner defaults at their own budget (A_K triangle, A_P diamond = arm D at 500 coalitions, d >= 12; filled =
default enumerates exactly, so no run-to-run variance). Dashed grey = the pre-stated 0.90 bar.
Cells not run are blank panels marked "not run". Text in a panel: tied share (top-1 | top-3).
"""
import argparse
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, LogLocator, NullFormatter, NullLocator

sys.path.insert(0, str(Path(__file__).parent.parent))
from figtab import io, style  # noqa: E402


def _kfmt(v, _):  # plain text, no superscripts (mathtext exponents print below the type floor)
    return f"{v / 1e6:g}M" if v >= 1e6 else f"{v / 1e3:g}k" if v >= 1e3 else f"{v:g}"


LINE_ARM = "B"
DEFAULT_MARK = {"A_K": "^", "A_P": "D"}


ROW_IN, BOTTOM_IN = 0.54, 1.0    # inches per panel row; space under the panels for ticks, x-label and legend (whole figure <= 4.0 in)


def main(results_dir, out):
    style.apply()
    cs, src = io.load(results_dir, "cell_summary")
    have_any = set(zip(cs.dataset, cs.model))        # cells with any row, whatever the stratum
    planned = set(have_any)
    try:   # cells analysis lists as planned but without result: drawn as "not run"
        nr_, _ = io.load(results_dir, "cells_not_run")
        nr_ = nr_[nr_.reason.str.startswith("planned")]   # core-grid cells whose job gave no result
        planned |= set(zip(nr_.dataset.replace(io.DATASET_NAME), nr_.model))
    except FileNotFoundError:
        pass
    cs = cs[cs.stratum == style.PRIMARY_STRATUM]
    dim = {ds: style.DATASET_D[ds] for ds, _ in planned}
    datasets = sorted(dim, key=lambda ds: (dim[ds], ds))
    models = [m for m in style.MODEL_ORDER if m in {m_ for _, m_ in planned}]
    nr, nc = len(datasets), len(models)
    fig, axes = plt.subplots(nr, nc, figsize=(style.TEXT_W, ROW_IN * nr + BOTTOM_IN + 0.2),
                             sharey=True, squeeze=False)
    for i, ds in enumerate(datasets):
        for j, m in enumerate(models):
            ax = axes[i][j]
            sub = cs[(cs.dataset == ds) & (cs.model == m)]
            ax.axhline(style.PASS_BAR, color=style.MUTED, lw=0.7, ls=(0, (3, 2)), zorder=1)
            tied = []
            for (meas, k, thr), st in style.PRIMARY.items():
                rows = sub[(sub.measure == meas) & (sub.k == k) & (sub.threshold == thr)]
                if len(rows):
                    tied.append(f"{100 * rows.tied_share.iloc[0]:.0f}")
                line = rows[rows.arm == LINE_ARM].sort_values("budget_evals")
                if len(line):
                    ax.fill_between(line.budget_evals, line.ci_lo, line.ci_hi, color=st["color"],
                                    alpha=0.2, lw=0)
                    ax.plot(line.budget_evals, line.pass_share, color=st["color"], ls=st["ls"],
                            marker=st["marker"], ms=2.5)
                for arm, mk in DEFAULT_MARK.items():
                    if arm == "A_P":   # the permutation default is represented by arm D at 500 coalitions (d >= 12)
                        dflt = rows[(rows.arm == "D") & rows.budget_label.astype(str).str.contains("stand-in")
                                    & (rows.d >= 12)]
                    else:
                        dflt = rows[(rows.arm == arm) & rows.is_default_budget]
                    for _, r in dflt.iterrows():
                        ax.errorbar([r.budget_evals], [r.pass_share],
                                    yerr=[[r.pass_share - r.ci_lo], [r.ci_hi - r.pass_share]],
                                    color=st["color"], marker=mk, ms=4.5, mew=1.0,
                                    mfc=st["color"] if r.enumerates_exactly else "white",
                                    mec=st["color"], ls="none", elinewidth=0.7, capsize=0, zorder=5)
            if sub.empty:
                ax.text(0.5, 0.5, "not run" if (ds, m) not in have_any else "no exact\nreference", transform=ax.transAxes, ha="center", va="center",
                        color=style.MUTED)
                ax.set_xlim(1e3, 1e6)
            else:
                pass   # tied shares are in Table 1b (all cells); keeping 8 pt type free of in-panel annotation
            ax.set_xscale("log")
            ax.xaxis.set_major_locator(LogLocator(base=10, numticks=3))
            ax.xaxis.set_major_formatter(FuncFormatter(_kfmt))
            ax.xaxis.set_minor_locator(NullLocator())
            if sub.empty:
                ax.set_xticks([])
            ax.set_ylim(-0.02, 1.04)
            ax.set_yticks([0, 0.5, 1.0])
            ax.set_yticklabels(["0", ".5", "1"])
            if i == 0:
                ax.set_title(m)
            if j == 0:
                ax.set_ylabel(f"{style.SHORT.get(ds, ds)}\nd={dim[ds]}", rotation=0, ha="right", va="center", labelpad=4)
            if i < nr - 1:
                ax.tick_params(labelbottom=False)
    handles = [Line2D([], [], color=st["color"], ls=st["ls"], marker=st["marker"], ms=3, label=st["label"])
               for st in style.PRIMARY.values()]
    handles += [Line2D([], [], color=style.MUTED, ls=(0, (3, 2)), lw=0.7, label="required share 0.90"),
                Line2D([], [], color=style.INK, marker="^", mfc="white", ls="none", ms=4.5,
                       label="Kernel SHAP default"),
                Line2D([], [], color=style.INK, marker="D", mfc="white", ls="none", ms=4.5,
                       label="Permutation stand-in"),
                Line2D([], [], color=style.INK, marker="o", mfc=style.INK, ls="none", ms=4.5,
                       label="filled: default is exact"),
                Line2D([], [], color="none", label="2d points: rank-aware solve")]
    fig.legend(handles=handles, loc="lower center", ncol=3, bbox_to_anchor=(0.5, 0.0), frameon=False,
               columnspacing=0.8, handletextpad=0.3)
    H = ROW_IN * nr + BOTTOM_IN + 0.2
    fig.supxlabel("model evaluations per run (coalitions × background rows)", y=0.62 / H)
    fig.supylabel("share of non-tied instances reproduced", x=0.0, y=0.58)
    fig.subplots_adjust(left=0.235, right=0.99, top=0.94, bottom=BOTTOM_IN / H, hspace=0.2, wspace=0.12)
    fig.savefig(out)
    print(f"Fig1 <- {src} stratum={style.PRIMARY_STRATUM} line arm={LINE_ARM} "
          f"default arms={list(DEFAULT_MARK)}; datasets={datasets} models={models}; "
          "CI=as given in cell_summary")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("results_dir")
    ap.add_argument("out")
    main(**vars(ap.parse_args()))
