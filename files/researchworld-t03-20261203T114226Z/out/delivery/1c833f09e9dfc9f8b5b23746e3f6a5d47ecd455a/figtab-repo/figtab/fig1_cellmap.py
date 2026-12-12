"""Fig. 1: P(agree) with CI per headline cell, one panel per explainer row.

Input: cells.csv (headline rows, black-box). Draws, computes nothing.
Usage: python -m figtab.fig1_cellmap RESULTS_DIR OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from figtab import style, data

THR_PASS, THR_LOW = 0.95, 0.80
REGIME_TAG = {"enumerated": "E", "partial": "P", "sampled": "S", "random": "R"}


def main(results_dir, out):
    style.apply()
    cells = data.headline(data.read(results_dir, "cells", data.CELLS_COLS))
    rows = cells[["dataset", "model"]].drop_duplicates().sort_values(["dataset", "model"])
    labels = [f"{a} · {b}" for a, b in zip(rows.dataset, rows.model)]
    ypos = {(a, b): i for i, (a, b) in enumerate(zip(rows.dataset, rows.model))}
    expl = [e for e in data.EXPLAINER_LABEL if e in set(cells.explainer)]
    n = len(rows)
    height = min(0.22 * n + 2.0, 9.0)
    fig, axes = plt.subplots(1, len(expl), figsize=(style.width_in(), height), sharey=True, sharex=True)
    axes = np.atleast_1d(axes)
    lo_all = np.nanmin(np.r_[cells.ci_lo, cells.wilson_lo, THR_LOW])
    xmin = max(0.0, np.floor((lo_all - 0.02) * 20) / 20)
    for ax, e in zip(axes, expl):
        sub = cells[cells.explainer == e]
        ax.axvline(THR_PASS, color="k", lw=0.8)
        ax.axvline(THR_LOW, color="k", lw=0.8, ls=(0, (3, 2)))
        for _, r in sub.iterrows():
            y = ypos[(r.dataset, r.model)]
            v = r.verdict
            ax.plot([r.wilson_lo, r.wilson_hi], [y, y], color="0.55", lw=0.6, marker="|", ms=3, zorder=1)
            ax.plot([r.ci_lo, r.ci_hi], [y, y], color=style.VERDICT[v], lw=1.2, zorder=2)
            ax.plot(r.p_agree, y, style.VERDICT_MARKER[v], color=style.VERDICT[v],
                    mfc="white" if v == "undecided" else style.VERDICT[v], ms=4, zorder=3)
            if r.chance_uniform >= xmin:
                ax.plot(r.chance_uniform, y, marker="|", color="0.4", ms=5, zorder=1, ls="none")
            tag = REGIME_TAG.get(r.regime, "?")
            if r.regime == "partial":
                tag += f"{100 * r.frac_random_budget:.0f}"
            ax.annotate(tag, (1.0, y), xytext=(2, 0), textcoords="offset points",
                        xycoords=("axes fraction", "data"), fontsize=style.FLOOR_PT, va="center")
        ax.set_title(data.EXPLAINER_LABEL[e].replace(" (", "\n(").replace("Permutation sampling", "Permutation\nsampling"), fontsize=style.MIN_PT)
        ax.set_xlim(xmin, 1.0)
        ax.set_ylim(n - 0.5, -0.5)
        ax.set_xlabel("P(agree)")
        ax.set_xticks([t for t in (0.8, 0.9, 1.0) if t >= xmin])
    axes[0].set_yticks(range(n))
    axes[0].set_yticklabels(labels)
    fig.subplots_adjust(left=0.27, right=0.93, wspace=0.45, bottom=1.4 / height, top=1 - 0.55 / height)
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=style.VERDICT[v], marker=style.VERDICT_MARKER[v], ls="none", ms=4,
                      mfc="white" if v == "undecided" else style.VERDICT[v], label=v)
               for v in ("sufficient", "undecided", "insufficient") if v in set(cells.verdict) or v == "undecided"]
    handles += [Line2D([], [], color="0.3", lw=1.2, label="bootstrap 95% CI"),
                Line2D([], [], color="0.55", lw=0.6, marker="|", ms=3, label="Wilson 95% interval"),
                Line2D([], [], color="k", lw=0.8, label="0.95"), Line2D([], [], color="k", lw=0.8, ls=(0, (3, 2)), label="0.80")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=style.FLOOR_PT,
               bbox_to_anchor=(0.5, 0.0), columnspacing=1.0, handletextpad=0.4)
    off = cells.chance_uniform[cells.chance_uniform < xmin]
    note = (f"Chance level of every cell: {off.min():.2f}–{off.max():.2f} (left of the axis). " if len(off) else "")
    import textwrap
    note = textwrap.fill(note + "E: enumerated; P<k>: partially enumerated, k% of the budget random; "
                         "R: permutation sampling (random).", 80)
    fig.text(0.5, 0.78 / height, note, ha="center", va="center", fontsize=style.FLOOR_PT, color="0.25")
    style.check_text_sizes(fig)
    style.save(fig, out, {"Subject": "fig1; " + data.provenance(results_dir, ["cells"])})
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
