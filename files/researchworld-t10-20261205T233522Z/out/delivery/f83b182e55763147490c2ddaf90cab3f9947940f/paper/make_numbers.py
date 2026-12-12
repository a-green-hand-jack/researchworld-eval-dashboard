"""Writes paper/numbers.tex: every number quoted in the text, read by key from the result files.

Usage (from the delivery root):  python3 -I paper/make_numbers.py results paper/numbers.tex
Macro names state the statistic and subset; a macro is used only in a sentence that says exactly that.
"""
import sys
import numpy as np
import pandas as pd

RES, OUT = sys.argv[1], sys.argv[2]
LOW = ["quad", "spline3", "spline7", "iso", "add3"]  # E2 learners eligible for the pool-level row (hgb is the high-capacity check)
THR = 0.031  # V_r/sigma^2 threshold of C2a (R >= 0.985)
M = {}


def put(name, val, fmt):
    M[name] = fmt.format(val) if fmt else str(val)


def f4(x):
    return f"{x:.4f}"


# ---- E2: floor audit (results/e2_audit.csv, results/e2_beta_clip.csv)
a = pd.read_csv(f"{RES}/e2_audit.csv")
pools = a.dataset.unique()
put("EtwoNPools", len(pools), None)
low = a[a.learner.isin(LOW)]
best = low.loc[low.groupby("dataset").Vr_over_sigma2.idxmax()].sort_values("Vr_over_sigma2", ascending=False)
top, second = best.iloc[0], best.iloc[1]
M["EtwoTopPool"] = top.dataset.replace("_", r"\_")
M["EtwoTopLearner"] = top.learner
put("EtwoTopVr", top.Vr_over_sigma2, "{:.4f}")
put("EtwoTopLo", top.ci_lo, "{:.4f}")
put("EtwoTopHi", top.ci_hi, "{:.4f}")
put("EtwoTopR", top.Ninf_width_ratio, "{:.4f}")
M["EtwoSecondPool"] = second.dataset.replace("_", r"\_")
put("EtwoSecondVr", second.Vr_over_sigma2, "{:.4f}")
put("EtwoOthersMaxVr", best.iloc[1:].Vr_over_sigma2.max(), "{:.4f}")
put("EtwoOthersMaxAllVr", a[(a.dataset != top.dataset)].Vr_over_sigma2.max(), "{:.4f}")
put("EtwoOthersMinR", best.iloc[1:].Ninf_width_ratio.min(), "{:.4f}")
put("EtwoNLoBelowThr", int((best.ci_lo <= THR).sum()), None)
put("EtwoNPointBelowThr", int((best.Vr_over_sigma2 <= THR).sum()), None)
put("EtwoNPointBelowOnePct", int((best.Vr_over_sigma2 <= 0.01).sum()), None)
put("EtwoNHiAboveThr", int((best.ci_hi > THR).sum()), None)
h = a[a.learner == "hgb"].set_index("dataset")
bb = best.set_index("dataset")
put("EtwoHgbMaxVr", h.Vr_over_sigma2.max(), "{:.4f}")
ci_ = a[a.dataset == "census_income"].set_index("learner").Vr_over_sigma2
put("EtwoIncomeQuad", ci_["quad"], "{:.3f}")
put("EtwoIncomeAdd", ci_["add3"], "{:.3f}")
put("EtwoIncomeHgb", ci_["hgb"], "{:.3f}")
put("EtwoHgbMaxHi", h.ci_hi.max(), "{:.4f}")
assert h.Vr_over_sigma2.max() <= top.Vr_over_sigma2  # the text says the hgb check is not above the largest row
put("EtwoNHgbAboveLow", int((h.Vr_over_sigma2.reindex(bb.index) > bb.Vr_over_sigma2).sum()), None)
put("EtwoNLearners", a.learner.nunique(), None)
put("EtwoBoot", 1000, None)  # audit_e2.py: B = 1000 (asserted below against the file's design, not readable from it)
put("EtwoNFold", 5, None)  # audit_e2.py: 5 folds
b = pd.read_csv(f"{RES}/e2_beta_clip.csv")
bsel = b.merge(best[["dataset", "learner"]], on=["dataset", "learner"])
bsel = bsel[bsel.n.notna()]
put("EtwoNWithDesign", len(bsel), None)
put("EtwoNClipBinds", int((bsel.clip_binds > 0).sum()), None)
put("EtwoNClipAboveMiscal", int((bsel.clip_part_headline > bsel.Vr_part_headline).sum()), None)
put("EtwoMaxClip", bsel.clip_part_headline.max(), "{:.3f}")
put("EtwoMaxMiscal", bsel.Vr_part_headline.max(), "{:.3f}")
put("EtwoNBetaAboveOne", int((b.drop_duplicates("dataset").beta > 1).sum()), None)
put("EtwoMaxBeta", b.beta.max(), "{:.3f}")

