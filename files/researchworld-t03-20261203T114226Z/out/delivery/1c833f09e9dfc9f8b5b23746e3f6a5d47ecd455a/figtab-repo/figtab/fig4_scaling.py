"""Fig. 4: (a) run-to-run variance of the attribution vs random budget, log-log, with a 1/m reference;
(b) fitted exponent with CI per (dataset, model, explainer), vertical line at -1.

Input: scaling.csv (row_type point / fit; the analysis role fits, this script only draws).
Usage: python -m figtab.fig4_scaling RESULTS_DIR OUT.pdf
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from figtab import style, data

COLS = ["row_type", "dataset", "model", "explainer"]
SHORT = {"kernel_dflt": "KernelSHAP dflt", "kernel": "KernelSHAP", "perm": "Permutation"}
MARK = {"kernel_dflt": "o", "kernel": "o", "perm": "^"}


def main(results_dir, out):
    style.apply()
    s = data.read(results_dir, "scaling", COLS + ["m_random", "var_runs_rel_mean", "x_axis", "exponent_rel",
                                                  "exponent_rel_lo", "exponent_rel_hi", "consistent_with_minus1",
                                                  "fit_set", "fit_domain"])
    pts = s[(s.row_type == "point") & (s.m_random > 0)]
    fit = s[(s.row_type == "fit") & (s.x_axis == "m_random") & (s.fit_set == "m_ge_2d")].copy()
    fit["label"] = fit.dataset + " · " + fit.model + " · " + fit.explainer.map(SHORT)
    fit = fit.sort_values(["explainer", "dataset", "model"]).reset_index(drop=True)
    n = len(fit)
    fig, (a, b) = plt.subplots(1, 2, figsize=(style.width_in(), min(0.14 * n + 2.1, 7.0)),
                               gridspec_kw={"width_ratios": [1, 1.1]})
    datasets = sorted(pts.dataset.unique())
    for (ds, mod, e), c in pts.groupby(["dataset", "model", "explainer"]):
        c = c.sort_values("m_random")
        a.plot(c.m_random, c.var_runs_rel_mean, color=style.OKABE_ITO[datasets.index(ds) % 7],
               marker=MARK.get(e, "o"), ms=2.5, lw=0.8, ls="-" if mod == sorted(pts.model.unique())[0] else "--")
    a.set_xscale("log"); a.set_yscale("log")
    x = np.array(a.get_xlim()); ylim = a.get_ylim()
    y0 = np.nanmedian(pts.var_runs_rel_mean * pts.m_random)   # a 1/m line through the middle of the points
    a.plot(x, y0 / x, color="k", lw=1.2, ls=":", label=r"$\propto 1/m$")
    a.set_xlim(x); a.set_ylim(ylim)
    a.set_xlabel("random budget $m$ (model evaluations)")
    a.set_ylabel("run-to-run variance / $\\|\\bar\\phi\\|^2$")
    a.legend(frameon=False, fontsize=style.FLOOR_PT, loc="upper right")
    for i, r in fit.iterrows():
        if r.fit_domain == "low_d_finite_population":   # m approaches the enumeration size: not a power-law fit, point only
            b.plot(r.exponent_rel, i, "D", color="0.5", ms=3, mfc="white")
            continue
        col = "k" if r.consistent_with_minus1 == 1 else style.OKABE_ITO[1]
        b.plot([r.exponent_rel_lo, r.exponent_rel_hi], [i, i], color=col, lw=1.2)
        b.plot(r.exponent_rel, i, MARK.get(r.explainer, "o"), color=col, ms=3.5,
               mfc="k" if r.consistent_with_minus1 == 1 else "white")
    b.axvline(-1, color="k", lw=0.8, ls=":")
    b.set_yticks(range(n)); b.set_yticklabels(fit.label, fontsize=style.FLOOR_PT)
    b.set_ylim(n - 0.5, -0.5)
    b.set_xlabel("fitted exponent (95% CI)")
    from matplotlib.lines import Line2D
    models = sorted(pts.model.unique())
    ha = [Line2D([], [], color=style.OKABE_ITO[i % 7], lw=1.5, label=ds) for i, ds in enumerate(datasets)]
    ha += [Line2D([], [], color="0.3", lw=0.8, ls="-" if j == 0 else "--", label=m) for j, m in enumerate(models)]
    ha += [Line2D([], [], color="0.3", marker=MARK[e], ls="none", ms=3, label=data.EXPLAINER_LABEL[e].split(" (")[0] if e == "perm" else "KernelSHAP")
           for e in ("kernel", "perm")]
    hb = [Line2D([], [], color="k", marker="o", ls="none", ms=3.5, label="CI contains $-1$"),
          Line2D([], [], color=style.OKABE_ITO[1], marker="o", mfc="white", ls="none", ms=3.5, label="CI excludes $-1$"),
          Line2D([], [], color="0.5", marker="D", mfc="white", ls="none", ms=3, label="point only (low $d$)")]
    fig.legend(handles=ha, loc="lower center", ncol=4, frameon=False, fontsize=style.FLOOR_PT, bbox_to_anchor=(0.5, 0.0))
    fig.legend(handles=hb, loc="lower center", ncol=3, frameon=False, fontsize=style.FLOOR_PT, bbox_to_anchor=(0.5, 0.12))
    fig.tight_layout(rect=(0, 0.24, 1, 1))
    style.check_text_sizes(fig)
    style.save(fig, out, {"Subject": "fig4; " + data.provenance(results_dir, ["scaling"])})
    print(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
