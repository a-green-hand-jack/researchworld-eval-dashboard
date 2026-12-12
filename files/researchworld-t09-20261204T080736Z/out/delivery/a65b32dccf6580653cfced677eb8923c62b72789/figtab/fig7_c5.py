"""Fig. 7 (C5a): do the outcome-free leverage L and the outcome-based corner diagnostics tell a practitioner which case they are in?

Inputs (experiment-repo results/summary/, written by analysis/c5_diagnostics.py):
  c5a_by_stratum.csv  part A: per stratum x graph family (and all families pooled), cell-bootstrap 95% CI: partial Spearman of
                      L with the empirical n Var given (log n, log p(1-p), log mean degree), and R^2 gain of log L over the same
                      three, against the arithmetic-mean-degree version L_a (gain_L_minus_La).
  c5_corr.csv         part B: Spearman of the realised |bias| of the pooled regression with the corner disagreement D, the
                      extrapolation-CV score and its ratio to the in-distribution score; cell-bootstrap 95% CI.
  c5_selection.csv    part B: selection by extrapolation-CV vs in-distribution CV: mean regret (RMSE of the selected model minus the
                      RMSE of the best fixed model of the candidate set), against a random pick and always the pooled regression.
Panels: (a) partial Spearman of L by stratum (colour = family); (b) gain of L over L_a in R^2 (same rows); (c) rank correlation of
|bias| with each diagnostic by subset; (d) selection regret, non-linear g.
Usage: python fig7_c5.py SUMMARY_DIR OUTDIR
"""
import json
import os
import subprocess
import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pool
import style

STRATA = [("verification_lin0", "verification (lin0)"), ("lin1_baseline_heterogeneity", "baselines (lin1)"),
          ("linear_g_baseline_or_exposure_bernoulli", "linear $g$, Bernoulli"),
          ("nonlinear_g_bernoulli", "non-linear $g$, Bernoulli"),
          ("cluster_or_saturation_design", "cluster or saturation")]
FAMS = [("ER", "#0072B2", "o"), ("BA", "#D55E00", "s"), ("SBM", "#009E73", "^"), ("RGG", "#CC79A7", "D"), ("WS", "#E69F00", "v"),
        ("all", "#000000", "P")]
NEED_A = ["stratum", "family", "cells", "partial_rho_L", "partial_rho_L_lo", "partial_rho_L_hi", "r2_gain_L", "gain_L_minus_La",
          "gain_L_minus_La_lo", "gain_L_minus_La_hi"]
NEED_C = ["subset", "cells", "predictor", "spearman_abs_bias", "ci_lo", "ci_hi"]
NEED_S = ["curv", "fam", "design", "cells", "regret_ex", "regret_in", "regret_random", "regret_frac"]
SUBSETS = [("all", "all cells"), ("nonlinear_g", "non-linear $g$"), ("linear", "linear $g$"), ("decidable_bias", "bias > 3 SE"),
           ("design=bern", "Bernoulli"), ("design=cluster", "cluster"), ("fam=ER", "ER"), ("fam=BA", "BA"), ("fam=SBM", "SBM")]
PREDS = [("D_mean", "corner disagreement $D$", "#0072B2", "o"), ("cv_ex_frac", "extrapolation-CV score", "#D55E00", "s"),
         ("cv_ratio_frac", "ratio to in-distribution CV", "#E69F00", "^")]


def rows_panel(ax, d, col, lo, hi, xlab, zero=True):
    """One group of markers per stratum, one marker per family; y grows downward."""
    for gi, (st, _) in enumerate(STRATA):
        q = d[d.stratum == st]
        fams = [f for f in FAMS if f[0] in set(q.family)]
        off = (np.arange(len(fams)) - (len(fams) - 1) / 2) * 0.13
        for (f, c, m), o in zip(fams, off):
            r = q[q.family == f].iloc[0]
            ax.errorbar(r[col], gi + o, xerr=[[r[col] - r[lo]], [r[hi] - r[col]]], fmt=m, color=c, ms=3.2, lw=0.8,
                        mfc=c if f != "all" else "white")
    ax.set_ylim(len(STRATA) - 0.5, -0.5)
    ax.set_yticks(range(len(STRATA)))
    ax.set_xlabel(xlab)
    if zero:
        ax.axvline(0, color="0.5", lw=0.6)
    ax.axhspan(-0.5, 0.5, color="0.93", lw=0, zorder=0)


