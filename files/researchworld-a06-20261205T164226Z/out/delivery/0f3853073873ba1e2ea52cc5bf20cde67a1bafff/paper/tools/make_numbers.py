"""Writes paper/numbers.tex (one macro per quoted number, used as \\num{Name}) and paper/numbers_log.csv (macro, value, definition)
from the delivered result files in results/.  No number of the paper text is typed by hand: rerun after any change of results/,
then rebuild.  `check_numbers.py` fails when the text uses a macro that is not defined here.
usage: python3 paper/tools/make_numbers.py [results_dir] [out_dir]"""
import sys, os, json, re, csv
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "results")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..")
rd = lambda f: pd.read_csv(os.path.join(RES, f))

LOG = {}
def put(name, val, fmt, why):
    """name: letters and digits (used through \\csname); fmt: python format spec; why: the definition (statistic, subset, file)."""
    name = name.replace("_", "")   # protocol names such as akm_cond enter the macro names without the underscore
    assert re.fullmatch(r"[A-Za-z0-9]+", name), name
    assert name not in LOG, "duplicate " + name
    assert np.isfinite(val), (name, val)
    s = format(val, fmt)
    if s.startswith("-") and float(s.replace(",", "")) == 0: s = s[1:]
    if s.startswith("-"): s = "$-$" + s[1:]
    LOG[name] = (s.replace(",", "{,}"), why)
pts = lambda x: 100.0 * x

def one(df, **kw):
    for k, v in kw.items(): df = df[df[k] == v]
    assert len(df) == 1, (kw, len(df)); return df.iloc[0]

# ================================================================ data of the study
npz = np.load(os.path.join(RES, "response_matrix.npz"), allow_pickle=True)
Rm = npz[[k for k in npz.files if npz[k].ndim == 2 and npz[k].shape[0] > 100][0]]
nconf, nitem = Rm.shape
cr = rd("cells_real.csv.gz"); cs = rd("cells_synth.csv.gz")
truth_m = int(cr.truth_m.iloc[0]); nU = nitem - truth_m
put("NConfigs", nconf, "d", "rows of response_matrix.npz")
put("NItemsMatrix", nitem, ",d", "columns of response_matrix.npz (search universe + truth block)")
put("NSearchU", nU, ",d", "columns of response_matrix.npz minus truth_m: search universe U")
put("NTruth", truth_m, ",d", "truth_m of cells_real.csv.gz: truth block T")
put("TruthSE", pts(cr.truth_se.iloc[0]), ".1f", "truth_se column of cells_real.csv.gz: SE of one config's accuracy on the truth block, points")
md = rd("matrix_descriptives.csv").set_index("pool")
put("PoolASize", int(md.loc["A", "n_configs"]), "d", "matrix_descriptives.csv, pool A, n_configs")
put("PoolBSize", int(md.loc["B", "n_configs"]), "d", "matrix_descriptives.csv, pool B, n_configs")
put("PoolDemoSize", int(md.loc["A_demo1", "n_configs"] + md.loc["A_demo2", "n_configs"]), "d", "matrix_descriptives.csv, A_demo1 + A_demo2, n_configs")
for p in ("A", "B"):
    put(f"Pool{p}AccLo", pts(md.loc[p, "acc_min"]), ".1f", f"matrix_descriptives.csv, pool {p}, acc_min, points (all {nitem} items)")
    put(f"Pool{p}AccHi", pts(md.loc[p, "acc_max"]), ".1f", f"matrix_descriptives.csv, pool {p}, acc_max, points")
    put(f"Pool{p}Spread", pts(md.loc[p, "sd_true_est"]), ".1f", f"matrix_descriptives.csv, pool {p}, sd_true_est = sqrt(max(sd_acc^2 - sd_noise^2, 0)), points")
    put(f"Pool{p}SD", pts(md.loc[p, "sd_acc"]), ".1f", f"matrix_descriptives.csv, pool {p}, sd_acc (SD over configs of accuracy), points")
    put(f"Pool{p}Noise", pts(md.loc[p, "sd_noise"]), ".1f", f"matrix_descriptives.csv, pool {p}, sd_noise (item noise of one config on all items), points")
    put(f"Pool{p}MeanAcc", pts(md.loc[p, "mean_acc"]), ".1f", f"matrix_descriptives.csv, pool {p}, mean_acc, points")
put("PoolKeffA", md.loc["A", "K_eff"], ".0f", "matrix_descriptives.csv, pool A, K_eff of item-centred residuals")
put("PoolKeffB", md.loc["B", "K_eff"], ".0f", "matrix_descriptives.csv, pool B, K_eff of item-centred residuals")

# ================================================================ E1: gap of the naive report
nv = cr[cr.protocol == "naive"]
NS, KS = [50, 100, 200, 400, 800], [2, 4, 8, 16, 32, 64]
for pool in "ABC":
    for n in NS:
        for K in KS:
            g = one(nv, pool=pool, n=n, K=K, search_proc="random")
            put(f"Gap{pool}N{n}K{K}", pts(g.gap_mean), ".1f", f"cells_real.csv.gz pool {pool}, random, naive, n={n}, K={K}: mean over {int(g.n_reps)} replicates of reported - fresh accuracy, points")