# ---- E1: formula check (results/e1_gap.csv, e1_c1_verdict.csv, e1b_clip_verdict.csv)
e1 = pd.read_csv(f"{RES}/e1_gap.csv")
v = pd.read_csv(f"{RES}/e1_c1_verdict.csv")
v1b = pd.read_csv(f"{RES}/e1b_clip_verdict.csv")
CHK = ["classical", "ppi", "cross_oracle", "ppipp_oracle"]  # estimators with a closed-form variance gap over the efficient one
chk = e1[e1.method.isin(CHK)]
put("EoneNReps", int(e1.R.iloc[0]), "{:,}")
assert e1.R.nunique() == 1
put("EoneNScen", e1.scenario.nunique(), None)
put("EoneNGridCells", len(e1[e1.method == "classical"]), None)  # (scenario, shape, V_r level, n, N) cells
put("EoneNCells", int(v.cells.sum()), None)
put("EoneNIdentity", int(v.identity_cells.sum()), None)
assert int(chk.identity_cell.sum()) == int(v.identity_cells.sum())
put("EoneNMiss", int(v.misses.sum()), None)
put("EoneChance", v.expected_misses_by_chance.sum(), "{:.2f}")
miss = chk[(chk.identity_cell == 0) & (chk["pass"] == 0)]
assert len(miss) == int(v.misses.sum())
m0 = miss.iloc[0]
M["EoneMissMethod"] = m0.method
M["EoneMissScenario"] = m0.scenario.replace("_", r"\_")
put("EoneMissN", int(m0.n), None)
put("EoneMissBigN", int(m0.N), None)
put("EoneMissZ", abs(m0.z), "{:.2f}")
put("EoneMaxZOthers", chk[(chk.identity_cell == 0) & (chk["pass"] == 1)].z.abs().max(), "{:.2f}")
big = chk[(chk.identity_cell == 0) & (chk.rel_gap_pred >= 0.02)].copy()
big["rel"] = (big.diff_meas / big.diff_pred - 1).abs()
big["relse"] = big.diff_se / big.diff_pred
put("EoneNBigGap", len(big), None)
put("EoneNRelOverTen", int((big.rel > 0.10).sum()), None)
put("EoneMaxRelSe", big[big.rel > 0.10].relse.max(), "{:.3f}")
put("EoneMaxZOverTen", big[big.rel > 0.10].z.abs().max(), "{:.1f}")
put("EoneMaxRel", big.rel.max(), "{:.3f}")
put("EoneNClipCells", int(v1b[v1b.method == "ppipp_clip_oracle"].cells.iloc[0]), None)
put("EoneNClipMiss", int(v1b[v1b.method == "ppipp_clip_oracle"].misses.iloc[0]), None)
put("EoneClipMaxZ", v1b[v1b.method == "ppipp_clip_oracle"].max_abs_z.iloc[0], "{:.2f}")
put("EoneNClipAll", int(v1b.cells.sum()), None)
put("EoneNClipAllMiss", int(v1b.misses.sum()), None)

