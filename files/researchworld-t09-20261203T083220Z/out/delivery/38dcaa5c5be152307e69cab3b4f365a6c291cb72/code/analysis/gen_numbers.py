"""Turn results/summary.json into LaTeX macros (paper/numbers.tex) and the hypothesis table (paper/tables/tab_hyp.tex).

Every number quoted in the paper text is a macro defined here from a key of summary.json (written by the other analysis
scripts); a missing key stops the build of the numbers instead of leaving a stale value.
"""
import json
import os
import numpy as np
from .common import SUMMARY, TABS, ROOT

S = json.load(open(SUMMARY))
M = {}


def f(x, d=2):
    return f"{x:.{d}f}"


def pct(x, d=0):
    return f"{100 * x:.{d}f}"


def mac(name, val):
    assert name not in M, name
    M[name] = str(val).replace("%", "\\%")


f1, f2, f3, f4, f5, f6, f7, t1, fa = (S[k] for k in ("fig1", "fig2", "fig3", "fig4", "fig5", "fig6", "fig7", "tab1", "figA"))

# --- Fig 1 / H1 ----------------------------------------------------------------------------------------
sl = f1["slope_rmse_vs_n"]
mac("nSlopeN", f(sl["est"], 2)); mac("nSlopeLo", f(sl["lo"], 2)); mac("nSlopeHi", f(sl["hi"], 2))
mac("nTheoryMed", pct(f1["theory_vs_mc_rmse"]["median_abs_rel_err"], 1)); mac("nTheoryMax", pct(f1["theory_vs_mc_rmse"]["max_abs_rel_err"], 0)); mac("nTheoryPooledMax", pct(f1["theory_vs_mc_pooled_max_abs_rel_err"], 0))
mac("nTheoryCells", f1["theory_vs_mc_rmse"]["cells"])
mac("nSimpleErr", pct(f1["simple_formula_rel_err_mean"], 0))
mac("nSlopeDeg", f(f1["slope_rmse_vs_log1pdH"], 2))
mac("nOlsDegEighty", f(f1["ols_rho_rmse_by_deg"]["80"] / 2, 2))
mac("nHajDegTen", f(f1["haj_q75_rmse_by_deg"]["10"], 2)); mac("nHajDegForty", f(f1["haj_q75_rmse_by_deg"]["40"], 2))
mac("nHajFailForty", pct(f1["haj_q75_fail_rate_deg"]["40"], 0))
mac("nHajOverOls", f(f1["haj_q75_rmse_by_deg"]["10"] / f1["ols_rho_rmse_by_deg"]["10"], 1))
mac("nOlsNFourK", f(f1["ols_rho_rmse_by_n"]["4000"] / 2, 2))
# total number of simulated tasks (world x design x mechanism) and Monte-Carlo assignments
import glob
tasks, assigns = set(), 0
for fn in glob.glob(os.path.join(ROOT, "results", "e*_s*of*.jsonl")):
    seen = set()
    for l in open(fn):
        r = json.loads(l)
        if r["task"] not in seen:
            seen.add(r["task"]); tasks.add(r["task"]); assigns += r["n_rep"]