for pool in "AB":
    for proc in ("sh", "adaptive"):
        g = one(nv, pool=pool, n=200, K=32, search_proc=proc)
        put(f"Gap{pool}{proc}N200K32", pts(g.gap_mean), ".1f", f"cells_real.csv.gz pool {pool}, {proc}, naive, n=200, K=32: mean gap, points")
put("GapCIhalfAN200K32", pts((one(nv, pool="A", n=200, K=32, search_proc="random").gap_hi - one(nv, pool="A", n=200, K=32, search_proc="random").gap_lo) / 2), ".1f",
    "cells_real.csv.gz pool A, random, n=200, K=32: half-width of the 95% interval of the mean gap over replicates")
put("NRepsCell", int(one(nv, pool="A", n=200, K=32, search_proc="random").n_reps), ",d", "n_reps of a main-grid real cell")
for n in (50, 200, 800):
    g = one(nv, pool="C", n=n, K=32, search_proc="random")
    put(f"SEWinnerN{n}", pts(one(rd("predictors_real.csv"), pool="C", n=n, K=32, search_proc="random").se_sel), ".1f", f"predictors_real.csv pool C random K=32 n={n}: mean SE of the winner's score on the search set, points")
# gap in units of the SE
pr_ = rd("predictors_real.csv")
for pool in "ABC":
    r = one(pr_, pool=pool, n=200, K=32, search_proc="random")
    put(f"GapSEunits{pool}N200K32", r.gap / r.se_sel, ".2f", f"predictors_real.csv pool {pool} random n=200 K=32: gap / se_sel")
    put(f"PredIid{pool}N200K32", pts(r.pred_iid), ".1f", f"predictors_real.csv pool {pool} random n=200 K=32: iid Gaussian extreme-value prediction of the gap, points")
    put(f"PredKeff{pool}N200K32", pts(r.pred_keff), ".1f", f"predictors_real.csv pool {pool} random n=200 K=32: K_eff law prediction, points")
    put(f"PredTT{pool}N200K32", pts(r.pred_tt), ".1f", f"predictors_real.csv pool {pool} random n=200 K=32: Tibshirani-Tibshirani bias estimate, points")
    put(f"KeffTrace{pool}N200K32", r.K_eff, ".1f", f"predictors_real.csv pool {pool} random n=200 K=32: mean trace K_eff")
# equal-quality nulls
for pool in ("A0", "B0"):
    for n, K in [(100, 8), (100, 32), (400, 8), (400, 32)]:
        g = one(nv, pool=pool, n=n, K=K, search_proc="random")
        put(f"Gap{pool}N{n}K{K}", pts(g.gap_mean), ".1f", f"cells_real.csv.gz equal-quality null {pool}, random, naive, n={n}, K={K}: mean gap, points")
# synthetic: equal-quality pools, independent configs
sv = cs[(cs.protocol == "naive") & (cs.search_proc == "random") & (cs.n == 200) & (cs.K == 32) & (cs.pool_tau == 0)]
sp = rd("predictors_synth.csv")
put("SynthNullGapLo", pts(sv.gap_mean.min()), ".1f", "cells_synth.csv.gz random naive n=200 K=32, pools with pool_tau = 0: min of mean gap over pools, points")
put("SynthNullGapHi", pts(sv.gap_mean.max()), ".1f", "same, max over pools")
put("SynthNullPools", int(len(sv)), "d", "same: number of pools")
_u = sp[(sp.search_proc == "random") & (sp.n == 200) & (sp.K == 32) & (sp.pool_tau == 0)]
put("SynthNullUnitsLo", (_u.gap / _u.se_sel).min(), ".1f", "predictors_synth.csv random n=200 K=32 pools with pool_tau = 0: min over pools of gap / se_sel")
put("SynthNullUnitsHi", (_u.gap / _u.se_sel).max(), ".1f", "same, max")
put("SynthNullKeffLo", _u.K_eff.min(), ".0f", "same: min over pools of the mean trace K_eff")
put("SynthNullKeffHi", _u.K_eff.max(), ".0f", "same: max")
put("SynthNullSE", pts(sp[(sp.search_proc == "random") & (sp.n == 200) & (sp.K == 32)].se_sel.mean()), ".1f", "predictors_synth.csv random n=200 K=32: mean se_sel over pools, points")
svt = cs[(cs.protocol == "naive") & (cs.search_proc == "random") & (cs.n == 200) & (cs.K == 32)]
put("SynthTauHiGapLo", pts(svt[svt.pool_tau == 0.4].gap_mean.min()), ".1f", "cells_synth.csv.gz random naive n=200 K=32, pool_tau = 0.4: min over pools, points")
put("SynthTauHiGapHi", pts(svt[svt.pool_tau == 0.4].gap_mean.max()), ".1f", "same, max")
put("SynthNConfigs", int(cs.pool.nunique()), "d", "cells_synth.csv.gz: number of synthetic pools")
put("SynthNCells", int(len(cs[(cs.protocol == 'naive') & (cs.search_proc != 'adaptive')])), ",d", "cells_synth.csv.gz naive rows with search_proc random or sh: cells of the synthetic grid")
put("SynthNRep", int(cs.n_reps.iloc[0]), ",d", "cells_synth.csv.gz n_reps")