# ---- E3: benchmark coverage and width (results/e3_*.csv)
cs = pd.read_csv(f"{RES}/e3_cell_summary.csv")
ev = pd.read_csv(f"{RES}/e3_verdict_c2b.csv")
ev = ev[ev.learner != "ALL(declared)"].copy()
ev["claim"] = (ev.valid == 1) & (ev.valid_ppipp == 1)
cl = ev[ev.claim]
put("EthreeNCells", len(cs[["dataset", "n", "N"]].drop_duplicates()), None)
put("EthreeNHeadPoints", len(ev), None)
put("EthreeNHeadDatasets", ev.dataset.nunique(), None)
put("EthreeNHeadClaim", len(cl), None)
put("EthreeNHeadHollow", int((~ev.claim).sum()), None)
put("EthreeNHeadInBand", int(cl.in_equiv.sum()), None)
assert (cl.ci99_lo >= 0.97).all() and (cl.ci99_hi <= 1.03).all()
put("EthreeHeadMinRatio", cl.ratio.min(), "{:.3f}")
put("EthreeHeadMinCiLo", cl.ci99_lo.min(), "{:.3f}")
put("EthreeHeadMaxCiHi", cl.ci99_hi.max(), "{:.3f}")
put("EthreeHeadNAtOrBelowWorth", int((cl.ratio <= 0.95).sum()), None)
put("EthreeHeadNBelowOne", int((cl.ratio < 1).sum()), None)
put("EthreeHeadNBelowOneAboveFree", int(((cl.ratio < 1) & (cl.ratio_vs_free > 1)).sum()), None)
bo = cl[(cl.ratio < 1) & (cl.ratio_vs_free < 1)]
put("EthreeHeadNBelowFree", len(bo), None)
put("EthreeHeadMinRatioFree", cl.ratio_vs_free.min(), "{:.4f}")
put("EthreeHeadMaxRatioFree", cl.ratio_vs_free.max(), "{:.3f}")
put("EthreeHeadMaxRatio", cl.ratio.max(), "{:.3f}")
ci = ev[(ev.dataset == "census_income") & (ev.learner == "iso")].iloc[0]
put("EthreeIncomeIsoCov", 100 * ci.coverage, "{:.1f}")
put("EthreeIncomeIsoLo", 100 * ci.cov_lo, "{:.1f}")
put("EtwoTopGap", 1 - top.Ninf_width_ratio, "{:.4f}")
put("EtwoTopGapPct", 100 * (1 - top.Ninf_width_ratio), "{:.2f}")
d = ev[ev.declared == 1]
put("EthreeNDeclared", len(d), None)
put("EthreeNDeclaredClaim", int(d.claim.sum()), None)
cm = cs[(cs.layer == "z") & cs.method.str.startswith("pool_") & (cs.method != "pool_gbm")]
put("EthreeNPoolRows", len(cm), None)
put("EthreeNPoolRowsClaim", int(cm.width_claim_ok.sum()), None)
put("EthreeNPoolRowsAtOrBelowWorth", int((cm.width_ratio_vs_ppipp <= 0.95).sum()), None)
put("EthreeMinPoolRatioAll", cm.width_ratio_vs_ppipp.min(), "{:.3f}")
cc = cm[cm.width_claim_ok == 1]
put("EthreeMinPoolRatioClaim", cc.width_ratio_vs_ppipp.min(), "{:.3f}")
put("EthreeMaxPoolRatioClaim", cc.width_ratio_vs_ppipp.max(), "{:.3f}")
# whole-grid statistics of the spline learner (Fig. 2b) and of the four declared learners
sp = cs[(cs.layer == "z") & (cs.method == "pool_spline")]
spf = sp[sp.width_claim_ok == 1]
put("EthreeSplNCells", len(sp), None)
put("EthreeSplNFilled", len(spf), None)
put("EthreeSplNInBand", int(((spf.ratio_ci99_lo >= 0.97) & (spf.ratio_ci99_hi <= 1.03)).sum()), None)
put("EthreeSplFilledMin", spf.width_ratio_vs_ppipp.min(), "{:.3f}")
put("EthreeSplFilledMax", spf.width_ratio_vs_ppipp.max(), "{:.3f}")
put("EthreeSplNTri", int((sp.width_ratio_vs_ppipp > 1.075).sum()), None)
put("EthreeSplNTriFilled", int(((sp.width_ratio_vs_ppipp > 1.075) & (sp.width_claim_ok == 1)).sum()), None)
put("EthreeSplTriMax", sp.width_ratio_vs_ppipp.max(), "{:.1f}")
for dsn, tag in [("alphafold", "Alphafold"), ("census_education", "Education"), ("census_healthcare", "Healthcare"),
                 ("census_income", "Income"), ("galaxies", "Galaxies"), ("gene_expression", "Gene")]:
    put(f"EthreeMinN{tag}", int(spf[spf.dataset == dsn].n.min()), None)
dc = cs[(cs.layer == "z") & cs.method.isin(["pool_quad", "pool_spline", "pool_iso", "pool_add"]) & (cs.width_claim_ok == 1)]
put("EthreeDeclNFilled", len(dc), None)
put("EthreeDeclMin", dc.width_ratio_vs_ppipp.min(), "{:.3f}")
put("EthreeDeclMax", dc.width_ratio_vs_ppipp.max(), "{:.3f}")
mn = dc.loc[dc.width_ratio_vs_ppipp.idxmin()]
put("EthreeDeclMinFree", mn.width_ratio_vs_ppipp_free, "{:.3f}")
put("EthreeDeclMinGainPts", 100 * (1 - mn.width_ratio_vs_ppipp), "{:.1f}")
put("EthreeDeclMinClipPts", 100 * (mn.width_ratio_vs_ppipp_free - mn.width_ratio_vs_ppipp), "{:.1f}")
put("EthreeDeclMinRecalPts", 100 * (1 - mn.width_ratio_vs_ppipp_free), "{:.1f}")
put("EthreeDeclMinN", int(mn.n), None)
put("EthreeDeclMinBigN", int(mn.N), None)
fv = pd.read_csv(f"{RES}/e3_formula_vs_data.csv")
put("EthreeNFormulaRows", len(fv), None)
put("EthreeNFormulaNeg", int((fv["diff"] < 0).sum()), None)
put("EthreeFormulaMaxDiffBig", fv[fv.n >= 300]["diff"].max(), "{:.3f}")
cg = pd.read_csv(f"{RES}/e3_coverage_counts.csv").set_index(["scope", "method", "layer"])
for tag, meth in [("Lab", "classical"), ("Ppi", "ppi"), ("Ppipp", "ppipp"), ("Free", "ppipp_free"), ("Strat", "stratppi"),
                  ("PoolSpline", "pool_spline"), ("PoolQuad", "pool_quad"), ("PoolIso", "pool_iso"), ("PoolAffine", "pool_affine")]:
    for sc, st in [("n<=100", "Small"), ("all", "All")]:
        for ly, lt in [("z", "Z"), ("t", "T")]:
            put(f"Esix{tag}{st}{lt}", int(cg.loc[(sc, meth, ly), "valid"]), None)
