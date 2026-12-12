"""Table 4 (C4, appendix): the saturation arms: share of the MSE that is bias, and the variance-law check against the leverage.

Input: experiment-repo results/summary/c4_pooled.csv (SBM n = 5000, mean degree 12, 20 blocks, three instances pooled per row,
estimator reg_frac, designs sat / sat_satu / sat_satw at k = 20 and 100 clusters, p = 0.3 and 0.5; one row per h_in = 0.5, 0.7, 0.9, 0.97).
bias^2 share = `bias_sq_share` (share of the MSE from the squared bias) of the three non-linear forms with a heterogeneous baseline
(alpha_sd = 1: quad_b1, sat4, thresh0.5), median over the four h_in (the narrow arm: over the four h_in and the three spreads 0.1, 0.2, 0.3). r_L and r_Lclosed = empirical SD of the estimate over the SD the
law gives, sigma_eff sqrt(L/n), with L the leverage of the realised design (`r_L`) and with the closed form of the saturation leverage at the
level SD and the harmonic mean degree (`r_Lclosed`, equal-degree approximation, `theory.L_sat`); both on the alpha_sd = 0 linear-truth rows (lin0),
where the law is a prediction of the SD (iid noise, no bias), median and range over the four h_in. The narrow arm has no alpha_sd = 0 cells.
The realised-leverage match is a verification; the closed-form mismatch is the result.
Writes tables/table4_saturation.tex, table4_cells.csv, table4_saturation.json.
The |bias| ratio columns (median over the same cells, and for the narrow arm over the three spreads) come from c4_vs_bernoulli.csv
(`abs_bias_ratio`, design |bias| over the Bernoulli |bias| at the same h_in and form); cells whose Bernoulli bias is not beyond 3 SE of zero
(the quadratic form at p = 0.5) are left out and the entry is "--".
Usage: python table4_saturation.py C4_POOLED_CSV C4_VS_BERNOULLI_CSV OUTDIR
"""
import json
import os
import subprocess
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pool

NEED = ["h_in", "p", "config", "k_req", "outcome", "estimator", "alpha_sd", "level_sd", "spread_req", "R", "k_inst", "frac_defined", "bias_sq_share",
        "r_L", "r_Lclosed", "L_mean", "L_sat_closed"]
ARMS = [("sat", "narrow (SD 0.1--0.3)", "narrow"), ("sat_satu", "uniform (SD 0.115)", "uniform"),
        ("sat_satw", "wide, 0.1/0.9 (SD 0.346)", "wide")]
FORMS = [("quad_b1", "quadratic"), ("sat4", "saturating"), ("thresh0.5", "step")]


def rng(x):
    return f"{x.median():.2f} ({x.min():.2f}--{x.max():.2f})"


def rows(d, v):
    out = []
    for cfg, lab, short in ARMS:
        for p in (0.3, 0.5):
            for k in (20, 100):
                r = dict(arm=short, config=cfg, p=p, k=k)
                for oc, _ in FORMS:
                    x = d[(d.config == cfg) & (d.p == p) & (d.k_req == k) & (d.outcome == oc) & (d.alpha_sd == 1)]
                    r[oc + "_n"] = len(x)
                    r[oc + "_bsq_median"] = float(x.bias_sq_share.median())
                    r[oc + "_bsq_min"], r[oc + "_bsq_max"] = float(x.bias_sq_share.min()), float(x.bias_sq_share.max())
                for oc in ("quad_b1", "sat4"):
                    x = v[(v.config == cfg) & (v.p == p) & (v.k_req == k) & (v.outcome == oc)]
                    x = x[x.bias_B.abs() >= 3 * x.bias_se_B]
                    r[oc + "_ratio_n"] = len(x)
                    r[oc + "_ratio_median"] = float(x.abs_bias_ratio.median()) if len(x) else np.nan
                    r[oc + "_ratio_min"] = float(x.abs_bias_ratio.min()) if len(x) else np.nan
                    r[oc + "_ratio_max"] = float(x.abs_bias_ratio.max()) if len(x) else np.nan
                z = d[(d.config == cfg) & (d.p == p) & (d.k_req == k) & (d.outcome == "lin0") & (d.alpha_sd == 0)]
                r["lin0_n"] = len(z)
                for c in ("r_L", "r_Lclosed"):
                    r[c + "_median"] = float(z[c].median()) if len(z) else np.nan
                    r[c + "_min"] = float(z[c].min()) if len(z) else np.nan
                    r[c + "_max"] = float(z[c].max()) if len(z) else np.nan
                r["level_sd"] = float(d[(d.config == cfg) & (d.p == p) & (d.k_req == k)].level_sd.mean())
                out.append(r)
    return pd.DataFrame(out)


def tabular(t):
    L = [r"\begin{tabular}{lrrrrrrrcc}", r"\toprule",
         r" & & & \multicolumn{2}{c}{$|$bias$|$ / Bernoulli} & \multicolumn{3}{c}{bias$^2$ share of MSE} & \multicolumn{2}{c}{SD / law SD (linear truth)} \\",
         r"\cmidrule(lr){4-5} \cmidrule(lr){6-8} \cmidrule(lr){9-10}",
         r"Arm (levels) & $p$ & $k$ & quad. & sat. & quad. & sat. & step & realised $L$ & closed-form $L$ \\", r"\midrule"]
    labs = {s: l for _, l, s in ARMS}
    for i, (_, r) in enumerate(t.iterrows()):
        if i and r.arm != t.iloc[i - 1].arm:
            L.append(r"\midrule")
        first = r.p == 0.3 and r.k == 20
        cells = [labs[r.arm] if first else "", f"{r.p:g}", f"{r.k:d}"]
        cells += [f"{r[oc + '_ratio_median']:.2f}" if r[oc + "_ratio_n"] else "--" for oc in ("quad_b1", "sat4")]
        cells += [f"{r[oc + '_bsq_median']:.2f}" for oc, _ in FORMS]
        if r.lin0_n:
            cells += [f"{r.r_L_median:.2f} ({r.r_L_min:.2f}--{r.r_L_max:.2f})",
                      f"{r.r_Lclosed_median:.2f} ({r.r_Lclosed_min:.2f}--{r.r_Lclosed_max:.2f})"]
        else:
            cells += ["n/a", "n/a"]
        L.append(" & ".join(cells) + r" \\")
    L += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(L) + "\n"