# ================================================================ E3: laws
for arm, sub, tag in [("real", "proc=random", "RealRand"), ("real", "proc=adaptive", "RealAdapt"), ("synth", "proc=random", "SynthRand"), ("synth", "proc=adaptive", "SynthAdapt")]:
    pe = rd(f"pred_err_{arm}.csv")
    for matched in (False, True):
        m = ""
        d = pe[(pe.subset == sub) & (pe.matched_with_tt == matched)]
        if not matched: put(f"Cells{tag}{m}", int(d.cells.iloc[0]), ",d", f"pred_err_{arm}.csv subset '{sub}', matched_with_tt={matched}: cells")
        for pr, nm in [("pred_iid", "Iid"), ("pred_keff", "Keff"), ("pred_kspread", "Kspread"), ("pred_tt", "TT"), ("pred_keff_lopo", "Lopo")]:
            if matched and pr != "pred_tt": continue
            r = d[d.predictor == pr]
            if len(r) == 0: continue
            r = r.iloc[0]
            put(f"MAE{tag}{m}{nm}", pts(r.mae), ".2f", f"pred_err_{arm}.csv subset '{sub}', matched_with_tt={matched}, {pr}: mean |predicted - realised mean gap| over cells, points")
            if nm in ("Iid", "Kspread", "TT", "Lopo"):
                put(f"Diff{tag}{m}{nm}", pts(r.mae_minus_keff), ".2f", f"same: mean(|err_{pr}| - |err_keff|) over cells, points (positive = K_eff law better)")
                put(f"DiffLo{tag}{m}{nm}", pts(r.diff_lo), ".2f", "same, lower end of the paired bootstrap 95% interval")
                put(f"DiffHi{tag}{m}{nm}", pts(r.diff_hi), ".2f", "same, upper end")
                put(f"Wins{tag}{m}{nm}", 100 * r.keff_wins_share, ".0f", f"same: percent of cells where the K_eff law has the smaller error than {pr}")
for pool in "AB":
    q = pr_[(pr_.search_proc == "random") & (pr_.pool == pool) & (pr_.K >= 8)]
    put(f"RatioKeff{pool}", float(np.median(q.pred_keff / q.gap)), ".2f", f"predictors_real.csv pool {pool} random K>=8: median over cells of pred_keff/gap")
    put(f"RatioIid{pool}", float(np.median(q.pred_iid / q.gap)), ".1f", f"same for pred_iid/gap")
    put(f"RatioTT{pool}", float(np.median(q.pred_tt / q.gap)), ".1f", f"same for pred_tt/gap")
    put(f"KeffLo{pool}", q.K_eff.min(), ".1f", f"predictors_real.csv pool {pool} random K>=8: min of the cell-mean trace K_eff")
    put(f"KeffHi{pool}", q.K_eff.max(), ".1f", f"same, max")
# post hoc item-centred law (DESIGN section 16): pred_err_ic_real.csv, real pools A,B,C, cells where all five predictors exist
ic = rd("pred_err_ic_real.csv"); ic = ic[(ic.subset == "real pools A,B,C") & ic.matched_with_tt]
put("IcCells", int(ic.cells.iloc[0]), "d", "pred_err_ic_real.csv real pools A,B,C, cells where all five predictors exist")
_pr = rd("predictors_real.csv"); _pr = _pr[_pr.pool.isin(list("ABC")) & _pr.pred_tt.notna() & _pr.pred_keff_ic_idio.notna()]
assert len(_pr) == int(ic.cells.iloc[0])
put("IcCellsRand", int((_pr.search_proc == "random").sum()), "d", "predictors_real.csv pools A,B,C, all five predictors defined, random search: cells (same population as IcCells)")
put("IcCellsAdapt", int((_pr.search_proc == "adaptive").sum()), "d", "same, adaptive search")
put("IcKMin", int(_pr.K.min()), "d", "same population: smallest K")
for pr, nm in [("pred_keff", "Keff"), ("pred_keff_ic", "Ic"), ("pred_keff_ic_idio", "Idio"), ("pred_tt", "TT"), ("pred_iid", "Iid")]:
    r = ic[(ic.predictor == pr) & (ic.ref == "pred_keff")].iloc[0]
    put(f"IcMAE{nm}", pts(r.mae), ".2f", f"pred_err_ic_real.csv {pr}: mean |predicted - realised mean gap| over those cells, points")
for pr, nm in [("pred_keff_ic", "Ic"), ("pred_keff_ic_idio", "Idio")]:
    r = ic[(ic.predictor == pr) & (ic.ref == "pred_keff")].iloc[0]
    put(f"IcDiff{nm}Keff", pts(r.mae_minus_ref), ".2f", f"same: mean(|err_{pr}| - |err_pred_keff|), points (negative = {pr} better)")
    put(f"IcDiffLo{nm}Keff", pts(r.diff_lo), ".2f", "same, lower end of the paired bootstrap 95% interval")
    put(f"IcDiffHi{nm}Keff", pts(r.diff_hi), ".2f", "same, upper end")