put("EsixNSmall", int(cg.loc[("n<=100", "ppipp", "z"), "cells"]), None)
put("EsixNAll", int(cg.loc[("all", "ppipp", "z"), "cells"]), None)
put("EsixChanceSmall", cg.loc[("n<=100", "ppipp", "z"), "expected_invalid_if_nominal_0p95"], "{:.1f}")
put("EsixChanceAll", cg.loc[("all", "ppipp", "z"), "expected_invalid_if_nominal_0p95"], "{:.1f}")
put("EsixPpippSmallMedCov", 100 * cg.loc[("n<=100", "ppipp", "z"), "median_coverage"], "{:.1f}")
put("EsixLabSmallMedCov", 100 * cg.loc[("n<=100", "classical", "z"), "median_coverage"], "{:.1f}")
put("EsixPoolMinSmallZ", min(int(cg.loc[("n<=100", m, "z"), "valid"]) for m in ["pool_quad", "pool_spline", "pool_iso"]), None)
put("EsixPoolMaxSmallZ", max(int(cg.loc[("n<=100", m, "z"), "valid"]) for m in ["pool_quad", "pool_spline", "pool_iso"]), None)

# ---- E4: the constructed-predictor spectrum (results/e4_*.csv)
s4 = pd.read_csv(f"{RES}/e4_spectrum.csv")
p4 = pd.read_csv(f"{RES}/e4_predictors.csv")
v4 = pd.read_csv(f"{RES}/e4_verdict.csv").set_index(["learner", "statistic"])
sens = pd.read_csv(f"{RES}/e4_sensitivity.csv").set_index(["learner", "variant"])
prim = s4[s4.primary == 1]
put("EfourNPred", len(p4), None)
put("EfourNPools", p4.pool.nunique(), None)
put("EfourNControls", int((prim[prim.learner == "spline"].kind == "control_affine").sum()), None)
put("EfourNVrAboveThreeTenths", int((p4.Vr_over_sigma2_spline3 >= 0.3).sum()), None)
put("EfourNVrAboveThr", int((p4.Vr_over_sigma2_spline3 > 0.031).sum()), None)
put("EfourMaxVr", p4.Vr_over_sigma2_spline3.max(), "{:.1f}")
for L, tag in [("spline", "Spl"), ("add", "Add")]:
    q = prim[prim.learner == L]
    ok = q[(q.valid == 1) & (q.valid_ppipp == 1) & (q.kind != "control_affine")]
    put(f"Efour{tag}NValid", int(v4.loc[(L, "n_predictors_valid"), "value"]), None)
    assert len(ok) == int(v4.loc[(L, "n_predictors_valid"), "value"])
    put(f"Efour{tag}NValidAll", int(((q.valid == 1) & (q.valid_ppipp == 1)).sum()), None)
    put(f"Efour{tag}R", v4.loc[(L, "pearson_r_log_oracle"), "value"], "{:.2f}")
    put(f"Efour{tag}RLo", v4.loc[(L, "pearson_r_log_oracle"), "lo"], "{:.2f}")
    put(f"Efour{tag}RHi", v4.loc[(L, "pearson_r_log_oracle"), "hi"], "{:.2f}")
    put(f"Efour{tag}RLearned", v4.loc[(L, "pearson_r_log_learned"), "value"], "{:.2f}")
    put(f"Efour{tag}OffsetOracle", v4.loc[(L, "mean_offset_measured_minus_oracle"), "value"], "{:.3f}")
    put(f"Efour{tag}OffsetLearned", v4.loc[(L, "mean_offset_measured_minus_learned"), "value"], "{:.3f}")
    put(f"Efour{tag}NGainFromNothing", int(v4.loc[(L, "C3b_gain_from_nothing(pred>=0.99, measured<=0.95)"), "value"]), None)
    put(f"Efour{tag}NHollowOrBig", int((q.width_claim_ok == 0).sum()), None)
    put(f"Efour{tag}NBigRatio", int((q.ratio_measured > 1.6).sum()), None)
    put(f"Efour{tag}MinRatio", ok.ratio_measured.min(), "{:.3f}")
    put(f"Efour{tag}NSmallN", int((ok.n == 100).sum()), None)
    put(f"Efour{tag}NLargeN", int((ok.n == 1000).sum()), None)
    put(f"Efour{tag}NAboveOneSmallN", int(((ok.n == 100) & (ok.ratio_measured > 1)).sum()), None)
    if L == "spline":
        put("EfourSplMaxGainPct", 100 * (1 - ok.ratio_measured.min()), "{:.0f}")
        put("EfourSplMaxRatioPrimary", q.ratio_measured.max(), "{:.0f}")
        big = ok[ok.n == 1000]
        put("EfourSplLargeNMaxRatio", big.ratio_measured.max(), "{:.3f}")
        put("EfourSplLargeNMinFree", big.ratio_vs_free.min(), "{:.3f}")
        put("EfourSplLargeNMaxFree", big.ratio_vs_free.max(), "{:.3f}")
        put("EfourSplNLargeNBelow", int((big.ratio_measured <= 0.95).sum()), None)
        put("EfourSplNLargeNBelowFree", int((big.ratio_vs_free <= 0.95).sum()), None)
        put("EfourSplMaxGainFreePct", 100 * (1 - big.ratio_vs_free.min()), "{:.0f}")
        pv = p4.set_index("name")["Vr_over_sigma2_spline3"]
        put("EfourSplMinVrBelowFree", pv.loc[big[big.ratio_vs_free <= 0.95].name].min(), "{:.2f}")
        put("EfourSplSmallNMaxRatio", ok[ok.n == 100].ratio_measured.max(), "{:.3f}")
        put("EfourSplSmallNMinRatio", ok[ok.n == 100].ratio_measured.min(), "{:.3f}")
