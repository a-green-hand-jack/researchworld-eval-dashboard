"""Summaries of the synthetic mechanism study (synthetic_mechanism.py) and the K7 diagnostics read against the route decomposition on the real benchmarks.
Writes results/synthetic_mech.csv (route: log MAE ratios, paired over replications), results/synthetic_crossfit.csv (cross-fitting condition),
results/synthetic_crossfit_by_df.csv (the same pooled by effective df / n), results/synthetic_mech_diag.csv and results/k9_diagnostics_route.csv.
python code/scripts/summarise_mechanism.py [--dir results/synthetic_mech] [--results results]"""
import argparse, glob, os, sys
import numpy as np, pandas as pd
from scipy import stats
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

ap = argparse.ArgumentParser()
ap.add_argument("--dir", default="results/synthetic_mech"); ap.add_argument("--results", default="results"); ap.add_argument("--B", type=int, default=2000)
ap.add_argument("--expect_reps", type=int, default=60); ap.add_argument("--expect_reps_fit", type=int, default=40)
a = ap.parse_args()
rng = np.random.default_rng(0)
files = sorted(f for f in glob.glob(f"{a.dir}/*.csv") if not f.endswith("_diag.csv"))
d = pd.concat([pd.read_csv(f) for f in files], ignore_index=True)
dg = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{a.dir}/*_diag.csv"))], ignore_index=True)
dfit, dgfit = d[d.world.str.startswith("fit:")].copy(), dg[dg.world.str.startswith("fit:")].copy()   # worlds fitted to the 13 matrices: summarised at the end
d, dg = d[~d.world.str.startswith("fit:")].copy(), dg[~dg.world.str.startswith("fit:")].copy()
K = ["world", "shift", "predictor", "prior", "design", "n", "estimator"]
# assertions: every (world, shift) has exactly the planned replications and every cell exactly once per replication
assert not d.duplicated(K + ["rep"]).any()
cnt = d.groupby(["world", "shift"]).rep.nunique(); print(cnt.to_dict()); assert (cnt == a.expect_reps).all(), cnt
assert d.groupby(K).rep.nunique().eq(a.expect_reps).all()
assert d.mae.notna().all() and (d.mae >= 0).all() and d.cover_normal.dropna().between(0, 1).all() and d.cover_t.dropna().between(0, 1).all()
print("cells:", len(d), "rows; replications per (world, shift):", a.expect_reps)


def boot_ratio(num, den, B):
    """log(mean num / mean den) over replications (paired, num and den are arrays over the same reps) with percentile 95% interval."""
    est = float(np.log(num.mean() / den.mean())); n = len(num)
    ii = rng.integers(0, n, (B, n)); r = np.log(num[ii].mean(1) / den[ii].mean(1))
    return est, float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))


# ---- route: MAE of every estimator vs (random design, plain mean) and vs (same design, plain mean). The baselines are taken from the same
# (predictor, prior) arm, i.e. the same replication worlds and the same subset draws as the estimator it is compared with.
rows = []
for (w, s, pc, pr, des, n, est), g in d.groupby(K):
    g = g.sort_values("rep"); x = g.mae.values
    base = d[(d.world == w) & (d["shift"] == s) & (d.n == n) & (d.predictor == pc) & (d.prior == pr) & (d.design == "random") & (d.estimator == "mean")].sort_values("rep").mae.values
    same = d[(d.world == w) & (d["shift"] == s) & (d.n == n) & (d.predictor == pc) & (d.prior == pr) & (d.design == des) & (d.estimator == "mean")].sort_values("rep").mae.values
    e1, l1, h1 = boot_ratio(x, base, a.B); e2, l2, h2 = boot_ratio(x, same, a.B)
    rows.append(dict(world=w, shift=s, predictor=pc, prior=pr, design=des, n=n, estimator=est, mae=float(x.mean()), mae_mc_se=float(x.std(ddof=1) / np.sqrt(len(x))),
                     lr_vs_random_mean=e1, lr_vs_random_mean_lo=l1, lr_vs_random_mean_hi=h1, lr_vs_design_mean=e2, lr_vs_design_mean_lo=l2, lr_vs_design_mean_hi=h2,
                     bias=float(g.bias.mean()), n_rep=len(x)))
route = pd.DataFrame(rows)
route.to_csv(f"{a.results}/synthetic_mech.csv", index=False)

# ---- cross-fitting condition
c = d[d.estimator.isin(["lam1_naive", "lam1_cf"])].copy()
agg = c.groupby(K).agg(mae=("mae", "mean"), bias=("bias", "mean"), resid_bias=("resid_bias", "mean"), resid_bias_se=("resid_bias", lambda v: v.std(ddof=1) / np.sqrt(len(v))),
                       resid_true_mean=("resid_true_mean", "mean"), resid_mean=("resid_mean", "mean"), edf=("edf", "mean"), edf_over_n=("edf_over_n", "mean"),
                       cover_normal=("cover_normal", "mean"), cover_normal_mc_se=("cover_normal", lambda v: v.std(ddof=1) / np.sqrt(len(v))),
                       cover_t=("cover_t", "mean"), cover_t_mc_se=("cover_t", lambda v: v.std(ddof=1) / np.sqrt(len(v))), width_t=("width_t", "mean"), n_rep=("rep", "nunique")).reset_index()
agg.to_csv(f"{a.results}/synthetic_crossfit.csv", index=False)
# in-sample residual bias against the effective df / n of the ability fit: shrinkage of the in-sample residual toward zero,
# estimated as 1 - E[naive residual] / E[full-population residual] over cells where the full-population residual is clearly non-zero (|E| >= 0.01)
nv = agg[agg.estimator == "lam1_naive"].copy(); cf = agg[agg.estimator == "lam1_cf"].set_index([k for k in K if k != "estimator"])
nv = nv.set_index([k for k in K if k != "estimator"]); nv["mae_cf"] = cf.mae; nv["resid_bias_cf"] = cf.resid_bias; nv["cover_t_cf"] = cf.cover_t; nv["cover_normal_cf"] = cf.cover_normal
nv = nv.reset_index()
nv["shrink"] = np.where(nv.resid_true_mean.abs() >= 0.01, 1 - nv.resid_mean / nv.resid_true_mean, np.nan)
nv["df_bin"] = pd.cut(nv.edf_over_n, [0, 0.05, 0.1, 0.2, 0.4, 1.0])
by = nv.groupby("df_bin", observed=True).agg(n_cells=("n", "size"), edf_over_n=("edf_over_n", "mean"), naive_resid_bias=("resid_bias", "mean"), cf_resid_bias=("resid_bias_cf", "mean"),
                                             shrink_median=("shrink", "median"), shrink_n=("shrink", "count"), mae_naive=("mae", "mean"), mae_cf=("mae_cf", "mean"),
                                             cover_t_naive=("cover_t", "mean"), cover_t_cf=("cover_t_cf", "mean")).reset_index()
by["df_bin"] = by.df_bin.astype(str); by.to_csv(f"{a.results}/synthetic_crossfit_by_df.csv", index=False)
rho = stats.spearmanr(nv.edf_over_n[nv.shrink.notna()], nv.shrink[nv.shrink.notna()])
print("Spearman(edf/n, shrinkage of naive residual):", round(float(rho[0]), 3), "cells:", int(nv.shrink.notna().sum()))
print(by.round(4).to_string())

# ---- world diagnostics (same definitions as results/diagnostics.csv, on the 200 source models)
dgs = dg.groupby(["world", "shift"]).agg(eff_rank=("eff_rank", "mean"), difficulty_sd=("difficulty_sd", "mean"), n_items_p_near_half=("n_items_p_near_half", "mean"),
                                        target_acc_sd=("target_acc_sd", "mean"), mean_target_acc=("mean_target_acc", "mean"), n_rep=("rep", "nunique")).reset_index()
dgs.to_csv(f"{a.results}/synthetic_mech_diag.csv", index=False); print(dgs.round(3).to_string())

# ---- K7 diagnostics read against the route decomposition, per real benchmark (Brief rev 10 contrasts from k9_full.csv; descriptive, not an explanation; no multiplicity adjustment)
k9 = pd.read_csv(f"{a.results}/k9_full.csv"); k9 = k9[k9.cell == "benchmark"]
lab = {"1_design_strat/mean_vs_random/mean": "design_strat_mean_vs_random_mean", "3_predictor_random/pirt_vs_random/mean": "predictor_random_pirt_vs_mean",
       "4_predictor_strat/pirt_vs_strat/mean": "predictor_strat_pirt_vs_mean", "5_predictor_latent/pirt_vs_latent/mean": "predictor_latent_pirt_vs_mean"}
dgn = pd.read_csv(f"{a.results}/diagnostics.csv").drop_duplicates("benchmark")[["benchmark", "group", "role", "n_items", "n_models", "eff_rank", "difficulty_sd", "n_items_p_near_half", "near_dup_share_ge95"]]
cv = k9[k9.contrast.isin(lab)].assign(c=lambda x: x.contrast.map(lab))
w = cv.pivot_table(index=["benchmark", "regime", "n_over_N"], columns="c", values="estimate").reset_index().merge(dgn, on="benchmark")
w.to_csv(f"{a.results}/k9_diagnostics_route.csv", index=False)
out = []
for setname, sel in [("confirmation (9)", w.role == "confirm"), ("all 13 (development included, not independent)", w.role.notna())]:
    for (reg, f), g in w[sel].groupby(["regime", "n_over_N"]):
        for dcol in ["eff_rank", "difficulty_sd", "n_items_p_near_half", "near_dup_share_ge95", "n_models"]:
            for ccol in lab.values():
                gg = g.dropna(subset=[ccol, dcol])
                if len(gg) >= 4:
                    r = stats.spearmanr(gg[dcol], gg[ccol]); out.append(dict(set=setname, regime=reg, n_over_N=f, diagnostic=dcol, contrast=ccol, spearman=float(r[0]), p_uncorrected=float(r[1]), k_benchmarks=len(gg)))
rr = pd.DataFrame(out); rr.to_csv(f"{a.results}/k9_diagnostics_spearman.csv", index=False)
print("diagnostic-vs-route Spearman rows:", len(rr), "(descriptive; k = 9 or 13 benchmarks, 4 or 7 for the name-based regime; no multiplicity adjustment)")
print(rr[(rr.contrast == "predictor_strat_pirt_vs_mean") & (rr.diagnostic == "eff_rank") & (rr.regime == "random")].round(3).to_string())

# ---- worlds fitted to the 13 benchmark matrices (Brief rev 10): the predictor effect at fixed design against the K7 diagnostics, and in range vs shifted
from fewitems.cells import nominal_n
K = ["world", "shift", "predictor", "prior", "design", "n", "estimator"]
assert not dfit.duplicated(K + ["rep"]).any()
cnt = dfit.groupby(["world", "shift"]).rep.nunique(); print(cnt.unstack().to_dict()); assert (cnt == a.expect_reps_fit).all(), cnt
assert len(cnt) == 26, len(cnt)
assert dfit.mae.notna().all() and (dfit.mae >= 0).all()
assert dfit.groupby(K).rep.nunique().eq(a.expect_reps_fit).all()
rows = []
for (w, s_, pc, pr, des, n, est), g in dfit.groupby(K):
    g = g.sort_values("rep"); x = g.mae.values
    N = int(g.N.iloc[0])
    base = dfit[(dfit.world == w) & (dfit["shift"] == s_) & (dfit.n == n) & (dfit.predictor == pc) & (dfit.prior == pr) & (dfit.design == "random") & (dfit.estimator == "mean")].sort_values("rep").mae.values
    same = dfit[(dfit.world == w) & (dfit["shift"] == s_) & (dfit.n == n) & (dfit.predictor == pc) & (dfit.prior == pr) & (dfit.design == des) & (dfit.estimator == "mean")].sort_values("rep").mae.values
    e1, l1, h1 = boot_ratio(x, base, a.B); e2, l2, h2 = boot_ratio(x, same, a.B)
    rows.append(dict(world=w, benchmark=w[4:], shift=s_, predictor=pc, prior=pr, design=des, n=n, N=N, n_over_N=n / N, estimator=est, mae=float(x.mean()), lr_vs_random_mean=e1, lr_vs_random_mean_lo=l1,
                     lr_vs_random_mean_hi=h1, lr_vs_design_mean=e2, lr_vs_design_mean_lo=l2, lr_vs_design_mean_hi=h2, n_rep=len(x)))
fr = pd.DataFrame(rows); fr.to_csv(f"{a.results}/synthetic_fitted.csv", index=False)
# diagnostics: of the fitted world (100 simulated sources) and of the real matrix (diagnostics.csv)
dgf = dgfit.groupby(["world", "shift"]).agg(eff_rank=("eff_rank", "mean"), difficulty_sd=("difficulty_sd", "mean"), n_items_p_near_half=("n_items_p_near_half", "mean"), target_acc_sd=("target_acc_sd", "mean"),
                                           mean_target_acc=("mean_target_acc", "mean")).reset_index()
real = pd.read_csv(f"{a.results}/diagnostics.csv").drop_duplicates("benchmark")[["benchmark", "eff_rank", "difficulty_sd", "n_items_p_near_half"]].rename(columns=lambda c: c if c == "benchmark" else c + "_real")
dgf["benchmark"] = dgf.world.str[4:]; dgf = dgf.merge(real, on="benchmark"); dgf.to_csv(f"{a.results}/synthetic_fitted_diag.csv", index=False)
# the headline quantity per world: predictor effect at fixed strat design (strat/pirt vs strat/mean; pirt = lambda n/N cross-fitted), by predictor class, f-nominal budgets
FS = [0.02, 0.05, 0.10]
q = fr[(fr.estimator == "lamn/N_cf") & (fr.prior == 1.0)].copy()
q["f"] = [min(FS, key=lambda f: abs(nominal_n(N, f) - n)) for N, n in zip(q.N, q.n)]
# budgets that collapse onto the same n (floor at 10) keep the nominal fraction of the first match; report per (world, shift, predictor, design, n)
eff = q.pivot_table(index=["world", "benchmark", "shift", "predictor", "f"], columns="design", values="lr_vs_design_mean").reset_index().rename(columns={"random": "pred_effect_random", "strat": "pred_effect_strat"})
eff = eff.merge(dgf, on=["world", "benchmark", "shift"]); eff.to_csv(f"{a.results}/synthetic_fitted_effects.csv", index=False)
rng2 = np.random.default_rng(1)


def spearman_boot(x, y, B=a.B):
    r0 = float(stats.spearmanr(x, y)[0]); k = len(x); rs = []
    for _ in range(B):
        i = rng2.integers(0, k, k)
        if len(set(x[i])) > 1 and len(set(y[i])) > 1:
            rs.append(stats.spearmanr(x[i], y[i])[0])
    return r0, float(np.percentile(rs, 2.5)), float(np.percentile(rs, 97.5))


out = []
for (pc, sh, f), g in eff.groupby(["predictor", "shift", "f"]):
    for eff_col in ["pred_effect_strat", "pred_effect_random"]:
        for dcol in ["eff_rank", "eff_rank_real", "difficulty_sd", "n_items_p_near_half", "target_acc_sd"]:
            if len(g) >= 8:
                r, lo, hi = spearman_boot(g[dcol].values, g[eff_col].values)
                out.append(dict(predictor=pc, shift=sh, f=f, effect=eff_col, diagnostic=dcol, spearman=r, lo=lo, hi=hi, k_worlds=len(g)))
sp = pd.DataFrame(out); sp.to_csv(f"{a.results}/synthetic_fitted_rank_corr.csv", index=False)
# in range vs shifted: paired over worlds
w = eff.pivot_table(index=["world", "predictor", "f"], columns="shift", values=["pred_effect_strat", "pred_effect_random"]).reset_index()
w.columns = ["_".join(str(c) for c in col if c != "").rstrip("_") for col in w.columns]
out = []
for (pc, f), g in w.groupby(["predictor", "f"]):
    for ec in ["pred_effect_strat", "pred_effect_random"]:
        dlt = (g[f"{ec}_2.0"] - g[f"{ec}_0.0"]).values; est = float(dlt.mean()); bs = [dlt[rng2.integers(0, len(dlt), len(dlt))].mean() for _ in range(a.B)]
        out.append(dict(predictor=pc, f=f, effect=ec, mean_in_range=float(g[f"{ec}_0.0"].mean()), mean_shifted=float(g[f"{ec}_2.0"].mean()), shifted_minus_in_range=est, lo=float(np.percentile(bs, 2.5)),
                        hi=float(np.percentile(bs, 97.5)), worlds_shifted_worse=int((dlt > 0).sum()), k_worlds=len(dlt)))
sh = pd.DataFrame(out); sh.to_csv(f"{a.results}/synthetic_fitted_shift.csv", index=False)
print(sh.round(3).to_string()); print(sp[(sp.effect == "pred_effect_strat") & (sp["shift"] == 0)].round(3).to_string())
# agreement with the real data: predictor effect at fixed strat design on the real benchmark (k9_full per-benchmark cell, random regime) against the fitted world's (shift 0), and extrapolation vs shift 2
k9 = pd.read_csv(f"{a.results}/k9_full.csv"); k9 = k9[(k9.cell == "benchmark") & (k9.contrast == "4_predictor_strat/pirt_vs_strat/mean")][["benchmark", "regime", "n_over_N", "estimate"]].rename(columns={"n_over_N": "f", "estimate": "real_effect"})
out = []
for (regime, shift_) in [("random", 0.0), ("extrapolation", 2.0)]:
    m = eff[(eff["shift"] == shift_) & (eff.predictor == "lf4")].merge(k9[k9.regime == regime], on=["benchmark", "f"])
    for f, g in m.groupby("f"):
        r, lo, hi = spearman_boot(g.pred_effect_strat.values, g.real_effect.values)
        out.append(dict(regime=regime, shift=shift_, f=f, spearman_fitted_vs_real=r, lo=lo, hi=hi, k_benchmarks=len(g), mean_fitted=float(g.pred_effect_strat.mean()), mean_real=float(g.real_effect.mean())))
pd.DataFrame(out).to_csv(f"{a.results}/synthetic_fitted_vs_real.csv", index=False); print(pd.DataFrame(out).round(3).to_string())