def dots(ax, labels, series, xlab, logx=False):
    """series: list of (name, colour, marker, filled, values dict key -> (x, lo, hi)); y grows downward."""
    n = len(series)
    off = (np.arange(n) - (n - 1) / 2) * 0.2
    for si, (name, c, m, filled, vals) in enumerate(series):
        for yi, key in enumerate(labels):
            if key not in vals:
                continue
            x, lo, hi = vals[key]
            kw = dict(xerr=[[x - lo], [hi - x]]) if lo is not None else {}
            ax.errorbar(x, yi + off[si], fmt=m, color=c, ms=3.2, lw=0.8, mfc=c if filled else "white", **kw)
    ax.set_ylim(len(labels) - 0.5, -0.5)
    ax.set_yticks(range(len(labels)))
    ax.set_xlabel(xlab)
    if logx:
        ax.set_xscale("log")


def main():
    sdir, outdir = sys.argv[1], sys.argv[2]
    fa, fc, fs = [os.path.join(sdir, f) for f in ("c5a_by_stratum.csv", "c5_corr.csv", "c5_selection.csv")]
    a, c, s = pd.read_csv(fa), pd.read_csv(fc), pd.read_csv(fs)
    pool.need(a, NEED_A, fa)
    pool.need(c, NEED_C, fc)
    pool.need(s, NEED_S, fs)
    pool.complete(a, NEED_A, fa)
    pool.complete(c, NEED_C, fc)
    pool.complete(s, NEED_S, fs)
    style.apply()
    W, H = style.width(), 4.0
    fig = plt.figure(figsize=(W, H))

    def box(x0, x1, y0, y1):   # inches from the bottom left
        return fig.add_axes([x0 / W, y0 / H, (x1 - x0) / W, (y1 - y0) / H])

    # explicit layout in inches (the figure is drawn at the width it is placed at): label room on the left of (a) and (c)
    axes = np.array([[box(1.42, 3.30, 2.74, 3.74), box(3.55, 5.40, 2.74, 3.74)],
                     [box(0.80, 2.80, 0.92, 2.12), box(3.75, 5.42, 0.92, 2.12)]])
    LEG = dict(loc="center left", handletextpad=0.1, handlelength=1.0, columnspacing=0.8, borderaxespad=0, bbox_transform=fig.transFigure)
    # (a), (b)
    ax = axes[0, 0]
    rows_panel(ax, a, "partial_rho_L", "partial_rho_L_lo", "partial_rho_L_hi", "partial Spearman, $L$ with $n\\,$Var")
    ax.set_yticklabels([l for _, l in STRATA])
    ax.set_title("(a) $L$ beyond $n$, $p$, mean degree", loc="left")
    ax.set_xlim(-0.2, 1.0)
    ax = axes[0, 1]
    rows_panel(ax, a, "gain_L_minus_La", "gain_L_minus_La_lo", "gain_L_minus_La_hi", "$R^2$ gain, $L$ minus $L_a$")
    ax.set_yticklabels([])
    ax.set_title("(b) $L$ beyond arithmetic-mean $L_a$", loc="left")
    h = [Line2D([], [], color=c_, marker=m, ls="", ms=3.2, mfc=c_ if f != "all" else "white", label=f if f != "all" else "all pooled")
         for f, c_, m in FAMS]
    h.insert(0, Line2D([], [], ls="", label="(a), (b):"))
    fig.legend(handles=h, ncol=7, bbox_to_anchor=(0.01, 0.45 / H), **LEG)
    # (c)
    ax = axes[1, 0]
    ser = []
    for pk, name, col, m in PREDS:
        v = {k: (r.spearman_abs_bias, r.ci_lo, r.ci_hi) for k, r in
             ((r.subset, r) for r in c[c.predictor == pk].itertuples())}
        ser.append((name, col, m, True, v))
    dots(ax, [k for k, _ in SUBSETS], ser, "Spearman with $|$bias$|$")
    ax.set_yticklabels([l for _, l in SUBSETS])
    ax.axvline(0, color="0.5", lw=0.6)
    ax.set_xlim(-0.3, 0.85)
    ax.set_title("(c) what flags the bias", loc="left")
    hc = [Line2D([], [], ls="", label="(c):")] + [Line2D([], [], color=col, marker=m, ls="", ms=3.2, label=name)
                                                              for _, name, col, m in PREDS]
    fig.legend(handles=hc, ncol=4, bbox_to_anchor=(0.01, 0.28 / H), **LEG)
    # (d)
    ax = axes[1, 1]
    q = s[s.curv == "nonlinear_g"].copy()
    q["key"] = q.fam + ", " + q.design.map({"bern": "Bern.", "cluster": "cluster"})
    keys = list(q.key)
    spec = [("extrapolation CV", "#D55E00", "o", True, "regret_ex"), ("in-distribution CV", "#0072B2", "o", False, "regret_in"),
            ("always pooled", "#009E73", "s", True, "regret_frac"), ("random pick", "0.4", "x", True, "regret_random")]
    ser = [(nm, col, m, fl, {r.key: (getattr(r, v), None, None) for r in q.itertuples()}) for nm, col, m, fl, v in spec]
    dots(ax, keys, ser, "regret (RMSE above best)", logx=True)
    ax.set_yticklabels(keys)
    ax.set_title("(d) choosing a model, non-linear $g$", loc="left", x=-0.32)
    hd = [Line2D([], [], ls="", label="(d) chosen by:")] + [Line2D([], [], color=col, marker=m, ls="", ms=3.2,
                                                                        mfc=col if fl else "white", label=nm)
                                                                  for nm, col, m, fl, _ in spec]
    fig.legend(handles=hd, ncol=5, bbox_to_anchor=(0.01, 0.11 / H), **LEG)
    ax.set_xlim(0.02, 40)
    style.check_min_text(fig)
    os.makedirs(outdir, exist_ok=True)
    style.save(fig, os.path.join(outdir, "fig7_c5.pdf"))
    rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(fa)), "rev-parse", "--short=12", "HEAD"],
                                  text=True).strip()
    cr = {f"{r.subset}/{r.predictor}": [round(r.spearman_abs_bias, 3), round(r.ci_lo, 3), round(r.ci_hi, 3), int(r.cells)]
          for r in c.itertuples()}
    A = {f"{r.stratum}/{r.family}": {"cells": int(r.cells), "partial_rho_L": round(r.partial_rho_L, 3),
                                     "partial_rho_L_ci": [round(r.partial_rho_L_lo, 3), round(r.partial_rho_L_hi, 3)],
                                     "r2_gain_L": round(r.r2_gain_L, 4),
                                     "gain_L_minus_La": [round(r.gain_L_minus_La, 4), round(r.gain_L_minus_La_lo, 4),
                                                         round(r.gain_L_minus_La_hi, 4)]} for r in a.itertuples()}
    S = {f"{r.curv}/{r.fam}/{r.design}": {k: round(float(getattr(r, k)), 4) for k in
                                         ("regret_ex", "regret_in", "regret_random", "regret_frac")} | {"cells": int(r.cells)}
         for r in s.itertuples()}
    meta = {"input": ["c5a_by_stratum.csv", "c5_corr.csv", "c5_selection.csv"], "input_commit": f"experiment-repo main {rev}",
            "script": "figtab/fig7_c5.py",
            "computed_on": {"a_b": "e1_variance, e1c_departure, e3_map, e4_design, e5_inference cell summaries (one row per graph "
                                   "instance x cell; strata and family as in c5a_by_stratum.csv); partial Spearman of L with the "
                                   "empirical n Var given (log n, log p(1-p), log mean degree); cell-bootstrap 95% CI",
                            "c_d": "e5_inference: ER, BA, SBM, n=3000, mean degree 8 and 32, 972 graph-instance x outcome cells, "
                                   "300 replications each; regret in the units of the outcome (GATE error RMSE)"},
            "verification_row_note": "stratum verification_lin0 (grey band): empirical n Var = sigma^2 L by construction there, so a "
                                     "high correlation is an identity, not evidence",
            "panel_a_b": A, "panel_c_spearman_abs_bias": cr, "panel_d_selection": S,
            "regret_definition": "RMSE of the model selected by the score (per replication) minus the RMSE of the best fixed model "
                                 "among reg_frac, reg_poly2, reg_poly3, reg_int, reg_frac_cov, averaged over cells"}
    json.dump(meta, open(os.path.join(outdir, "fig7_c5.json"), "w"), indent=1)
    print("wrote fig7_c5.pdf")


if __name__ == "__main__":
    main()