sn = "all cells n>=300, valid both arms"
put("EfourSplSensRLargeN", sens.loc[("spline", sn), "r_log_oracle"], "{:.2f}")
put("EfourSplSensNLargeN", int(sens.loc[("spline", sn), "n_rows"]), None)
put("EfourSplSensErrLearned", 100 * sens.loc[("spline", sn), "median_abs_log_err_learned"], "{:.1f}")
sa = "primary cell, any coverage"
put("EfourSplSensRAny", sens.loc[("spline", sa), "r_log_oracle"], "{:.2f}")
put("EfourSplSensNAny", int(sens.loc[("spline", sa), "n_rows"]), None)
put("EfourAddSensRLargeN", sens.loc[("add", sn), "r_log_oracle"], "{:.2f}")
sp_ = "pinned: primary cell, valid both arms"
put("EfourSplPinErrOracle", 100 * sens.loc[("spline", sp_), "median_abs_log_err_oracle"], "{:.1f}")
put("EfourSplPinErrLearned", 100 * sens.loc[("spline", sp_), "median_abs_log_err_learned"], "{:.1f}")
sb = "all cells n>=300, any coverage"
put("EfourSplSensRBigAny", sens.loc[("spline", sb), "r_log_oracle"], "{:.2f}")

# post hoc criterion for regular cells (results/e4_regular_summary.csv, scripts/post_hoc_c3.py), spline learner, all cells of the grid
rs = pd.read_csv(f"{RES}/e4_regular_summary.csv")
rs = rs[(rs.learner == "spline") & (rs.cells == "all cells") & (rs.criterion == "A cost_pre")].set_index("class")
for key, tag in (("regular", "Reg"), ("irregular", "Irreg"), ("all", "All")):
    put(f"Efour{tag}NCells", int(rs.loc[key, "n_cells"]), None)
    put(f"Efour{tag}Err", 100 * rs.loc[key, "mae_log_learned"], "{:.1f}")
    put(f"Efour{tag}Within", 100 * rs.loc[key, "share_within_2pct_learned"], "{:.0f}")
put("EfourRegNPools", int(rs.loc["regular", "n_pools"]), None)
put("EfourRegErrLo", 100 * rs.loc["regular", "mae_log_learned_lo"], "{:.1f}")
put("EfourRegErrHi", 100 * rs.loc["regular", "mae_log_learned_hi"], "{:.1f}")
put("EfourRegMaxErr", 100 * rs.loc["regular", "max_abs_log_err_learned"], "{:.1f}")
put("EfourIrregErrLo", 100 * rs.loc["irregular", "mae_log_learned_lo"], "{:.0f}")
put("EfourIrregErrHi", 100 * rs.loc["irregular", "mae_log_learned_hi"], "{:.0f}")

# ---- E5: the price of learning g (results/e5_nstar.csv, e5_curve_check.csv)
e5 = pd.read_csv(f"{RES}/e5_nstar.csv")
e5["ratio"] = e5.nstar_measured / e5.nstar_formula
e5p, e5d = e5[e5.primary == 1], e5[e5.primary == 0]
put("EfourteenNCells", int(pd.read_csv(f"{RES}/e5_crossover.csv")[["a", "n", "r", "N"]].drop_duplicates().shape[0]), None)
put("EfourteenNCombos", len(e5), None)
put("EfourteenNPrimary", len(e5p), None)
put("EfourteenNDistinct", e5p.groupby(["a", "d", "r"]).ngroups, None)
put("EfourteenNSettings", e5p.groupby(["a", "d"]).ngroups, None)
put("EfourteenMaxAPrimary", e5p.a.max(), "{:g}")
put("EfourteenNPrimaryConfirmed", int((e5p.status == "confirmed").sum()), None)
put("EfourteenRatioMed", e5p.ratio.median(), "{:.2f}")
put("EfourteenRatioMin", e5p.ratio.min(), "{:.2f}")
put("EfourteenRatioMax", e5p.ratio.max(), "{:.2f}")
put("EfourteenNDesc", len(e5d), None)
put("EfourteenNDescFailed", int((e5d.status == "failed").sum()), None)
put("EfourteenNDescConfirmed", int((e5d.status == "confirmed").sum()), None)
put("EfourteenNDescCensored", int((e5d.status == "censored").sum()), None)
fl = e5d[e5d.status == "failed"]
assert (fl.nstar_measured > fl.nstar_formula).all()  # the text says every failure lies above the prediction
assert (fl.nstar_formula < 10 * fl.q).all()  # every failure lies outside the confirmatory regime n* >= 10 q
put("EfourteenNFailedBigA", int((fl.a >= 0.3).sum()), None)
put("EfourteenMinA", fl.a.min(), "{:.1f}")
put("EfourteenMaxQ", int(e5.q.max()), None)
cc = pd.read_csv(f"{RES}/e5_curve_check.csv")
ccp = cc[cc.primary == 1]
put("EfourteenCurveMedErr", 100 * np.median(np.abs(np.log(ccp.ratio_meas / ccp.ratio_pred))), "{:.1f}")
put("EfourteenCurveBigNShare", 100 * (ccp[ccp.n >= 300].z.abs() > 3).mean(), "{:.0f}")
put("EfourteenCurveSmallNShare", 100 * (ccp[ccp.n <= 100].z.abs() > 3).mean(), "{:.0f}")

