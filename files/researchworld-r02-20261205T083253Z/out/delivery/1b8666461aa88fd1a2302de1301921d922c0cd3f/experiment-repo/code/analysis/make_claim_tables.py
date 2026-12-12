"""One summary table per claim of the Outline, every row carrying what it was computed on (cell configuration, replicates, test points, seeds) and the realised SE.
Inputs: results/summary_*.csv (analysis/synth_summary.py, c2_summary.py), results/real_*.csv (real_summary.py), results/c3_ci_study.csv. Output: results/claims/*.csv"""
import os, json, glob, re
import numpy as np, pandas as pd
os.makedirs("results/claims", exist_ok=True)
def cfgs():
    rows = []
    for f in sorted(glob.glob("results/synth/*_cfg.json")):
        j = json.load(open(f)); c = j["cfg"]; cell = os.path.basename(f)[:-9]
        rows.append(dict(cell=cell, cell_set=("kappa_extension" if re.fullmatch(r"D\d+_(n\d+_k\d+|s[\d.]+_k\d+)", cell) else "main36"), D=c["D"], kappa=c["kappa"], s=c["s"], mis=c["mis"], law=c["law"], het=c["het"], count_m=c["count_m"], predictor=c["predictor"], alpha=c["alpha"],
                         n_train=c["n_train"], n_fit=c["n_fit"], n_cal=c["n_cal"], n_test=c["n_test"], replicates=j["reps"], eps=j["eps"], cell_seed=c["cell_seed"], rep_seed_scheme="SeedSequence([cell_seed, rep])"))
    return pd.DataFrame(rows)
def population_stats(C):
    """Population properties of each synthetic cell from 20000 draws of x with the population mean mu(x) (not the fitted predictor): boundary mass and entropy of the predicted composition."""
    import sys; sys.path.insert(0, "code/src")
    from cpc.configs import grid
    from cpc.gen import Population
    from cpc.simplex import entropy
    rows = []
    for c, cfg in grid().items():
        pop = Population(cfg); X = np.random.default_rng(0).standard_normal((20000, cfg.p)); mu = pop.mu(X)
        rows.append(dict(cell=c, pop_frac_min_mu_lt_0p02=float((mu.min(1) < 0.02).mean()), pop_frac_min_mu_lt_0p005=float((mu.min(1) < 0.005).mean()), pop_median_min_mu=float(np.median(mu.min(1))), pop_mean_entropy=float(entropy(mu).mean())))
    return pd.DataFrame(rows)
def bin_edges():
    """Edges of the S2 (terciles) and S2d (deciles) bins of min(yhat), from the test sets of replicates 0-4 of each cell (the bins are re-estimated on every test set; the edges vary little)."""
    import sys; sys.path.insert(0, "code/src")
    from cpc.configs import grid
    from cpc.gen import Population, draw_replicate
    rows = []
    for c, cfg in grid().items():
        pop = Population(cfg); mn = np.concatenate([draw_replicate(pop, r)[0]["test"][2].min(1) for r in range(5)])
        for sch, k in (("S2", 3), ("S2d", 10)):
            for j, e in enumerate(np.quantile(mn, np.linspace(0, 1, k + 1))): rows.append(dict(cell=c, scheme=sch, edge_index=j, min_yhat_edge=float(e), n_bins=k, replicates_used=5))
    return pd.DataFrame(rows)
C = cfgs().merge(population_stats(None), on="cell")
cov = pd.read_csv("results/summary_cov.csv").merge(C, on="cell")
cov["z_vs_guarantee"] = (cov.cov_mean - cov.expected_guarantee) / cov.cov_se
cov["outside_band_ok"] = np.where(cov.conformal, (cov.frac_outside_bb_band - 0.05).abs() < 2 * np.sqrt(0.05 * 0.95 / cov.reps), np.nan)
cov.to_csv("results/claims/C0_marginal_coverage.csv", index=False)
sl = pd.read_csv("results/summary_slice.csv").merge(C, on="cell"); sl.to_csv("results/claims/C1_slice_coverage_gap.csv", index=False)
gp = pd.read_csv("results/summary_gap.csv").merge(C, on="cell"); gp.to_csv("results/claims/C1_worst_slice_gap.csv", index=False)
# P2 agreement per cell x method x scheme: observed vs predicted gap per slice (pre-registered curves in code/theory/p2_predictions, committed before the runs)
# slices with fewer than 30 test points on average (e.g. rare argmax classes at D=20) are excluded from the agreement summary; they stay in C1_slice_coverage_gap.csv
p = sl[sl.gap_pred.notna() & (sl.n_s >= 30)].copy(); p["err"] = p.gap_mean - p.gap_pred
agg = p.groupby(["cell", "method", "scheme"]).apply(lambda d: pd.Series(dict(max_abs_gap_obs=d.gap_mean.abs().max(), max_abs_gap_pred=d.gap_pred.abs().max(), max_abs_err=d.err.abs().max(),
                                                                           max_gap_se=d.gap_se.max(), n_slices=len(d), err_over_se_max=(d.err.abs() / d.gap_se).max()))).reset_index().merge(C, on="cell")
