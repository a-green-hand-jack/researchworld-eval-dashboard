"""Sensitivity of the probit calibration slope to the pair set: all 15 pairs among the top six items vs the five pairs that include rank 1.
usage: calibration_rank1.py  (reads results/calibration.csv.gz, writes results/calibration_rank1_sensitivity.csv; no bootstrap interval)"""
import sys
sys.path.insert(0, "/hutian/repo/scripts")
import pandas as pd
from analyze_results import probit_fit

R = "/hutian/repo/results"
c = pd.read_csv(f"{R}/calibration.csv.gz")
c = c[(c.data == "observed") & (c.selection == "full-fit top pairs")]
rows = []
for (d, l, se), g in c.groupby(["design", "label", "se_kind"]):
    for nm, gg in (("all 15 pairs of the top six", g), ("pairs with rank 1 (5 per board)", g[g.pair.str.startswith("1-")])):
        k = (gg.p_flip_obs * gg.n_resamples).round(); n = gg.n_resamples
        r = dict(design=d, label=l, se_kind=se, pairs=nm, obs=len(gg), mean_flip_obs=float((k / n).mean()))
        if k.sum() >= 4 and (n - k).sum() >= 4:
            r["intercept"], r["slope"] = probit_fit(-gg.z.values, k.values, n.values)
        else:
            r["note"] = "fewer than 4 flips (or non-flips): slope not estimable"
        rows.append(r)
pd.DataFrame(rows).to_csv(f"{R}/calibration_rank1_sensitivity.csv", index=False)