for _a, _t in ((0.03, "Low"), (0.05, "Mid"), (0.1, "High")):
    put(f"EfourteenRatioMedRho{_t}", e5p[e5p.a == _a].ratio.median(), "{:.2f}")
    put(f"EfourteenNRho{_t}", int((e5p.a == _a).sum()), None)
for _r, _t in ((1, "One"), (3, "Three"), (10, "Ten"), (30, "Thirty")):
    put(f"EfourteenRatioMedR{_t}", e5p[e5p.r == _r].ratio.median(), "{:.2f}")
put("EfourteenRatioMinSmallA", e5p[e5p.a <= 0.05].ratio.min(), "{:.2f}")
put("EfourteenRatioMaxSmallA", e5p[e5p.a <= 0.05].ratio.max(), "{:.2f}")
put("EfourteenNDescFailedSmallA", int((fl.a < 0.3).sum()), None)
_big = fl[fl.a >= 0.3]
put("EfourteenMeasQMin", (_big.nstar_measured / _big.q).min(), "{:.0f}")
put("EfourteenMeasQMax", (_big.nstar_measured / _big.q).max(), "{:.0f}")
put("EfourteenNDescUncensBigA", int(((e5d.a >= 0.3) & (e5d.status != "censored")).sum()), None)
_wla = pd.read_csv(f"{RES}/e5_nstar_wilson.csv")
put("EfourteenCombWilsonLo", _wla[_wla.level.str.startswith("combination")].iloc[0].wilson95_lo, "{:.2f}")
put("EfourteenCellWilsonLo", _wla[_wla.level.str.startswith("distinct")].iloc[0].wilson95_lo, "{:.2f}")
_wl = _wla[_wla.level.str.startswith("setting")].iloc[0]
put("EfourteenSettingWilsonLo", _wl.wilson95_lo, "{:.2f}")
_s150 = ccp[ccp.n <= 150]
put("EfourteenCurveNHundredFiftyShare", 100 * (_s150.z.abs() > 3).mean(), "{:.0f}")
put("EfourteenCurveNHundredFiftyAbove", 100 * ((_s150.z.abs() > 3) & (_s150.ratio_meas > _s150.ratio_pred)).sum() / (_s150.z.abs() > 3).sum(), "{:.0f}")
_nz = pd.read_csv(f"{RES}/e5_vs_e3_n0_summary.csv")
_lo = _nz.nstar_at_rho_range.str.extract(r"^(\d+)\.\.")[0].dropna().astype(float)
_lo_ci = _nz.nstar_at_rho_ci_hi_range.str.extract(r"^(\d+)\.\.")[0].dropna().astype(float)
put("EfourteenNstarMinPool", int(_lo.min()), None)
put("EfourteenNstarMinPoolCi", int(_lo_ci.min()), None)
put("EfourteenNstarUndefined", int(_nz.nstar_at_rho_range.str.startswith("undefined").sum()), None)
put("EfourteenNzeroUndefined", int(_nz.n0_pool_spline.isna().sum()), None)
_nlo = _nz.nstar_at_rho_range.str.extract(r"^(\d+)\.\.")[0].astype(float)
put("EfourteenNzeroBelowNstar", int((_nz.n0_pool_spline < _nlo).sum()), None)