r = ic[(ic.predictor == "pred_tt") & (ic.ref == "pred_keff_ic_idio")].iloc[0]
put("IcDiffTTIdio", pts(r.mae_minus_ref), ".2f", "same: mean(|err_pred_tt| - |err_pred_keff_ic_idio|), points (positive = idio law better)")
put("IcDiffLoTTIdio", pts(r.diff_lo), ".2f", "same, lower end of the paired bootstrap 95% interval")
put("IcDiffHiTTIdio", pts(r.diff_hi), ".2f", "same, upper end")
for pool in "AB":
    q = pr_[(pr_.search_proc == "random") & (pr_.pool == pool) & (pr_.K >= 8)]
    put(f"IcKeff{pool}", q.Keff_ic.mean(), ".1f", f"predictors_real.csv pool {pool} random K>=8: mean over cells of the item-centred K_eff (Keff_ic)")
    put(f"IcRatioIdio{pool}", float(np.median(q.pred_keff_ic_idio / q.gap)), ".2f", f"same: median over cells of pred_keff_ic_idio/gap")
    put(f"IcRatioIc{pool}", float(np.median(q.pred_keff_ic / q.gap)), ".1f", f"same: median over cells of pred_keff_ic/gap")
# the same law on the synthetic arm (the held-out check fixed in DESIGN section 16): pred_err_ic_synth.csv, random and adaptive cells where all predictors exist
ics = rd("pred_err_ic_synth.csv"); ics = ics[(ics.subset == "all") & ics.matched_with_tt]
put("IcSCells", int(ics.cells.iloc[0]), "d", "pred_err_ic_synth.csv subset all, cells (random and adaptive search) where the trace predictors exist")
_ps = rd("predictors_synth.csv"); _ps = _ps[_ps.pred_tt.notna() & _ps.pred_keff_ic_idio.notna()]
assert len(_ps) == int(ics.cells.iloc[0])
put("IcSCellsRand", int((_ps.search_proc == "random").sum()), "d", "predictors_synth.csv all five predictors defined, random search: cells (same population as IcSCells)")
put("IcSCellsAdapt", int((_ps.search_proc == "adaptive").sum()), "d", "same, adaptive search")
put("IcSKMin", int(_ps.K.min()), "d", "same population: smallest K")
for pr, nm in [("pred_keff", "Keff"), ("pred_keff_ic", "Ic"), ("pred_keff_ic_idio", "Idio"), ("pred_tt", "TT"), ("pred_iid", "Iid")]:
    r = ics[(ics.predictor == pr) & (ics.ref == "pred_keff")].iloc[0]
    put(f"IcSMAE{nm}", pts(r.mae), ".2f", f"pred_err_ic_synth.csv {pr}: mean |predicted - realised mean gap| over those cells, points")
for pr, nm in [("pred_keff_ic", "Ic"), ("pred_keff_ic_idio", "Idio")]:
    r = ics[(ics.predictor == pr) & (ics.ref == "pred_keff")].iloc[0]
    put(f"IcSDiff{nm}Keff", pts(r.mae_minus_ref), ".2f", f"same: mean(|err_{pr}| - |err_pred_keff|), points (negative = {pr} better)")
    put(f"IcSDiffLo{nm}Keff", pts(r.diff_lo), ".2f", "same, lower end of the paired bootstrap 95% interval")
    put(f"IcSDiffHi{nm}Keff", pts(r.diff_hi), ".2f", "same, upper end")
_q = sp[(sp.search_proc == "random") & (sp.K >= 8)]
for col, nm in [("pred_keff", "Keff"), ("pred_keff_ic", "Ic"), ("pred_keff_ic_idio", "Idio")]:
    put(f"IcSRatio{nm}", float(np.median(_q[col] / _q.gap)), ".2f", f"predictors_synth.csv random K>=8: median over cells of {col}/gap")
q = pr_[(pr_.search_proc == "random") & pr_.pool.isin(["A", "B", "C"])]
put("RealNCellsRandom", int(len(q)), "d", "predictors_real.csv, pools A,B,C random: cells")

# ================================================================ E5: conclusions
cc = rd("conclusions_real.csv.gz")
cc = cc[(cc.design == "indep") & (cc.delta == 0.01)]
CODE = {"tuned_vs_untuned": "TU", "unequal_budget": "UB", "tuned_small_vs_untuned": "TS", "optimizer_sh_vs_random": "OS"}
Kpair = {16: 4, 64: 8}
for comp, cd in CODE.items():
    for Kb, Ks in Kpair.items():
        for pool in ("A", "B", "C", "A0", "B0"):
            for n in NS:
                for rep, rc in (("naive", "N"), ("holdout30", "H")):
                    r = one(cc, comparison=comp, K_big=Kb, K_small=Ks, pool=pool, n=n, report=rep)
                    b = f"{cd}{pool}{rc}N{n}Kb{Kb}"
                    put("Rep" + b, pts(r.mean_reported), ".1f", f"conclusions_real.csv.gz {comp}, K_big={Kb}, K_small={Ks}, pool {pool}, n={n}, report={rep}, independent draws: mean reported A-B, points")
                    put("True" + b, pts(r.mean_true), ".1f", "same: mean A-B on the fresh set, points")
                    put("Claim" + b, 100 * r.claim_rate, ".0f", "same: percent of replicates with reported A-B >= 1 point")
                    put("FGC" + b, 100 * r.false_given_claim, ".0f", "same: percent of those claims whose true A-B is < 1 point")