def main():
    src, vsrc, outdir = sys.argv[1:4]
    d = pd.read_csv(src)
    v = pd.read_csv(vsrc)
    pool.need(v, ["config", "p", "k_req", "outcome", "estimator", "bias_B", "bias_se_B", "abs_bias_ratio", "frac_defined"], vsrc)
    v = v[(v.estimator == "reg_frac") & v.config.isin([c for c, _, _ in ARMS]) & v.outcome.isin(["quad_b1", "sat4"])]
    pool.complete(v, ["bias_B", "bias_se_B", "abs_bias_ratio"], vsrc)
    pool.need(d, NEED, src)
    d = d[(d.estimator == "reg_frac") & d.config.isin([c for c, _, _ in ARMS])].copy()
    if d.duplicated(["config", "h_in", "p", "k_req", "outcome", "spread_req"]).any():
        raise SystemExit(f"{src}: duplicate cells")
    use = d[d.outcome.isin([oc for oc, _ in FORMS] + ["lin0"])]
    pool.complete(use[use.outcome == "lin0"], ["r_L", "r_Lclosed"], src)
    pool.complete(use, ["bias_sq_share"], src)
    t = rows(d, v)
    want = t.config.map({"sat": 12, "sat_satu": 4, "sat_satw": 4}).values
    if any((t[oc + "_n"].values != want).any() for oc, _ in FORMS):
        raise SystemExit("a table row does not have 4 h_in (narrow arm: 4 h_in x 3 spreads)")
    os.makedirs(outdir, exist_ok=True)
    open(os.path.join(outdir, "table4_saturation.tex"), "w").write(tabular(t))
    t.to_csv(os.path.join(outdir, "table4_cells.csv"), index=False)
    rev = subprocess.check_output(["git", "-C", os.path.dirname(os.path.abspath(src)), "rev-parse", "--short=12", "HEAD"], text=True).strip()
    lin = d[d.outcome == "lin0"]
    ok = t[t.lin0_n > 0]
    meta = {"input": os.path.basename(src), "input_commit": f"experiment-repo main {rev}", "script": "figtab/table4_saturation.py",
            "estimator": "reg_frac (pooled OLS, fraction feature)", "graph": "SBM, n = 5000, mean degree 12, 20 blocks",
            "h_in": sorted(d.h_in.unique().tolist()), "instances_per_row": int(d.k_inst.max()), "R_min_max": [int(d.R.min()), int(d.R.max())],
            "rows": int(len(t)), "bias_share_forms": [oc for oc, _ in FORMS], "cells_per_table_row": "4 h_in (narrow arm: 4 h_in x 3 spreads = 12)",
            "leverage_check_outcome": "lin0 (alpha_sd = 0, iid noise, linear truth): the law is a prediction of the SD",
            "leverage_check_cells": int(len(lin)), "narrow_arm_leverage_cells": 0,
            "r_L_realised_range_over_rows": [round(float(lin.r_L.min()), 2), round(float(lin.r_L.max()), 2)],
            "r_L_realised_medians_range": [round(float(ok.r_L_median.min()), 2), round(float(ok.r_L_median.max()), 2)],
            "r_Lclosed_range_over_cells": [round(float(lin.r_Lclosed.min()), 2), round(float(lin.r_Lclosed.max()), 2)],
            "r_Lclosed_medians_range": [round(float(ok.r_Lclosed_median.min()), 2), round(float(ok.r_Lclosed_median.max()), 2)],
            "r_Lclosed_by_arm_and_k": {f"{a}/k={k}/p={p:g}": [round(float(x.r_Lclosed_median), 2)]
                                       for a, k, p, x in ((r.arm, r.k, r.p, r) for _, r in ok.iterrows())},
            "bias_share_range_over_rows_by_form": {oc: [round(float(t[oc + "_bsq_median"].min()), 2), round(float(t[oc + "_bsq_median"].max()), 2)]
                                                   for oc, _ in FORMS},
            "bias_share_range_over_cells_by_form": {oc: [round(float(d[(d.outcome == oc) & (d.alpha_sd == 1)].bias_sq_share.min()), 2),
                                                         round(float(d[(d.outcome == oc) & (d.alpha_sd == 1)].bias_sq_share.max()), 2)]
                                                    for oc, _ in FORMS},
            "reading": "bias^2 share: median over the four h_in; realised-L column is a verification (the law holds with the leverage of "
                       "the realised design); the closed-form column is the result: the equal-degree closed form of the saturation leverage "
                       "does not match the SD at k = 100 or for the wide arm"}
    json.dump(meta, open(os.path.join(outdir, "table4_saturation.json"), "w"), indent=1)
    print("wrote table4_saturation.tex")


if __name__ == "__main__":
    main()