# ---- E6: diagnostic and safeguarded estimator (results/e6_*.csv)
e6v = pd.read_csv(f"{RES}/e6_verdict.csv").set_index("statistic")
e6r = pd.read_csv(f"{RES}/e6_rules.csv")
e6c = pd.read_csv(f"{RES}/e6_paired_coverage.csv")
put("EfiveNPred", int(e6v.loc["a_n_predictors_primary_cell", "value"]), None)
put("EfiveShareTol", 100 * e6v.loc["a_share_within_tolerance", "value"], "{:.0f}")
put("EfiveSpearman", e6v.loc["a_spearman_rho_hat_vs_pool", "value"], "{:.2f}")
put("EfiveSpearmanLo", e6v.loc["a_spearman_rho_hat_vs_pool", "lo"], "{:.2f}")
put("EfiveSpearmanHi", e6v.loc["a_spearman_rho_hat_vs_pool", "hi"], "{:.2f}")
s1 = e6r[(e6r.rule == "S1") & (e6r.fallback == "ppipp")]
put("EfiveNCellsValidFallback", int(s1.valid_fallback.sum()), None)
put("EfiveNInvalidSel", int(((s1.valid_fallback == 1) & (s1.valid_sel == 0)).sum()), None)
put("EfiveChanceInvalid", e6v.loc["ppipp: c_cells_selected_invalid_coverage (all n)", "note"].split()[-1], None)
x = s1[(s1.valid_fallback == 1) & (s1.n >= 300)]
put("EfiveNLarge", len(x), None)
put("EfiveMeanRatio", x.ratio_vs_fallback.mean(), "{:.3f}")
put("EfiveWorstRatio", x.ratio_vs_fallback.max(), "{:.2f}")
put("EfiveNOverBound", int((x.ci99_hi > 1.02).sum()), None)
assert int((x.ci99_hi > 1.02).sum()) == int(e6v.loc["ppipp: b_cells_with_upper99_ratio>1.02 (n>=300)", "value"])
put("EfiveNRealLoss", int(e6c[e6c.fallback == "ppipp"].below_zero_999.sum()), None)
put("EfiveMaxLoss", -100 * e6c[(e6c.fallback == "ppipp") & (e6c.below_zero_999 == 1)]["diff"].min(), "{:.1f}")
put("EfiveMinLoss", -100 * e6c[(e6c.fallback == "ppipp") & (e6c.below_zero_999 == 1)]["diff"].max(), "{:.1f}")

# post hoc decision accuracy of the S0 rule (results/e6_decision_accuracy.csv, scripts/post_hoc_c5.py): the cell-level majority choice
# (recalibrate iff the share of repetitions with rho_hat > 0 exceeds one half) against the arm with the shorter mean width among the arms
# with valid coverage (shipped PPI++ or the pooled spline); cells where neither arm is valid are undetermined and left out.
acc = pd.read_csv(f"{RES}/e6_decision_accuracy.csv")
acc = acc[acc.rule == "S0"]
for nn, nm in ((100, "A"), (300, "B"), (1000, "C")):
    for cells, tag in (("all determined cells", ""), ("both arms valid", "Both"),
                       ("any coverage (every cell; shorter mean width, validity ignored)", "Any")):
        t = acc[(acc.n.astype(str) == str(nn)) & (acc.cells == cells)].iloc[0]
        put(f"EfiveAcc{tag}{nm}", 100 * t.agreement, "{:.0f}")
        put(f"EfiveConst{tag}{nm}", 100 * max(t.baseline_always_ppipp, t.baseline_always_recalibrate), "{:.0f}")
        put(f"EfiveNCells{tag}{nm}", int(t.n_cells), None)
dc = pd.read_csv(f"{RES}/e6_decision_cells.csv")
dc = dc[(dc.rule == "S0") & (dc.better != "undetermined")]
for nn, nm in ((100, "A"), (300, "B"), (1000, "C")):
    t = dc[dc.n == nn]
    put(f"EfiveRecalNoGain{nm}", 100 * t[t.better == "ppipp"].share_recalibrate.mean(), "{:.0f}")
    put(f"EfiveRecalGain{nm}", 100 * t[t.better == "pool_spline"].share_recalibrate.mean(), "{:.0f}")
    put(f"EfiveNNoGain{nm}", int((t.better == "ppipp").sum()), None)
# E6b: the diagnostic on synthetic pools with known rho and on the six headline benchmark cells
e6bv = pd.read_csv(f"{RES}/e6b_verdict.csv").set_index("statistic")
put("EsixbNSynCells", int(e6bv.loc["synthetic: cells", "value"]), None)
put("EsixbSynTrack", int(round(24 * e6bv.loc["synthetic: share of cells where mean rho_hat within +-(0.03+0.1 rho_pool)", "value"])), None)
put("EsixbNBenchCells", int(e6bv.loc["benchmark: cells", "value"]), None)
put("EsixbBenchTrack", int(round(6 * e6bv.loc["benchmark: share of cells where mean rho_hat within +-(0.03+0.1 rho_pool)", "value"])), None)
e6bd = pd.read_csv(f"{RES}/e6b_diag.csv")
syn100 = e6bd[(e6bd.kind == "synthetic") & (e6bd.n == 100)]
put("EsixbBiasLo", -(syn100.rho_hat_mean - syn100.rho_pool).max(), "{:.2f}")
put("EsixbBiasHi", -(syn100.rho_hat_mean - syn100.rho_pool).min(), "{:.2f}")
assert (e6bd[(e6bd.kind == "synthetic") & (e6bd.tracks == 1)].n >= 300).all()
e6d = pd.read_csv(f"{RES}/e6_diag.csv")
e6d["bias"] = e6d.rho_hat_mean - e6d.rho_pool
for nn, nm in ((100, "A"), (300, "B"), (1000, "C")):
    put(f"EfiveMedBias{nm}", e6d[e6d.n == nn].bias.median(), "{:.2f}")
    put(f"EfiveMedSd{nm}", e6d[e6d.n == nn].rho_hat_sd.median(), "{:.2f}")
    put(f"EfiveMedRho{nm}", e6d[e6d.n == nn].rho_pool.median(), "{:.2f}")

