"""Bias of the Chin regression with baselines correlated with degree or community, against the iid baseline of the same graph family, d, p, mechanism and s.
    python analysis/c2_baseline_bias.py CELLS.parquet OUT.csv
Population: Bernoulli designs, sigma = 0.5, s > 0, mechanisms (a)-(f), estimator `chin`; one row per baseline kind. The exact prediction set (bias_prediction.csv) holds only runs
with the iid baseline (the closed form is for the response alone); this table shows the measured bias where the baseline is correlated with degree ('deg'),
with the community ('comm') or absent ('none'). `bias_mc_half` is the median half-width of the Monte Carlo interval of the measured bias."""
import sys

import numpy as np
import pandas as pd


def main(cells, out):
    c = pd.read_parquet(cells, columns=["run_id", "graph", "d_target", "p", "design", "baseline", "mechanism", "s", "sigma", "estimator", "bias", "bias_mc_lo", "bias_mc_hi"])
    k = c[(c.estimator == "chin") & (c.sigma == 0.5) & (c.design == "bern") & (c.s > 0) & c.mechanism.isin(list("abcdef"))].copy()
    k["half"] = (k.bias_mc_hi - k.bias_mc_lo) / 2
    key = ["graph", "d_target", "p", "mechanism", "s"]
    iid = k[k.baseline == "iid"].groupby(key).bias.mean().rename("b_iid")
    rows = []
    for bl, g in k.groupby("baseline"):
        x = g.groupby(key).agg(b=("bias", "mean"), half=("half", "median"), runs=("run_id", "nunique")).join(iid, how="left")
        both = x.dropna(subset=["b_iid"])
        rows.append(dict(baseline=bl, cells=int(len(g)), n_runs=int(g.run_id.nunique()), median_abs_bias=float(g.bias.abs().median()),
                         paired_cells=int(len(both)), median_abs_bias_iid_paired=float(both.b_iid.abs().median()) if len(both) else np.nan,
                         median_abs_diff_to_iid=float((both.b - both.b_iid).abs().median()) if len(both) else np.nan,
                         bias_mc_half=float(g.half.median())))
    pd.DataFrame(rows).to_csv(out, index=False)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
