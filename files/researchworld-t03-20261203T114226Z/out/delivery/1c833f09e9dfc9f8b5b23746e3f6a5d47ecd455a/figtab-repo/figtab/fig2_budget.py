"""Fig. 2: P(agree) vs budget (model evaluations, log x), grid rows of cells.csv; default budget ringed.

Usage: python -m figtab.fig2_budget RESULTS_DIR OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np

from figtab import style, data

GRID_COLS = ["dataset", "model", "explainer", "m_eff", "is_default", "table", "model_class", "d", "regime",
             "p_agree", "ci_lo", "ci_hi", "N", "R"]
LINESTYLES = ["-", "--", ":", "-."]


def main(results_dir, out):
    style.apply()
    cells = data.read(results_dir, "cells", GRID_COLS)
    g = cells[(cells.table == "grid") & (cells.model_class == "blackbox")]
    expl = [e for e in data.EXPLAINER_LABEL if e in set(g.explainer)]
    datasets = sorted(g.dataset.unique(), key=lambda s: (g[g.dataset == s].d.iloc[0], s))
    models = sorted(g.model.unique())
    fig, axes = plt.subplots(1, len(expl), figsize=(style.width_in(), 3.1), sharey=True, sharex=True)
    axes = np.atleast_1d(axes)
    for ax, e in zip(axes, expl):
        ax.axhline(0.95, color="k", lw=0.8)
        ax.axhline(0.80, color="k", lw=0.8, ls=(0, (3, 2)))
        for i, ds in enumerate(datasets):
            for j, mod in enumerate(models):
                c = g[(g.explainer == e) & (g.dataset == ds) & (g.model == mod)].sort_values("m_eff")
                if c.empty:
                    continue
                col = style.OKABE_ITO[i % len(style.OKABE_ITO)]
                ax.fill_between(c.m_eff, c.ci_lo, c.ci_hi, color=col, alpha=0.15, lw=0)
                ax.plot(c.m_eff, c.p_agree, color=col, ls=LINESTYLES[j % 4], lw=1, marker="o", ms=2.5)
                dflt = c[c.is_default == 1]
                ax.plot(dflt.m_eff, dflt.p_agree, "o", mfc="none", mec="k", ms=7, mew=0.8)
        ax.set_xscale("log")
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ax.set_title(data.EXPLAINER_LABEL[e], fontsize=style.MIN_PT)
        ax.set_xlabel("budget (model evaluations)")
    axes[0].set_ylabel("P(agree)")
    handles = [plt.Line2D([], [], color=style.OKABE_ITO[i % 7], lw=1.5,
                          label=f"{ds} ($d$={int(g[g.dataset == ds].d.iloc[0])})") for i, ds in enumerate(datasets)]
    handles += [plt.Line2D([], [], color="0.3", ls=LINESTYLES[j % 4], lw=1, label=m) for j, m in enumerate(models)]
    handles += [plt.Line2D([], [], marker="o", mfc="none", mec="k", ls="none", ms=7, label="default budget")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=style.FLOOR_PT, bbox_to_anchor=(0.5, 0.05))
    fig.text(0.5, 0.01, f"Chance level (uniform): {g.chance_uniform.min():.2f}–{g.chance_uniform.max():.2f} in every cell (below the axis).",
             ha="center", va="bottom", fontsize=style.FLOOR_PT, color="0.25")
    fig.subplots_adjust(bottom=0.42, wspace=0.12)
    style.check_text_sizes(fig)
    style.save(fig, out, {"Subject": "fig2; " + data.provenance(results_dir, ["cells"])})
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