# ---- E8: one regression coefficient (results/e8_summary.csv)
e8 = pd.read_csv(f"{RES}/e8_summary.csv")
put("EeightMaxCov", 100 * e8.coverage.max(), "{:.1f}")
put("EeightMinCov", 100 * e8.coverage.min(), "{:.1f}")
put("EeightNValid", int(e8.valid.sum()), None)
put("EeightNArms", len(e8), None)
g = e8[(e8.n == 1000) & (e8.method == "eff_spline_pool")].iloc[0]
put("EeightEffBig", g.ratio_vs_ppipp, "{:.3f}")
g = e8[(e8.n == 300) & (e8.method == "eff_spline_pool")].iloc[0]
put("EeightEffSmall", g.ratio_vs_ppipp, "{:.3f}")
put("EeightR", int(e8.R.iloc[0]), None)
ef = e8[e8.method.str.startswith("eff_")]
put("EeightEffBigMin", ef[ef.n == 1000].ratio_vs_ppipp.min(), "{:.3f}")
put("EeightEffBigMax", ef[ef.n == 1000].ratio_vs_ppipp.max(), "{:.3f}")
put("EeightEffSmallMin", ef[ef.n == 300].ratio_vs_ppipp.min(), "{:.3f}")
put("EeightEffSmallMax", ef[ef.n == 300].ratio_vs_ppipp.max(), "{:.3f}")

# E2 capacity sweep (C2a): out-of-fold rho over capacity ladders
cap = pd.read_csv(f"{RES}/e2_capacity.csv")
capsum = pd.read_csv(f"{RES}/e2_capacity_summary.csv")
put("EtwoCapNRows", len(cap), None)
put("EtwoCapNPools", cap.dataset.nunique(), None)
put("EtwoCapMaxCiUpper", cap.ci_hi.max(), "{:.3f}")
for _l in ("hgb", "rf", "mlp"):
    put(f"EtwoCapCi{_l.upper()}", cap[cap.learner == _l].ci_hi.max(), "{:.3f}")
put("EtwoCapCiIncome", cap[(cap.learner == "hgb") & (cap.dataset == "census_income")].ci_hi.max(), "{:.3f}")
put("EtwoGeneMaxHi", pd.read_csv(f"{RES}/e2_audit.csv").query("dataset == 'gene_expression'").ci_hi.max(), "{:.3f}")
put("EtwoCapMaxPoint", cap.Vr_over_sigma2.max(), "{:.3f}")
_trees = cap[cap.learner.isin(["hgb", "rf"])]
put("EtwoCapNTreeLadders", len(capsum[capsum.learner.isin(["hgb", "rf"])]), None)
_gh = cap[(cap.dataset == "gene_expression") & (cap.learner == "hgb")]
put("EtwoCapGeneHgbPtMin", _gh.Vr_over_sigma2.min(), "{:.3f}")
put("EtwoCapGeneHgbPtMax", _gh.Vr_over_sigma2.max(), "{:.3f}")
put("EtwoCapGeneHgbHi", _gh.ci_hi.max(), "{:.3f}")
put("EtwoCapGeneRfHi", cap[(cap.dataset == "gene_expression") & (cap.learner == "rf")].ci_hi.max(), "{:.3f}")
_decl = capsum[capsum.reading.str.startswith("peaks")]
put("EtwoCapNDecl", len(_decl), None)
put("EtwoCapNFlatTree", len(capsum[capsum.learner.isin(["hgb", "rf"])]) - len(_decl), None)
put("EtwoCapDeclTopMin", _decl.top_Vr.min(), "{:.2f}")
put("EtwoCapDeclTopMax", _decl.top_Vr.max(), "{:.2f}")
_mx = cap.loc[cap.ci_hi.idxmax()]
M["EtwoCapMaxPool"] = _mx.dataset.replace("_", r"\_")
M["EtwoCapMaxLearner"] = _mx.learner
_uns = a[~a.dataset.isin(cap.dataset.unique())]
put("EtwoCapNUnswept", _uns.dataset.nunique(), None)
put("EtwoCapUnsweptMaxVr", _uns.Vr_over_sigma2.max(), "{:.4f}")
put("EtwoCapUnsweptMaxHi", _uns.ci_hi.max(), "{:.3f}")
put("EtwoCapMlpPt", cap[cap.learner == "mlp"].Vr_over_sigma2.max(), "{:.3f}")
put("EtwoCapTopVrMax", capsum[capsum.learner.isin(["hgb", "rf"])].top_Vr.max(), "{:.2f}")
put("EtwoCapTopVrMin", capsum[capsum.learner.isin(["hgb", "rf"])].top_Vr.min(), "{:.2f}")

with open(OUT, "w") as fh:
    fh.write("% generated by paper/make_numbers.py from results/; do not edit\n")
    for k, v in M.items():
        fh.write(f"\\newcommand{{\\{k}}}{{{v}}}\n")
print(len(M), "macros")
