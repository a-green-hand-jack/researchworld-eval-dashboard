"""Fig. 5: background fixed vs redrawn at every run: paired difference in P(agree) with its CI, per dataset x model.

Input: redraw_vs_fixed.csv (first 50 random-sample instances, R = 10, eps = 0.10). Draws, computes nothing;
the difference, its paired bootstrap CI and the winner are the analysis role's columns.
Usage: python -m figtab.fig_redrawn RESULTS_DIR OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D

from figtab import style, data

COLS = ["dataset", "model", "explainer", "N", "R", "p_redrawn", "p_fixed", "diff", "diff_lo", "diff_hi", "winner", "eps"]
WINNER_STYLE = {"fixed_higher": (style.OKABE_ITO[1], "v"), "redrawn_higher": (style.OKABE_ITO[0], "^"),
                "none_detected": ("0.5", "s")}


def main(results_dir, out):
    style.apply()
    rd = data.read(results_dir, "redraw_vs_fixed", COLS)
    rows = rd[["dataset", "model"]].drop_duplicates().sort_values(["dataset", "model"])
    ypos = {(a, b): i for i, (a, b) in enumerate(zip(rows.dataset, rows.model))}
    expl = [e for e in data.EXPLAINER_LABEL if e in set(rd.explainer)]
    n = len(rows)
    height = 0.2 * n + 1.5
    fig, axes = plt.subplots(1, len(expl), figsize=(style.width_in(), height), sharey=True, sharex=True)
    axes = np.atleast_1d(axes)
    for ax, e in zip(axes, expl):
        ax.axvline(0, color="k", lw=0.8)
        for r in rd[rd.explainer == e].itertuples():
            y = ypos[(r.dataset, r.model)]
            col, mk = WINNER_STYLE[r.winner]
            ax.plot([r.diff_lo, r.diff_hi], [y, y], color=col, lw=1.2)
            ax.plot(r.diff, y, mk, color=col, ms=4)
        ax.set_title(data.name(e), fontsize=style.MIN_PT)
        ax.set_xlabel("redrawn $-$ fixed in P(agree)")
        ax.set_ylim(n - 0.5, -0.5)
    axes[0].set_yticks(range(n))
    axes[0].set_yticklabels([f"{a} · {b}" for a, b in zip(rows.dataset, rows.model)])
    fig.subplots_adjust(left=0.33, right=0.98, wspace=0.08, bottom=1.0 / height, top=1 - 0.4 / height)
    handles = [Line2D([], [], color=c, marker=m, ls="none", ms=4, lw=1.2, label=lab)
               for lab, (c, m) in (("fixed higher (CI below 0)", WINNER_STYLE["fixed_higher"]),
                                   ("redrawn higher (CI above 0)", WINNER_STYLE["redrawn_higher"]),
                                   ("no difference found", WINNER_STYLE["none_detected"]))
               if lab[:5] in ("fixed", "redra", "no di")]
    used = set(rd.winner)
    handles = [h for h, w in zip(handles, ("fixed_higher", "redrawn_higher", "none_detected")) if w in used]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=style.FLOOR_PT,
               bbox_to_anchor=(0.5, 0.0), columnspacing=1.0, handletextpad=0.4)
    style.check_text_sizes(fig)
    style.save(fig, out, {"Subject": "fig5; " + data.provenance(results_dir, ["redraw_vs_fixed"])})
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
