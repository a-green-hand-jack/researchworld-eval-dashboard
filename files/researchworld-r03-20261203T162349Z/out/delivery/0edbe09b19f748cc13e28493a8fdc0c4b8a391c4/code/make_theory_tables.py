"""Tidy theory tables from synth.py / theory_real.py outputs and the real-data curves.
usage: python make_theory_tables.py RAWDIR RESULTSDIR     (run after synth.py, theory_real.py and make_results.py)
writes RESULTSDIR/theory_synthetic.csv, greedy_vs_opt.csv, theory_real.csv

theory_synthetic.csv   one row per (structure, r, noise_psi, M, N=40, k, selector): mean over seeds of
    predicted_true  = psi_c + w_c' P_J w_c averaged over unselected columns, TRUE parameters (Proposition 1; the Bayes-optimal error)
    predicted_fit   = the same formula with the FA parameters fitted on the M history models
    measured_fa     = MSE_std of the fitted FA conditional-mean predictor on 1000 fresh models
    measured_emp    = MSE_std of the empirical-covariance conditional-mean predictor
  with 95% percentile bootstrap CIs over seeds. `selector` greedyA_true / greedyA_fit / greedyA_emp / pivqr / hub use the true / fitted /
  empirical covariance; `random` averages 10 random designs per seed. noise_psi = the noise (unique) variance share of each benchmark.
greedy_vs_opt.csv     greedy A-optimal vs the exhaustive optimum (N=14) and random designs, true parameters, mean over seeds.
theory_real.csv       per (dataset, rank r of the FA fit, selector, k): theory MSE_std (FA(r) fitted on all models, in-sample) vs the observed
    held-out MSE_std (= rmse_std^2 with squared CI) of the `fa` predictor in the `random+tgt0.3` experiment (same selector, same k).
"""
import sys, os, numpy as np, pandas as pd

raw, out = sys.argv[1], sys.argv[2]
rng = np.random.default_rng(7)


def boot_ci(v, B=1000):
    v = np.asarray(v, float)
    if len(v) < 2: return np.nan, np.nan
    m = rng.choice(v, (B, len(v))).mean(1)
    return np.percentile(m, 2.5), np.percentile(m, 97.5)


s = pd.read_parquet(f"{raw}/synth_cases.parquet")
s["selector"] = s["sel"]
rows = []
for key, g in s.groupby(["structure", "r", "psi0", "M", "k", "selector"]):
    # random designs: average the 10 draws inside a seed first
    gs = g.groupby("seed")[["mse_theory_true", "mse_theory_fit", "mse_fa", "mse_emp"]].mean()
    row = dict(zip(["structure", "r", "noise_psi", "M", "k", "selector"], key)); row["N"] = 40; row["n_seeds"] = len(gs)
    for c, nm in (("mse_theory_true", "predicted_true"), ("mse_theory_fit", "predicted_fit"), ("mse_fa", "measured_fa"), ("mse_emp", "measured_emp")):
        row[nm] = gs[c].mean(); row[nm + "_ci_lo"], row[nm + "_ci_hi"] = boot_ci(gs[c])
    rows.append(row)
pd.DataFrame(rows).to_csv(f"{out}/theory_synthetic.csv", index=False)

if os.path.exists(f"{raw}/synth_greedy_vs_opt.parquet"):
    g = pd.read_parquet(f"{raw}/synth_greedy_vs_opt.parquet")
    g = g.groupby(["structure", "r", "psi0", "k"]).agg(mse_opt=("mse_opt", "mean"), mse_greedy=("mse_greedy", "mean"), mse_random=("mse_random", "mean"),
                                                         worst_ratio_greedy_over_opt=("mse_greedy", "size"), n_instances=("seed", "size")).reset_index()
    full = pd.read_parquet(f"{raw}/synth_greedy_vs_opt.parquet"); full["ratio"] = full.mse_greedy / full.mse_opt
    g["worst_ratio_greedy_over_opt"] = full.groupby(["structure", "r", "psi0", "k"]).ratio.max().values
    g.rename(columns={"psi0": "noise_psi"}).to_csv(f"{out}/greedy_vs_opt.csv", index=False)

th = pd.read_csv(f"{out}/theory_curves_real.csv")
res = []
for ds in th.dataset.unique():
    f = f"{out}/curves_{ds}.csv"
    if not os.path.exists(f): continue
    c = pd.read_csv(f)
    c = c[(c.experiment == "random+tgt0.3") & (c.predictor == "fa") & (c.metric == "rmse_std") & (c.k > 0)]
    c = c.assign(observed=c.value ** 2, observed_ci_lo=c.ci_lo ** 2, observed_ci_hi=c.ci_hi ** 2)
    m = th[th.dataset == ds].rename(columns={"sel": "selector", "mse_std_theory": "theory_mse_std"}).merge(
        c[["selector", "k", "observed", "observed_ci_lo", "observed_ci_hi", "n_heldout_models", "n_seeds"]], on=["selector", "k"])
    res.append(m.assign(dataset=ds))
if res:
    t = pd.concat(res).rename(columns={"r": "fa_rank_theory", "observed": "observed_mse_std"})
    t.to_csv(f"{out}/theory_real.csv", index=False)
print("theory tables written")
