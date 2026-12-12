"""Fig. 6 (C4): bias and RMSE of the pooled regression relative to Bernoulli, against the achieved edge-cut fraction.

Input: experiment-repo results/summary/c4_vs_bernoulli.csv (SBM graphs, n = 5000, mean degree 12, 20 blocks, h_in = community
strength, three instances pooled; one row per design configuration x p x form x estimator, with the Bernoulli(p) row
at the same h_in joined as *_B: |bias| ratio, paired dlog RMSE and its SE). Rows used: estimator reg_frac, p = 0.3, forms
quad_b1, sat4, thresh0.5.
Columns 1-3: cluster randomisation by form (circles: k = 2..200 clusters; triangles: noisy partition, k = 20);
colour = h_in. Column 4: randomised saturation (squares: k = 20 filled, k = 100 diamonds; x = spread of the cluster
levels p +- spread), colour = form, median over the four h_in with the range of the four as bar. Rows: |bias| and RMSE
divided by the Bernoulli value at the same h_in and form, on one log scale per row shared by all four columns.
Hollow = estimator defined in fewer than 95% of replications (small k: a cluster arm can have no exposure variation;
the estimate then excludes those replications).
At P = 0.5 (appendix figure fig6b_design_p05, optional third argument) the quadratic form's Bernoulli bias is zero, so a
|bias| ratio whose Bernoulli denominator is below two standard errors is left out (counted in the panel and the sidecar;
none at p = 0.3).
Usage: python fig6_design.py C4_VS_BERNOULLI_CSV OUTDIR [P]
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

NEED = ["h_in", "p", "config", "cfg", "outcome", "estimator", "k_inst", "R", "n_nan", "bias", "bias_se", "rmse",
        "rmse_se", "cut_frac", "n_clusters", "spread_req", "level_sd", "k_req", "frac_defined", "bias_B", "bias_se_B",
        "abs_bias_ratio", "dlog_rmse", "dlog_rmse_se", "share_hi", "share_hi_B", "share_lo"]
HCOL = {0.5: "#56B4E9", 0.7: "#0072B2", 0.9: "#E69F00", 0.97: "#D55E00"}
FORMS = [("quad_b1", "quadratic", "#009E73"), ("sat4", "saturating", "#CC79A7"), ("thresh0.5", "step", "#000000")]
MARK = {"cluster_k": "o", "cluster_noise": "^"}
# column 4: one marker per arm (all arms in one panel against the treated-end share of the design); level SD in the legend
ARMS = {"narrow": (["sat"], "s", 3.0), "uniform": (["sat_satu"], "v", 3.4), "wide": (["sat_satw"], "D", 3.0),
        "cluster": (list(MARK), "o", 2.6)}
XLIM = {0.3: (4e-4, 0.5), 0.5: (0.012, 0.8)}
XTK = {0.3: [0.001, 0.01, 0.1], 0.5: [0.02, 0.1, 0.5]}
LIMS = {0.3: {"bias_ratio": ((0.012, 5.0), [0.02, 0.1, 0.5, 1, 2, 4]),
              "rmse_ratio": ((0.012, 5.0), [0.02, 0.1, 0.5, 1, 2, 4])},
        0.5: {"bias_ratio": ((0.0004, 8.0), [0.001, 0.01, 0.1, 1, 4]),
              "rmse_ratio": ((0.03, 6.0), [0.1, 0.5, 1, 2, 4])}}


def main():
    src, outdir = sys.argv[1], sys.argv[2]
    P = float(sys.argv[3]) if len(sys.argv) > 3 else 0.3
    name = "fig6_design" if P == 0.3 else "fig6b_design_p05"
    d = pd.read_csv(src)
    pool.need(d, NEED, src)
    d = d[(d.estimator == "reg_frac") & (d.p == P) & d.outcome.isin([f for f, _, _ in FORMS])].copy()
    pool.complete(d, NEED, src)
    d["bias_ratio"] = d.abs_bias_ratio
    d["bias_ratio_se"] = np.sqrt((d.bias_se / d.bias_B.abs()) ** 2 + (d.bias.abs() * d.bias_se_B / d.bias_B ** 2) ** 2)
    d["rmse_ratio"] = np.exp(d.dlog_rmse)
    d["rmse_ratio_se"] = d.rmse_ratio * d.dlog_rmse_se
    d["full"] = d.frac_defined >= 0.95
    d["den_ok"] = d.bias_B.abs() >= 2 * d.bias_se_B
    cl = d[d.config.isin(MARK)]
    SATC = ["sat", "sat_satu", "sat_satw"]
    sat = d[d.config.isin(SATC)]
    style.apply()
    fig, axes = plt.subplots(2, 4, figsize=(style.width(), 4.1), sharex="col", sharey="row",
                             gridspec_kw={"width_ratios": [1, 1, 1, 1.05]})
    for i, (col, yl) in enumerate([("bias_ratio", "|bias| / Bernoulli"), ("rmse_ratio", "RMSE / Bernoulli")]):
        for j, (oc, lab, fc) in enumerate(FORMS):
            ax = axes[i, j]
            q = cl[cl.outcome == oc]
            for h, c in HCOL.items():
                for cfg, mk in MARK.items():
                    z = q[(q.h_in == h) & (q.config == cfg)]
                    for full in (True, False):
                        w = z[(z.full == full) & z.den_ok] if col == "bias_ratio" else z[z.full == full]
                        ax.errorbar(w.cut_frac, w[col], yerr=w[col + "_se"], fmt=mk, color=c,
                                    mfc=c if full else "white", ms=3.4, lw=0.8)
            if col == "bias_ratio" and not q.den_ok.all():
                ax.text(0.5, 0.04, f"{int((~q.den_ok).sum())} of {len(q)} cells\nomitted: Bernoulli\nbias under 2 SE", ha="center",
                        va="bottom", transform=ax.transAxes, fontsize=style.BASE_PT,
                        bbox=dict(fc="white", ec="none", pad=1.5, alpha=0.9))
            ax.set_xlim(0.0, 1.03)
            ax.set_xticks([0, 0.25, 0.5, 0.75, 1])
            ax.set_xticklabels(["0", "0.25", "0.5", "0.75", "1"])
            if i == 0:
                ax.set_title(lab)
            if i == 1:
                ax.set_xlabel("edge-cut fraction")
        ax = axes[i, 3]
        for oc, lab, fc in FORMS:
            for arm, (cfgs, mk, ms) in ARMS.items():
                z = d[(d.outcome == oc) & d.config.isin(cfgs)]
                if col == "bias_ratio":
                    z = z[z.den_ok]
                for full in (True, False):
                    w = z[z.full == full]
                    ax.plot(w.share_hi, w[col], mk, color=fc, mfc=fc if full else "white", ms=ms, mew=0.6, alpha=0.85, zorder=3)
        ax.plot([d.share_hi_B.median()], [1.0], marker="x", color="0.3", ms=4, ls="none", mew=0.9, zorder=4)
        ax.set_xscale("log")
        ax.set_xlim(*XLIM[P])
        ax.set_xticks(XTK[P])
        ax.set_xticklabels([f"{t:g}" for t in XTK[P]])
        ax.xaxis.set_minor_locator(plt.NullLocator())
        if i == 0:
            ax.set_title("corner mass, all designs")
        if i == 1:
            ax.set_xlabel("share exposed $>0.8$")
    for i, (col, yl) in enumerate([("bias_ratio", "|bias| / Bernoulli"), ("rmse_ratio", "RMSE / Bernoulli")]):
        axes[i, 0].set_ylabel(yl)
        for j in range(4):
            axes[i, j].axhline(1, color="0.4", lw=0.7, ls=":")
        axes[i, 0].set_yscale("log")
        lim, tk = LIMS[P][col]
        axes[i, 0].set_ylim(*lim)
        axes[i, 0].set_yticks(tk)
        axes[i, 0].set_yticklabels([f"{t:g}" for t in tk])
        axes[i, 0].yaxis.set_minor_locator(plt.NullLocator())
    h = [Line2D([], [], color=c, marker="o", ls="", ms=3.4, label=f"$h={k:g}$") for k, c in HCOL.items()]
    h += [Line2D([], [], color="0.3", marker=m, ls="", ms=3.4, label=l) for l, m in
          [("cluster", "o"), ("noisy partition", "^")]]
    h2 = [Line2D([], [], color=fc, marker="s", ls="", ms=3.4, label=lab) for _, lab, fc in FORMS]
    h2 += [Line2D([], [], color="0.3", marker="x", ls="", ms=4, mew=0.9, label="Bernoulli")]
    h2 += [Line2D([], [], color="0.3", marker=m, ls="", ms=3.4, label=l) for l, m in
           [("narrow (SD 0.1--0.3)", "s"), ("uniform (0.115)", "v"), ("wide (0.346)", "D"),
            ("cluster", "o")]]
    fig.subplots_adjust(left=0.115, right=0.985, top=0.93, bottom=0.33, wspace=0.08, hspace=0.12)
    l1 = fig.legend(handles=h, loc="lower left", bbox_to_anchor=(0.0, -0.01), ncol=2, columnspacing=0.8,
                    handletextpad=0.2, title="columns 1--3: colour = $h$", title_fontsize=style.BASE_PT,
                    alignment="left")
    fig.legend(handles=h2, loc="lower right", bbox_to_anchor=(1.0, -0.01), ncol=2, columnspacing=0.8,
               handletextpad=0.2, title="column 4: colour = form, marker = arm", title_fontsize=style.BASE_PT, alignment="left")
    fig.add_artist(l1)
    style.check_min_text(fig)
    os.makedirs(outdir, exist_ok=True)
    style.save(fig, os.path.join(outdir, name + ".pdf"))
    rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12",
                                   "HEAD"], text=True).strip()
    vsb = {}
    for oc, _, _ in FORMS:
        x = d[d.outcome == oc]
        sets = {"cluster_cut_below_0.35_defined": x[(x.config == "cluster_k") & x.full & (x.cut_frac < 0.35)],
                "cluster_cut_above_0.8": x[(x.config == "cluster_k") & (x.cut_frac > 0.8)],
                "saturation_narrow_p_pm_0.1_to_0.3": x[x.config == "sat"],
                "saturation_uniform_levels_satu": x[x.config == "sat_satu"],
                "saturation_two_point_0.1_0.9_satw": x[x.config == "sat_satw"]}
        vsb[oc] = {k: {"n": int(len(v)), "abs_bias_over_bernoulli": [round(float(v.bias_ratio.min()), 2),
                                                                      round(float(v.bias_ratio.max()), 2)],
                       "rmse_over_bernoulli": [round(float(v.rmse_ratio.min()), 2), round(float(v.rmse_ratio.max()), 2)],
                       "rmse_cells_below_1_by_2se": int((v.dlog_rmse < -2 * v.dlog_rmse_se).sum()),
                       "rmse_cells_above_1_by_2se": int((v.dlog_rmse > 2 * v.dlog_rmse_se).sum())}
                   for k, v in sets.items()}
    wide = {}
    for cfg in ("sat_satu", "sat_satw"):
        for oc, _, _ in FORMS:
            for k in (20, 100):
                v = d[(d.config == cfg) & (d.outcome == oc) & (d.k_req == k)]
                wide[f"{cfg}/{oc}/k={k}"] = {
                    "cells_h_in": int(len(v)), "level_sd": round(float(v.level_sd.mean()), 3),
                    "abs_bias_over_bernoulli_median_over_h": round(float(v.bias_ratio.median()), 2),
                    "abs_bias_over_bernoulli_range_over_h": [round(float(v.bias_ratio.min()), 2), round(float(v.bias_ratio.max()), 2)],
                    "rmse_over_bernoulli_median_over_h": round(float(v.rmse_ratio.median()), 2),
                    "rmse_over_bernoulli_range_over_h": [round(float(v.rmse_ratio.min()), 2), round(float(v.rmse_ratio.max()), 2)]}
    from scipy.stats import spearmanr
    dec = d[d.full & (d.bias_B.abs() >= 3 * d.bias_se_B)]

    def rho(x):
        return round(float(spearmanr(x.share_hi, x.abs_bias_ratio)[0]), 3) if len(x) > 2 else None

    corner = {"x": "share_hi: share of units whose realised exposure (fraction of treated neighbours) is above 0.8, mean over "
                   "replications (outcome-free), of the design cell",
              "bernoulli_share_hi_median": round(float(d.share_hi_B.median()), 4),
              "share_hi_range_by_arm": {a: [round(float(d[d.config.isin(c)].share_hi.min()), 4),
                                            round(float(d[d.config.isin(c)].share_hi.max()), 4)]
                                        for a, (c, _, _) in ARMS.items()},
              "spearman_abs_bias_ratio_vs_share_hi_defined_cells_bernoulli_bias_beyond_3se": {
                  "n_quad_b1_plus_sat4": int(len(dec[dec.outcome.isin(["quad_b1", "sat4"])])),
                  "quad_b1_plus_sat4": rho(dec[dec.outcome.isin(["quad_b1", "sat4"])]),
                  "quad_b1_plus_sat4_by_arm": {a: rho(dec[dec.outcome.isin(["quad_b1", "sat4"]) & dec.config.isin(c)])
                                               for a, (c, _, _) in ARMS.items()},
                  **{oc: {"n": int(len(dec[dec.outcome == oc])), "all_arms": rho(dec[dec.outcome == oc]),
                          **{a: rho(dec[(dec.outcome == oc) & dec.config.isin(c)]) for a, (c, _, _) in ARMS.items()}}
                     for oc, _, _ in FORMS}},
              "cells_by_arm_and_form": {a: int(len(d[d.config.isin(c) & (d.outcome == FORMS[0][0])])) for a, (c, _, _) in ARMS.items()},
              "note": "association over design cells that share 3 graph instances; the share also rises with h and with the "
                      "edge-cut, so it is not shown to be the cause; cells with frac_defined < 0.95 are hollow in the panel and "
                      "left out of the Spearman figures"}
    meta = {"corner_share_panel_column_4": corner, "wide_spread_saturation_by_form_and_k": wide, "vs_bernoulli_same_h_in_and_form": vsb, "input": os.path.basename(src),
            "input_commit": f"experiment-repo main {rev}", "script": "figtab/fig6_design.py", "bernoulli_bias_below_2se_cells": int((~d.den_ok).sum()),
            "bernoulli_bias_below_2se_by_form": {oc: int((~d[d.outcome == oc].den_ok).sum()) for oc, _, _ in FORMS},
            "estimator": "reg_frac (pooled OLS, fraction feature)", "p": P,
            "graph": "SBM, n = 5000, mean degree 12, 20 blocks", "h_in": sorted(HCOL), "instances_per_point": int(d.k_inst.max()),
            "R_min_max": [int(d.R.min()), int(d.R.max())], "points": int(len(d)),
            "hollow_points_frac_defined_below_0.95": int((~d.full).sum()),
            "min_frac_defined": round(float(d.frac_defined.min()), 3),
            "cut_frac_range": [round(float(d.cut_frac.min()), 3), round(float(d.cut_frac.max()), 3)],
            "n_clusters": sorted(d.n_clusters.unique().tolist()),
            "saturation_arms": {"sat": "two-point levels p +- spread, spread 0.1, 0.2, 0.3 (level SD = spread)",
                                "sat_satu": "levels uniform on [0.1, 2p - 0.1], level SD 0.115",
                                "sat_satw": "two-point levels 0.1 / 0.9, level SD 0.346"},
            "saturation_level_sd": sorted(round(float(v), 3) for v in sat.level_sd.unique()),
            "saturation_cells_counted": {c: int((d.config == c).sum()) for c in SATC},
            "saturation_k": sorted(sat.k_req.unique().tolist()),
            "note": "ratios are to the Bernoulli(p) row at the same h_in and form; |bias| ratio SE by the delta method "
                    "from bias_se and bias_se_B; RMSE ratio = exp(paired dlog RMSE); the sign of bias is negative for "
                    "these forms at p = 0.3 (est - GATE)",
            "scope": "the narrow arm (levels p +- spread, spread <= 0.3) keeps exposures away from the all-treated "
                     "corner; the wide arms (satu, satw: SBM cells as the other columns, h_in x 4, k = 20, 100, three "
                     "instances) do not"}
    json.dump(meta, open(os.path.join(outdir, name + ".json"), "w"), indent=1)
    print("wrote", name + ".pdf")


if __name__ == "__main__":
    main()
