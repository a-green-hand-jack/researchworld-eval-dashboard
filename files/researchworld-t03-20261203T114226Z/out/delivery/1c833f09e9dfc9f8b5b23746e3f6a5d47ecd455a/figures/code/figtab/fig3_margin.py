"""Fig. 3: P(agree) vs instance margin, with the margin where it reaches 0.95 marked.

Inputs: margin_curve.csv (binned curve, per explainer, two margin types), margin_crossing.csv.
Usage: python -m figtab.fig3_margin RESULTS_DIR OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from figtab import style, data

CURVE_COLS = ["scope", "explainer", "margin_type", "margin_mean", "n", "p_agree", "ci_lo", "ci_hi"]
CROSS_COLS = ["scope", "explainer", "margin_type", "n", "margin_at_095", "lo", "hi"]
# (scope, margin_type, crossing scope or None, label, colour, linestyle, marker) per row of panels
ROWS = [
    ("random sample", [("pooled", "reference_or_mean", "pooled", "margin of the 10-run mean", style.OKABE_ITO[0], "-", "o"),
                       ("pooled", "single_run", "pooled", "mean single-run margin", style.OKABE_ITO[1], "--", "s")]),
    ("margin-stratified set", [("stratified_by_screen_margin", "margin_screen", None, "screening margin (4 other runs)",
                                style.OKABE_ITO[2], ":", "^"),
                               ("stratified_by_plugin_margin", "margin_mean", "stratified+plugin", "margin of the 10-run mean",
                                style.OKABE_ITO[0], "-", "o")]),
]


def main(results_dir, out):
    style.apply()
    mc = data.read(results_dir, "margin_curve", CURVE_COLS)
    cr = data.read(results_dir, "margin_crossing", CROSS_COLS)
    expl = [e for e in data.EXPLAINER_LABEL if e in set(mc.explainer)]
    rows = [(name, curves) for name, curves in ROWS if mc.scope.isin([c[0] for c in curves]).any()]
    fig, axes = plt.subplots(len(rows), len(expl), figsize=(style.width_in() - 0.1, 1.9 * len(rows) + 1.0),
                             sharey=True, sharex=True, squeeze=False)
    for ri, (name, curves) in enumerate(rows):
        for ax, e in zip(axes[ri], expl):
            ax.axhline(0.95, color="k", lw=0.8)
            for scope, t, cscope, lab, col, ls, mk in curves:
                c = mc[(mc.scope == scope) & (mc.explainer == e) & (mc.margin_type == t)].sort_values("margin_mean")
                if not len(c):
                    continue
                ax.fill_between(c.margin_mean, c.ci_lo, c.ci_hi, color=col, alpha=0.15, lw=0)
                ax.plot(c.margin_mean, c.p_agree, color=col, ls=ls, marker=mk, ms=3, lw=1, label=lab)
                if ls == "-":   # n per bin of the solid curve
                    last = -9.0
                    for _, r in c.iterrows():   # n per bin; a label too close to the previous one is left out (full n in margin_curve.csv)
                        if r.margin_mean - last < 0.06:
                            continue
                        last = r.margin_mean
                        ax.annotate(f"{int(r.n)}", (r.margin_mean, 0.0), xycoords=("data", "axes fraction"),
                                    xytext=(0, 2), textcoords="offset points", ha="center",
                                    fontsize=style.FLOOR_PT, color="0.35", rotation=90)
                x = cr[(cr.scope == cscope) & (cr.explainer == e) & (cr.margin_type == t)] if cscope else cr.iloc[0:0]
                if len(x) and np.isfinite(x.margin_at_095.iloc[0]):
                    x = x.iloc[0]
                    if np.isfinite(x.lo) and np.isfinite(x.hi):
                        ax.axvspan(x.lo, x.hi, color=col, alpha=0.08, lw=0)
                    ax.axvline(x.margin_at_095, color=col, ls=ls, lw=0.8)
            if ri == 0:
                ax.set_title(data.EXPLAINER_LABEL[e], fontsize=style.MIN_PT)
            if ri == len(rows) - 1:
                ax.set_xlabel("instance margin")
        axes[ri][0].set_ylabel(f"P(agree)\n{name}")
    hs = {}
    for ax in axes.ravel():
        hs.update(dict(zip(*(lambda h, l: (l, h))(*ax.get_legend_handles_labels()))))
    fig.legend(list(hs.values()), list(hs.keys()), loc="lower center", ncol=2, frameon=False, fontsize=style.FLOOR_PT)
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    style.check_text_sizes(fig)
    style.save(fig, out, {"Subject": "fig3; " + data.provenance(results_dir, ["margin_curve", "margin_crossing"])})
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