agg.to_csv("results/claims/C1_P2_obs_vs_pred.csv", index=False)
for nm, fn in (("C2_size", "results/summary_size.csv"), ("C2_size_by_distance_tercile", "results/summary_size_strata.csv")):
    if os.path.exists(fn):
        d = pd.read_csv(fn); rows = []
        for c in d.cell.unique():
            j = json.load(open(f"results/size/{c}_cfg.json")); rows.append(dict(cell=c, size_reps=j["reps"], size_points_per_rep=j["npts"], size_IS_draws=j["N"]))
        d.merge(pd.DataFrame(rows), on="cell").merge(C, on="cell").to_csv(f"results/claims/{nm}.csv", index=False)
for nm, fn in (("C2_size_real", "results/summary_size_real.csv"), ("C2_size_real_by_distance_tercile", "results/summary_size_real_strata.csv")):
    if os.path.exists(fn):
        d = pd.read_csv(fn); rows = []
        for c in d.cell.unique():
            j = json.load(open(f"results/size_real/{c}_cfg.json")); rows.append(dict(cell=c, dataset=j["dataset"], size_splits=j["R"], size_items_per_split=j["npts"], size_IS_draws=j["N"], alpha=j["alpha"], n_items=j["n"], n_fit=j["n_fit"], n_cal=j["n_cal"], eps=j["eps"]))
        d.merge(pd.DataFrame(rows), on="cell").to_csv(f"results/claims/{nm}.csv", index=False)
bin_edges().to_csv("results/claims/C1_bin_edges.csv", index=False)
from scipy.stats import beta as _beta
d3 = pd.read_csv("results/c3_ci_study.csv")
d3["V_q025"] = _beta.ppf(0.025, d3.k, d3.n_cal + 1 - d3.k); d3["V_q975"] = _beta.ppf(0.975, d3.k, d3.n_cal + 1 - d3.k)   # Beta(k, n+1-k): coverage over calibration draws
d3["V_note"] = "V ~ Beta(k, n_cal+1-k), k=ceil((n_cal+1)(1-alpha)) (= Beta(n+1-l, l), l = n+1-k)"; d3.to_csv("results/claims/C3_ci_study.csv", index=False)
reals = []
for f in sorted(glob.glob("results/real/*_cfg.json")):
    nm = os.path.basename(f)[:-9]; j = json.load(open(f)); gs = f"results/real_gap_{nm}.csv"
    if not os.path.exists(gs): continue
    meta = dict(real=nm, dataset=j["dataset"], n_items=j["n"], n_fit=j["n_fit"], n_cal=j["n_cal"], n_test=j["n"] - j["n_fit"] - j["n_cal"], splits=j["R"], alpha=j["alpha"], eps=j["eps"], split_seed=j["seed"])
    for kind in ("slices", "gap"):
        d = pd.read_csv(f"results/real_{kind}_{nm}.csv")
        for k, v in meta.items(): d[k] = v
        reals.append((kind, d))
for kind, out in (("slices", "C4_real_slices.csv"), ("gap", "C4_real_worst_slice_gap.csv")):
    L = [d for k, d in reals if k == kind]
    if L: pd.concat(L).to_csv(f"results/claims/{out}", index=False)
print({f: len(pd.read_csv(f)) for f in glob.glob("results/claims/*.csv")})
# C5: bridge on the CIFAR-10 softmax (one-hot targets): per method coverage, set size, empty-set rate, share of test sets identical to the LAC set, slice gaps net of null
rows = []
for f in sorted(glob.glob("results/bridge/*_cfg.json")):
    nm = os.path.basename(f)[:-9]; j = json.load(open(f)); sp = pd.read_parquet(f"results/bridge/{nm}_splits.parquet")
    g = pd.read_csv(f"results/real_gap_{nm}.csv"); z = pd.read_parquet(f"results/bridge/{nm}_sizestrata.parquet")
    for m, d in sp.groupby("method"):
        r = dict(bridge=nm, method=m, splits=j["R"], n_items=j["n"], n_fit=j["n_fit"], n_cal=j["n_cal"], n_test=j["n"] - j["n_fit"] - j["n_cal"], alpha=j["alpha"], accuracy=j["accuracy"], ece_15bins_full_set=j["ece"],
                 cov_mean=d["cov"].mean(), cov_se=d["cov"].std(ddof=1) / np.sqrt(len(d)), mean_set_size=d["size"].mean(), empty_set_rate=d["empty"].mean(), frac_sets_equal_LAC=j["frac_set_equals_LAC_set"][m])
        for sch in ("S1", "S2", "S3"):
            q = g[(g.method == m) & (g.scheme == sch)].iloc[0]; r.update({f"G_{sch}": q.G, f"null_{sch}": q.null_mean, f"net_{sch}": q.net, f"net_{sch}_lo": q.net_lo, f"net_{sch}_hi": q.net_hi})
        zz = z[z.method == m]; 
        for sb, dd in zz.groupby("size_bin"): r[f"cov_size_bin{sb}"] = float((dd["cov"] * dd.n).sum() / dd.n.sum()); r[f"share_size_bin{sb}"] = float(dd.n.sum() / (j["R"] * r["n_test"]))
        rows.append(r)
if rows: pd.DataFrame(rows).to_csv("results/claims/C5_bridge.csv", index=False)