put("ConcNReps", int(cc.n_reps.iloc[0]), ",d", "conclusions_real.csv.gz n_reps")
put("ConcDelta", 1, "d", "margin delta of the claim rule, points (conclusions_real.csv.gz delta = 0.01)")

# ================================================================ E6/E7/E8: protocols
POST = ["naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "eb", "ladder", "tt"]
ALLP = POST + ["holdout", "crossfit"]
for pool in "ABC":
    d0 = cr[(cr.pool == pool) & (cr.search_proc == "random") & (cr.alpha == 0.10)]
    for P in ALLP:
        dd = d0[d0.protocol == P]
        if dd.empty: continue
        r = one(dd, n=200, K=32)
        tag = f"{pool}{P}"
        put(f"Bias{tag}", pts(r.bias), ".1f", f"cells_real.csv.gz pool {pool}, random, n=200, K=32, alpha 0.10, {P}: mean of (point - fresh accuracy of the deployed config), points")
        put(f"RMSE{tag}", pts(r.rmse), ".1f", "same: root mean squared error, points")
        if not np.isnan(r.coverage2):
            put(f"Cov{tag}", 100 * r.coverage2, ".0f", "same: percent coverage of the nominal 90% two-sided interval")
            put(f"CovLo{tag}", 100 * r.cov2_lo, ".0f", "same: lower end of the Wilson 95% interval of that percentage")
            put(f"CovHi{tag}", 100 * r.cov2_hi, ".0f", "same: upper end")
            put(f"Cov1{tag}", 100 * r.coverage1, ".0f", "same: percent coverage of the nominal 90% one-sided lower bound")
            put(f"Width{tag}", pts(r.width_mean), ".1f", "same: mean width of the two-sided interval, points")
        put(f"Dep{tag}", pts(r.deployed_theta), ".1f", "same: mean fresh accuracy of the deployed config, points")
    # pooled over the main grid
    for P in ("naive", "bonferroni", "maxt", "akm_cond", "akm_hybrid", "eb", "holdout", "crossfit"):
        dd = d0[(d0.protocol == P)]
        put(f"CovAll{pool}{P}", 100 * dd.coverage2.mean(), ".0f", f"cells_real.csv.gz pool {pool}, random, alpha 0.10, {P}: unweighted mean of the cell coverages over the {len(dd)} cells (n x K), percent")
        put(f"CovMin{pool}{P}", 100 * dd.coverage2.min(), ".0f", "same: smallest cell coverage")
        put(f"CovMax{pool}{P}", 100 * dd.coverage2.max(), ".0f", "same: largest cell coverage")
        put(f"Cov1All{pool}{P}", 100 * dd.coverage1.mean(), ".0f", "same, one-sided lower bound: mean of cell coverages")
put("NCellsPoolRandom", int(len(cr[(cr.pool == "C") & (cr.search_proc == "random") & (cr.protocol == "naive")])), "d", "cells_real.csv.gz pool C random naive: cells")
put("ReplicatesHead", int(rd("cells_real_head.csv.gz").n_reps.max()), ",d", "cells_real_head.csv.gz n_reps")
# coverage by K and n, pool C
d0 = cr[(cr.pool == "C") & (cr.search_proc == "random") & (cr.alpha == 0.10)]
for P in ("naive", "maxt", "akm_hybrid", "holdout", "crossfit"):
    for K in KS:
        put(f"CovCK{P}{K}", 100 * d0[(d0.protocol == P) & (d0.K == K)].coverage2.mean(), ".0f", f"cells_real.csv.gz pool C random alpha 0.10 {P}: mean over n of cell coverage at K={K}, percent")
    for n in NS:
        put(f"CovCN{P}{n}", 100 * d0[(d0.protocol == P) & (d0.n == n)].coverage2.mean(), ".0f", f"same: mean over K at n={n}, percent")
for P in ("naive", "maxt", "akm_hybrid"):
    put(f"Cov1AllC{P}K32N200", 100 * one(d0[d0.protocol == P], n=200, K=32).coverage1, ".0f", f"pool C n=200 K=32 {P}: one-sided coverage, percent")
# headline cells (5,000 replicates), alpha 0.05 and 0.10
ch = rd("cells_real_head.csv.gz")
for pool in "AB":
    for K in (8, 32):
        for P in ("naive", "maxt", "akm_hybrid", "holdout"):
            for a in (0.05, 0.10):
                r = one(ch, pool=pool, n=200, K=K, protocol=P, alpha=a)
                put(f"Head{pool}K{K}{P}a{int(round(100 * a))}", 100 * r.coverage2, ".1f", f"cells_real_head.csv.gz pool {pool}, random, n=200, K={K}, {P}, alpha={a}, {int(r.n_reps)} replicates: coverage of the two-sided interval, percent")
# truth-set bootstrap
tb = rd("truthboot_real.csv.gz")
tb = tb[tb.protocol.isin(["naive", "maxt", "akm_cond", "akm_hybrid", "holdout", "crossfit", "bonferroni"])]
dl = (tb.coverage2_T_bootstrap - tb.coverage2_full_T)
for P_, g_ in tb.assign(d=dl).groupby("protocol"):
    put(f"TBMean{P_}", 100 * g_.d.mean(), ".1f", f"truthboot_real.csv.gz {P_}: mean over cells of (coverage with T resampled - coverage on T), percentage points")
    put(f"TBMin{P_}", 100 * g_.d.min(), ".1f", "same: smallest over cells")
put("TBCells", int(len(tb[tb.protocol == "maxt"])), "d", "truthboot_real.csv.gz: cells per protocol")
put("TBResamples", 200, "d", "SCHEMA.md: resamples of T in truthboot_real.csv.gz")
put("TruthBootMinDiff", 100 * dl.min(), ".1f", "truthboot_real.csv.gz, protocols naive...crossfit: smallest (coverage with T resampled - coverage on T), percentage points")
put("TruthBootMaxDiff", 100 * dl.max(), ".1f", "same: largest")
put("TruthBootMeanDiff", 100 * dl.mean(), ".1f", "same: mean")
# search procedures other than random
for src, df, pools in (("Real", cr[cr.alpha == 0.10], ["A", "B"]), ("Synth", cs, [None])):
    for proc in ("sh", "adaptive", "random"):
        for P in ("naive", "bonferroni", "maxt", "akm_hybrid", "holdout", "crossfit"):
            dd = df[(df.search_proc == proc) & (df.protocol == P)]
            if pools[0] is not None: dd = dd[dd.pool.isin(pools)]
            if dd.empty: continue
            put(f"Cov{src}{proc}{P}", 100 * dd.coverage2.mean(), ".0f", f"cells_{src.lower()}.csv.gz {proc}, {P}, pools {pools}: mean cell coverage, percent, over {len(dd)} cells")
            put(f"Cov1{src}{proc}{P}", 100 * dd.coverage1.mean(), ".0f", f"same, one-sided lower bound, percent")
            put(f"NCells{src}{proc}{P}", len(dd), "d", "same: number of cells")
# E7: matched questions
for pool in "ABC":
    d0 = cr[(cr.pool == pool) & (cr.search_proc == "random") & (cr.alpha == 0.10) & (cr.K == 32)]
    for n in (50, 200, 800):
        for P in ("naive", "maxt", "holdout", "crossfit", "tt", "eb", "akm_hybrid"):
            r = one(d0[d0.protocol == P], n=n)
            put(f"E7RMSE{pool}{P}N{n}", pts(r.rmse), ".1f", f"cells_real.csv.gz pool {pool} random K=32 alpha 0.10 {P} n={n}: RMSE, points")
        h = one(d0[d0.protocol == "holdout"], n=n); nv_ = one(d0[d0.protocol == "naive"], n=n)
        put(f"E7DepLoss{pool}N{n}", pts(nv_.deployed_theta - h.deployed_theta), ".1f", f"same: fresh accuracy of the winner of the full search minus that of the holdout's winner, points")
dC = cr[(cr.pool == "C") & (cr.search_proc == "random") & (cr.alpha == 0.10) & (cr.K == 32) & cr.protocol.isin(["naive", "maxt", "akm_hybrid", "holdout", "crossfit"])]
put("E7ThetaRange", pts(dC.deployed_theta.max() - dC.deployed_theta.min()), ".1f", "cells_real.csv.gz pool C random K=32 alpha 0.10, protocols naive, maxt, akm_hybrid, holdout, crossfit, all n: max minus min of deployed_theta, points (the vertical range of Fig. matched b)")
put("HoldoutFrac", 30, "d", "experiment.run_cell holdout_frac = 0.3: percent of the questions that report, 70 percent select")
# synthetic arm sizes
_sn = cs[cs.protocol == "naive"]
put("SynthNMax", int(_sn[_sn.search_proc != "adaptive"].n.max()), "d", "cells_synth.csv.gz naive rows, random and halving: largest n")
put("SynthAdaptNMax", int(_sn[_sn.search_proc == "adaptive"].n.max()), "d", "cells_synth.csv.gz naive rows, adaptive: largest n")
put("SynthAdaptKMin", int(_sn[_sn.search_proc == "adaptive"].K.min()), "d", "cells_synth.csv.gz naive rows, adaptive: smallest K")
put("SynthAdaptCells", int(len(cs[(cs.protocol == 'naive') & (cs.search_proc == 'adaptive')])), "d", "cells_synth.csv.gz naive adaptive rows")
put("RealCells", int(len(cr[(cr.protocol == 'naive') & cr.pool.isin(['A', 'B', 'C']) & (cr.search_proc != 'adaptive')])) + int(len(cr[(cr.protocol == 'naive') & (cr.search_proc == 'adaptive')])), "d", "cells_real.csv.gz naive rows of pools A,B,C (all search procedures)")

# ================================================================ controls
ct = json.load(open(os.path.join(RES, "controls.json")))
pos = pd.DataFrame(ct["positive"]); pos["ratio"] = pos.gap_mean / pos.gaussian_prediction
put("CtrlRatioLo", pos.ratio.min(), ".2f", "controls.json positive: min of gap_mean / gaussian_prediction")
put("CtrlRatioHi", pos.ratio.max(), ".2f", "controls.json positive: max")
put("CtrlNRep", int(pos.n_reps.iloc[0]), ",d", "controls.json positive n_reps")
nl = pd.DataFrame(ct["null_pool"])
for P in ("naive", "maxt", "akm_hybrid", "bonferroni", "holdout", "crossfit"):
    r = nl[(nl.protocol == P) & (nl.K == nl[nl.protocol == P].K.max())]
    if len(r) == 1:
        put(f"NullCov{P}", 100 * r.iloc[0].cov2, ".0f", f"controls.json null_pool {P}, K={int(r.iloc[0].K)}: coverage of the two-sided 90% interval, percent")
put("NullNRep", int(nl.n_reps.iloc[0]), ",d", "controls.json null_pool n_reps")

# synthetic conclusion arm: tuned vs untuned, independent draws, (K_small, K_big) = (8, 64), n = 200, mean over the pools of one tau
csy = rd("conclusions_synth.csv.gz")
csy = csy[(csy.design == "indep") & (csy.comparison == "tuned_vs_untuned") & (csy.n == 200) & (csy.K_big == 64) & (csy.delta == 0.01)]
for tau, tn in [(0.0, "0"), (0.15, "15"), (0.4, "40")]:
    for rep, rn in [("naive", "N"), ("holdout30", "H")]:
        g = csy[np.isclose(csy.pool_tau, tau) & (csy.report == rep)]
        d = f"conclusions_synth.csv.gz tuned_vs_untuned, indep, K=(8,64), n=200, pool tau={tau}, report={rep}, delta=1 pt: mean over {len(g)} pools"
        put(f"SynthTU{tn}{rn}Rep", pts(g.mean_reported.mean()), ".1f", d + " of the mean reported A-B, points")
        put(f"SynthTU{tn}{rn}True", pts(g.mean_true.mean()), ".1f", d + " of the mean true A-B, points")
        put(f"SynthTU{tn}{rn}Claim", 100 * g.claim_rate.mean(), ".0f", d + " of the claim rate, percent")
        put(f"SynthTU{tn}{rn}FGC", 100 * g.false_given_claim.mean(), ".0f", d + " of the false share of claims, percent")
put("SynthTUNPools", int(len(csy[(csy.pool_tau == 0.0) & (csy.report == "naive")])), "d", "same: number of synthetic pools with tau = 0")

# ================================================================ E9: real optimizers
dr = rd("dspy_runs.csv")
put("DspyRuns", len(dr), "d", "dspy_runs.csv rows")
put("DspySearchSets", int(dr.groupby(["n", "seed"]).ngroups), "d", "dspy_runs.csv distinct (n, seed): runs with the same pair share their search set")
put("DspyTruthM", int(dr.truth_m.iloc[0]), "d", "dspy_runs.csv truth_m")
put("DspyTruthSE", pts(dr.truth_se.mean()), ".1f", "dspy_runs.csv mean truth_se, points")
put("DspyMeanGap", pts(dr.gap.mean()), ".1f", "dspy_runs.csv: mean over the runs of reported - fresh, points")
put("DspyMeanGapSE", pts(dr.gap.std(ddof=1) / np.sqrt(len(dr))), ".1f", "same: SD/sqrt(runs), points (runs are not independent: see DspySearchSets)")
put("DspyMeanSim", pts(dr.sim_gap_mean.mean()), ".1f", "dspy_runs.csv: mean over the runs of the matched simulated mean gap, points")
put("DspyInRange", int(dr.gap_in_sim_range.sum()), "d", "dspy_runs.csv: runs whose gap lies inside the simulated 2.5-97.5 percentile range")
put("DspyOutRange", int(len(dr) - dr.gap_in_sim_range.sum()), "d", "dspy_runs.csv: runs outside it")
put("DspyRepImp", pts(dr.reported_improvement.mean()), ".1f", "dspy_runs.csv: mean over runs of (winner - untuned program) on the search items, points")
put("DspyTrueImp", pts(dr.true_improvement.mean()), ".1f", "dspy_runs.csv: mean over runs of (winner - untuned program) on the fresh items, points")
put("DspyTrueImpSE", pts(dr.true_improvement.std(ddof=1) / np.sqrt(len(dr))), ".1f", "same: SD/sqrt(runs), points")
put("DspyRepImpMin", pts(dr.reported_improvement.min()), ".0f", "dspy_runs.csv: smallest reported improvement over runs")
put("DspyRepImpMax", pts(dr.reported_improvement.max()), ".0f", "same: largest")
put("DspyImpPos", int((dr.true_improvement > 0).sum()), "d", "dspy_runs.csv: runs with a positive fresh improvement")
put("DspyImpNeg", int((dr.true_improvement < 0).sum()), "d", "same: negative")
put("DspyImpZero", int((dr.true_improvement == 0).sum()), "d", "same: exactly zero")
put("DspyImpOver2SE", int((dr.true_improvement > 2 * dr.true_improvement_se).sum()), "d", "dspy_runs.csv: runs whose fresh improvement exceeds twice its standard error (true_improvement_se)")
g2 = dr[(dr.n == 100) & (dr.seed == 2)]
put("DspySeedTwoGapLo", pts(g2.gap.min()), ".0f", "dspy_runs.csv, n=100, seed 2: smallest gap over the settings, points")
put("DspySeedTwoGapHi", pts(g2.gap.max()), ".0f", "same: largest")
put("DspySeedTwoN", len(g2), "d", "same: runs")
put("DspyUntunedSearchGap", pts((g2.untuned_search - g2.untuned_truth).mean()), ".0f", "dspy_runs.csv, n=100, seed 2: untuned program's accuracy on the search items minus on the fresh items, mean over the runs, points")
b = dr[dr.trace_maxt_lo1.notna()]
put("DspyBoundRuns", len(b), "d", "dspy_runs.csv: runs with a complete trace (max-t bound defined)")
put("DspyMaxtFail", int((b.truth_ge_maxt_lo1 == 0).sum()), "d", "same: runs where the fresh accuracy is below the max-t one-sided 90% lower bound")
put("DspyAkmFail", int((b.truth_ge_akm_lo1 == 0).sum()), "d", "same: below the AKM bound")
put("DspyCpuHours", dr.compute_cpu_s.sum() / 3600, ",.0f", "dspy_runs.csv: sum of compute_cpu_s (wall-clock seconds x threads) in CPU-hours")
put("DspyBFSRSGap", pts(dr[dr.optimizer.str.startswith("Boot") & (dr.train_eq_val == 0)].gap.mean()), ".1f", "dspy_runs.csv BootstrapFewShotWithRandomSearch without leakage: mean gap, points")
put("DspyMiproGap", pts(dr[dr.optimizer == "MIPROv2"].gap.mean()), ".1f", "dspy_runs.csv MIPROv2: mean gap, points")
put("DspyLeakGap", pts(dr[dr.train_eq_val == 1].gap.mean()), ".1f", "dspy_runs.csv leakage variant: mean gap, points")

# ================================================================ compute log (code/README.md, "Compute actually used": the measured figures of the experiment role)
rm = open(os.path.join(HERE, "..", "..", "code", "README.md")).read()
def rx(pat):
    m = re.search(pat, rm); assert m, pat; return m.group(1)
put("CompMatrixShardHours", float(rx(r"delivered shards took ([\d.]+) shard-hours")), ".1f", "code/README.md compute log: wall hours summed over the 160 matrix shards")
put("CompMatrixThreadHours", float(rx(r"about (\d+) thread-hours")), ",.0f", "code/README.md: the same in thread-hours (4 threads per shard)")
put("CompMatrixLostShards", int(rx(r"first launch lost (\d+) of the 160 shards")), "d", "code/README.md: shards lost on the cluster and rerun")
put("CompGridWallS", int(rx(r"248 cells x 1,000 replicates, all protocols\): 16 shards, (\d+) s wall")), "d", "code/README.md: wall seconds of the real-arm main grid on the cluster (16 processes)")
put("CompGridCpuH", float(rx(r"16 shard times sum to ([\d,]+) s").replace(",", "")) / 3600, ".1f", "code/README.md: sum of the 16 shard process times of the real-arm main grid, in CPU-hours (one process per shard)")
put("CompUntunedBaseHours", float(rx(r"plus ([\d.]+) CPU-hours for the untuned base run")), ".1f", "code/README.md: CPU-hours of the untuned base run on the 800 DSPy truth items")
put("CompTaskNoteHours", int(rx(r"estimate in the task's resource note \((\d+) CPU-hours")), "d", "code/README.md: CPU-hours of the task's resource-note estimate")

# ================================================================ write
os.makedirs(OUT, exist_ok=True)
put("LadderEtaN200", 100 * 200 ** (-1 / 3), ".0f", "protocols.ladder: rounding step eta = n^(-1/3) at n = 200, points")
# pool B filter (code/README.md, code/DESIGN.md)
dg = open(os.path.join(HERE, "..", "..", "code", "DESIGN.md")).read()
m_ = re.search(r"\((\d+) passed, first 80 kept\)", dg); assert m_
put("PoolBFilterOrig", int(m_.group(1)), "d", "code/DESIGN.md section 1: number of raw proposals that passed the filter in the original (inline) run")
put("PoolBFilterRecon", int(rx(r"it gives (\d+)\)")), "d", "code/README.md: number that passes in the reconstruction src/filter_pool_b.py")

with open(os.path.join(OUT, "numbers.tex"), "w") as f:
    f.write("% written by paper/tools/make_numbers.py from results/: do not edit\n")
    for k, (v, _) in LOG.items():
        f.write("\\expandafter\\def\\csname %s\\endcsname{%s}\n" % (k, v))
with open(os.path.join(OUT, "numbers_log.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["macro", "value", "definition"])
    for k, (v, why) in LOG.items(): w.writerow([k, v, why])
print(len(LOG), "macros")

