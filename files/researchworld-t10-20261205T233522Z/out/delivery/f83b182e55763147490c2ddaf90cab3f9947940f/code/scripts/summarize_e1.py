"""E1 verdict (DESIGN v1 C1; RC4).  Merges the step rerun into the first run, writes results/e1_gap.csv (the file figures read)
and results/e1_c1_verdict.csv.  Source of randomness of every interval: the Monte Carlo draws (R repetitions, paired
across methods by common random numbers); the theory has no randomness.
Pass rule: the 99.9% interval of (measured - predicted) paired difference to the efficient oracle contains 0.
Exact-identity cells (predicted difference exactly 0 and |measured| <= 1e-15; Bernoulli f with affine g) are counted apart.
Usage: python3 scripts/summarize_e1.py"""
import os, sys
import numpy as np, pandas as pd
from scipy import stats

K999 = stats.norm.ppf(1 - 0.0005)
first = pd.read_csv("results/e1_firstrun_gh.csv")
rerun = pd.read_csv("results/e1_step_rerun.csv")
assert set(rerun["shape"]) == {"step"} and rerun.error.isna().all() if "error" in rerun else True
keep = first[~((first["shape"] == "step") & (first.scenario == "gauss"))]
d = pd.concat([keep, rerun], ignore_index=True)
key = ["scenario", "shape", "Vr_over_sigma2", "n", "N", "method"]
d["Vr_over_sigma2"] = d["Vr_over_sigma2"].round(6)
assert not d.duplicated(key).any(), "duplicate keys"
assert (d.R == 100000).all()
d["rel_gap_meas"] = d.diff_meas * d.n / d.sigma2
d["rel_gap_se"] = d.diff_se * d.n / d.sigma2
d["rel_gap_pred"] = d.diff_pred * d.n / d.sigma2
d["z"] = (d.diff_meas - d.diff_pred) / d.diff_se
d["identity_cell"] = ((d.diff_pred.abs() < 1e-15) & (d.diff_meas.abs() <= 1e-15)).astype(int)
d["ci999_lo"] = d.rel_gap_meas - K999 * d.rel_gap_se
d["ci999_hi"] = d.rel_gap_meas + K999 * d.rel_gap_se
d["pass"] = ((d.rel_gap_pred >= d.ci999_lo) & (d.rel_gap_pred <= d.ci999_hi)).astype(int)
d.loc[d.diff_pred.isna(), "pass"] = np.nan
d["git_note"] = "R=1e5; first run + step rerun (RC4)"
d.to_csv("results/e1_gap.csv", index=False)
x = d[d.method.isin(["classical", "ppi", "ppipp_oracle", "cross_oracle"]) & (d.identity_cell == 0) & d.diff_pred.notna()]
v = x.groupby("method").agg(cells=("pass", "size"), misses=("pass", lambda s: int((1 - s).sum())),
                            max_abs_z=("z", lambda s: s.abs().max())).reset_index()
v["expected_misses_by_chance"] = v.cells * 0.001
v["identity_cells"] = [int(d[(d.method == m) & (d.identity_cell == 1)].shape[0]) for m in v.method]
v.to_csv("results/e1_c1_verdict.csv", index=False)
print(v.to_string())
print(x[x["pass"] == 0][["scenario", "shape", "Vr_over_sigma2", "n", "N", "method", "rel_gap_meas", "rel_gap_pred", "z"]].to_string())