mac("nWorldsTotal", f"{len(tasks):,}".replace(",", "{,}")); mac("nAssignTotal", f"{assigns:,}".replace(",", "{,}"))
# --- Fig 2 / H2 ----------------------------------------------------------------------------------------
cl2 = [c for c in f2["cells"] if "H2_pass" in c]
mac("nDriftMax", pct(max(c["drift_frac"] for c in cl2), 1)); mac("nFloorErrMax", pct(max(c["rel_err_vs_floor"] for c in cl2), 1))
mac("nHTwoPass", sum(c["H2_pass"] for c in cl2)); mac("nHTwoN", len(cl2))
ns = [c["n_star"] for c in f2["cells"]]
mac("nNstarMin", f"{int(round(min(ns), -1)):,}".replace(",", "{,}")); mac("nNstarMax", f"{int(round(max(ns), -2)):,}".replace(",", "{,}"))
# --- Table 1 --------------------------------------------------------------------------------------------
mac("nMapCells", t1["cells"])
mac("nWinsRho", t1["wins"]["ols_rho"]); mac("nWinsOthers", t1["cells"] - t1["wins"]["ols_rho"])
q = t1["ols_rho_cell_rrmse_quantiles"]
mac("nRhoMin", f(q["0.0"])); mac("nRhoMax", f(q["1.0"])); mac("nRhoMed", f(q["0.5"]))
mac("nDmMed", f(t1["dm_cell_rrmse_quantiles"]["0.5"]))
mac("nBeatsHaj", pct(t1["frac_beats_haj"]["ols_rho"], 0))
mac("nSigmHalf", f(t1["p0.5|sigm"]["median"]["ols_rho"])); mac("nSigmHalfHaj", f(t1["p0.5|sigm"]["median"]["haj_q75"]))
w = {(c["graph"], c["mech"], c["p"]): c["rrmse"] for c in t1["ols_rho_worst_cells"]}
mac("nCountEgo", f(w[("egofb", "count", 0.5)]))
# --- e9 (post hoc) --------------------------------------------------------------------------------------
e9 = fa["e9"]
mac("nQuadBiasConvex", f(e9["pow2|0.2|ols_quad|0.5"]["abs_rbias"])); mac("nQuadBiasLinear", f(e9["lim1|0.2|ols_quad|0.5"]["abs_rbias"]))
mac("nQuadBiasZero", f(e9["lim1|0.2|ols_quad|0.0"]["abs_rbias"])); mac("nQuadBiasQuarter", f(e9["lim1|0.2|ols_quad|0.25"]["abs_rbias"]))
mac("nQuadBiasOne", f(e9["lim1|0.2|ols_quad|1.0"]["abs_rbias"]))
# --- Fig 3 / H3, H4 -------------------------------------------------------------------------------------
ab = f3["abs_rbias_by_p"]
mac("nPowTwoFiveP", f(ab["pow2"]["0.05"])); mac("nPowTwoHalf", f(ab["pow2"]["0.5"], 3))
mac("nBestHalfRmse", f(t1["p0.5|synergy"]["median"]["ols_rho"]))
mac("nHFourCells", f3["H4_cells_with_bernoulli_floor>=0.05"]); mac("nHFourFrac", pct(f3["H4_frac_cells_best_res_ratio<=0.5"], 0))
mac("nHFourMed", f(f3["H4_median_best_ratio"])); mac("nHFourRmse", pct(f3["H4_rrmse_cluster_lt_bernoulli_frac"], 0))
mac("nClusterWithin", pct(f3["cluster_within_edge_frac_by_res"]["64.0"], 0))
mac("nClusRho", f(f3["cluster_res16_p0.2_rrmse"]["ols_rho"])); mac("nClusHaj", f(f3["cluster_res16_p0.2_rrmse"]["haj_q75"]))
mac("nFigSevenRatio", f(f7["obs_over_pred_floor_median"], 2))
# --- Fig 4 / H5 -----------------------------------------------------------------------------------------
mac("nHFiveFrac", pct(f4["H5_frac_gbm_ge_ols_rho"], 0)); mac("nHFiveCells", f4["H5_cells"]); mac("nHFiveRatio", f(f4["H5_median_ratio_gbm_over_ols_rho"], 1))
mac("nHFiveLassoFrac", pct(f4["H5_frac_lasso_ge_ols_rho"], 0)); mac("nHFiveLassoRatio", f(f4["H5_median_ratio_lasso_over_ols_rho"], 1))
mac("nLimGbm", f(f4["lim1_rrmse"]["gbm"])); mac("nLimOls", f(f4["lim1_rrmse"]["ols_rho"]))
ns_ = f4["n_scaling_rrmse"]
mac("nGbmTwoK", f(ns_["gbm"]["2000"])); mac("nGbmThirtyK", f(ns_["gbm"]["32000"]))
mac("nLassoTwoK", f(ns_["lasso"]["2000"])); mac("nLassoThirtyK", f(ns_["lasso"]["32000"]))
mac("nOlsLearn", f(ns_["ols_rho"]["32000"]))
mac("nGbmBias", f(f4["n32000_abs_rbias_rsd"]["gbm"]["abs_bias"])); mac("nGbmSd", f(f4["n32000_abs_rbias_rsd"]["gbm"]["sd"]))
# --- Fig 5 / H6, H7 -------------------------------------------------------------------------------------
dr = f5["noisy_graph_rbias_drop"]["lim1|ols_rho"]; ad = f5["noisy_graph_rbias_add"]["lim1|ols_rho"]
mac("nDropObsTen", f(dr["0.1"], 3)); mac("nDropObsFifty", f(dr["0.5"], 2)); mac("nAddObs", f(ad["1.0"], 3))
mac("nHSevenFrac", pct(f5["H7_frac_cover_lt_0.90_when_z_gt_1"], 0)); mac("nHSevenN", f"{f5['H7_cells_z_gt_1']:,}".replace(",", "{,}"))
mac("nHSevenMedHigh", f(f5["H7_median_cover_z_gt_1"])); mac("nHSevenMedLow", f(f5["H7_median_cover_z_le_0.25"]))
mac("nHSevenLowBad", pct(f5["H7_frac_cover_lt_0.90_when_z_le_1"], 0))
bg = f5["e7_lim1_by_graph"]
mac("nEgoSdSe", f(bg["egofb|ols_rho|0.0"]["sd_over_se"], 1)); mac("nEgoCover", f(bg["egofb|ols_rho|0.0"]["cover"]))
mac("nErCover", f(bg["er|ols_rho|0.0"]["cover"])); mac("nSbmCover", f(bg["sbm|ols_rho|0.0"]["cover"]))
mac("nEgoRichCover", f(bg["egofb|ols_rich|0.0"]["cover"]))
mac("nCorrSdSeEr", f(bg["er|ols_rho|0.8"]["sd_over_se"], 2)); mac("nCorrSdSeSbm", f(bg["sbm|ols_rho|0.8"]["sd_over_se"], 2))
mac("nCorrHcSbm", f(bg["sbm|ols_rho|0.8"]["cover"])); mac("nCorrCrSbm", f(bg["sbm|ols_rho|0.8"]["cover_cr"]))
mac("nCorrCrEgo", f(bg["egofb|ols_rho|0.8"]["cover_cr"])); mac("nCorrHcEgo", f(bg["egofb|ols_rho|0.8"]["cover"]))
# --- Fig 6 ----------------------------------------------------------------------------------------------
mac("nPredCells", f"{f6['cells']:,}".replace(",", "{,}")); mac("nPredWithin", pct(f6["frac_within_10pct"], 0)); mac("nPredWithinQuarter", pct(f6["frac_within_25pct"], 0))
mac("nPredSpearman", f(f6["spearman"], 3)); mac("nSeOnly", pct(f6["se_only_frac_underestimates_by_gt_2x"], 0)); mac("nSeOnlyWithin", pct(f6["se_only_frac_within_25pct"], 0))

