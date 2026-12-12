"""E5 dimension axis (DESIGN 7.3): German on nested random feature subsets d = 10, 14, 17 (retrained models, 100 population instances) beside the full d = 20.
usage: daxis.py -> results/daxis.csv   (reads results/setting_level.csv and results/operating_points_tidy.csv; run after summarize.py and export_tidy.py)
One row per (model, estimator, claim, d), tau = 0.9, population instances, vs the exact value: the operating point (smallest grid budget with condition (ii); empty if not reached), the
operating point as a multiple of the library default budget 2d+2048 of that d, and at that default budget (grid index j=0) the share of instances whose r_i >= tau and the mean r_i.
`op_nondecreasing_in_d` repeats per series (model, estimator, claim): whether the operating point (in evaluations) is non-decreasing over the four d. The subsets are different retrained
models, not one model at four dimensions: d is confounded with the model and the subset (no causal reading); the series is descriptive."""
import os
import numpy as np, pandas as pd

RES = os.path.join(os.path.dirname(__file__), "..", "results")
DS = {"german10": 10, "german14": 14, "german17": 17, "german": 20}


def main():
    s = pd.read_csv(f"{RES}/setting_level.csv"); o = pd.read_csv(f"{RES}/operating_points_tidy.csv")
    key = (lambda x: (x.tau == 0.9) & (x.instance_set == "population") & (x.estimand == "vs_reference") & x.dataset.isin(DS) & x.estimator.isin(
        ["kernel_paired", "kernel_paired_cl", "permutation_antithetic"]))
    s = s[key(s) & s.is_default]; o = o[key(o)]
    m = o.merge(s[["dataset", "model", "estimator", "claim", "budget", "share_ge_tau", "reliability_mean"]], on=["dataset", "model", "estimator", "claim"], how="left")
    m["d"] = m.dataset.map(DS)
    m = m.rename(columns={"budget": "default_budget", "share_ge_tau": "share_instances_ge_tau_at_default", "reliability_mean": "mean_reliability_at_default"})
    cols = ["model", "estimator", "claim", "dataset", "d", "op_ii_budget", "op_ii_x_default", "not_reached_note", "default_budget",
            "share_instances_ge_tau_at_default", "mean_reliability_at_default", "n_instances", "n_repeats"]
    m = m[cols].sort_values(["model", "estimator", "claim", "d"])
    def mono(g):
        v = g.sort_values("d").op_ii_budget.values
        return np.nan if len(v) < 4 or np.isnan(v).any() else float(np.all(np.diff(v) >= 0))
    mm = m.groupby(["model", "estimator", "claim"]).apply(mono, include_groups=False).rename("op_nondecreasing_in_d").reset_index()
    m = m.merge(mm, on=["model", "estimator", "claim"])
    m.to_csv(f"{RES}/daxis.csv", index=False)
    print(m[(m.estimator == "kernel_paired") & (m.claim == "top1")][["model", "d", "op_ii_budget", "op_ii_x_default", "share_instances_ge_tau_at_default"]].to_string())


if __name__ == "__main__":
    main()