# optional experiment keys (written once the experiment is analysed)
if "e11" in S:
    e = S["e11"]
    for k, v in e.items():
        mac("nE" + k, v)

with open(os.path.join(ROOT, "paper", "numbers.tex"), "w") as fh:
    fh.write("% generated by code/analysis/gen_numbers.py from results/summary.json; do not edit\n")
    for k, v in M.items():
        fh.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")

# --- hypothesis table ----------------------------------------------------------------------------------
ok = lambda b: "supported" if b else "not supported"
rows = [
    ("H1", "well-specified: slope $-\\tfrac12$ in $n$; formula", "slope $\\in[-0.55,-0.45]$; RMSE within 10\\%",
     f"slope {f(sl['est'], 2)}; dev.\\ $\\le${pct(f1['theory_vs_mc_pooled_max_abs_rel_err'], 0)}\\% pooled, $\\le${pct(f1['theory_vs_mc_rmse']['max_abs_rel_err'], 0)}\\% per cell",
     ok(-0.55 <= sl["est"] <= -0.45 and f1["theory_vs_mc_pooled_max_abs_rel_err"] <= 0.10) + ("; per-cell maximum above 10\\%" if f1["theory_vs_mc_rmse"]["max_abs_rel_err"] > 0.10 else "")),
    ("H2", "bias is a floor independent of $n$", "drift $<20\\%$ and within 15\\% of floor",
     f"drift $\\le${pct(max(c['drift_frac'] for c in cl2), 0)}\\%, dev.\\ $\\le${pct(max(c['rel_err_vs_floor'] for c in cl2), 0)}\\%", f"{sum(c['H2_pass'] for c in cl2)}/{len(cl2)} mechanisms"),
    ("H3", "floor depends on $p$ and degree", "descriptive", f"convex floor {f(ab['pow2']['0.05'])}$\\to${f(ab['pow2']['0.5'], 3)} ($p$: .05$\\to$.5)", ok(ab["pow2"]["0.5"] < 0.02 and ab["pow2"]["0.05"] > 0.2)),
    ("H4", "cluster design cuts the floor", "$\\le50\\%$ of Bernoulli floor", f"{pct(f3['H4_frac_cells_best_res_ratio<=0.5'], 0)}\\% of {f3['H4_cells_with_bernoulli_floor>=0.05']} cells; median ratio {f(f3['H4_median_best_ratio'])}",
     ok(f3["H4_median_best_ratio"] <= 0.5)),
    ("H5", "boosting does not beat OLS under non-linearity", "RMSE $\\ge$ OLS in $\\ge\\tfrac23$ of cells", f"{pct(f4['H5_frac_gbm_ge_ols_rho'], 0)}\\% of {f4['H5_cells']} cells", ok(f4["H5_frac_gbm_ge_ols_rho"] >= 2 / 3)),
    ("H6", "dropped edges attenuate; spurious edges do not (linear)", "descriptive", f"bias {f(dr['0.1'], 3)} at 10\\%, {f(dr['0.5'], 2)} at 50\\% dropped", ok(abs(dr["0.5"] + 0.25) < 0.05 and abs(ad["1.0"]) < 0.02)),
    ("H7", "sandwich intervals under-cover when bias matters", "coverage $<90\\%$ if $|\\mathrm{bias}|/\\mathrm{SE}>1$", f"{pct(f5['H7_frac_cover_lt_0.90_when_z_gt_1'], 0)}\\% of {f5['H7_cells_z_gt_1']:,} cells".replace(",", "{,}"),
     ok(f5["H7_frac_cover_lt_0.90_when_z_gt_1"] >= 0.9) + "; also under-covers without bias on hub graphs"),
]
L = [" & ".join(r) + " \\\\" for r in rows]
open(os.path.join(TABS, "tab_hyp.tex"), "w").write(
    "\\begin{tabular}{@{}llp{0.2\\linewidth}p{0.2\\linewidth}p{0.17\\linewidth}@{}}\n\\toprule\n& claim & threshold & observed & verdict \\\\\n\\midrule\n" + "\n".join(L) + "\n\\bottomrule\n\\end{tabular}\n")
print(len(M), "macros")
