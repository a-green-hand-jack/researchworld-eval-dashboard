"""Per-target table (the complete per-case set of the confirmatory run): results/per_target_extrapolation_n50.csv"""
import sys, os, csv
sys.path.insert(0, "src")
import numpy as np
from bpexp import data, configs
n = 50
M = ("random", "primary", "source_only", "uniform", "prop_strat")
rows = []
for b in data.BENCHMARKS:
    f = f"results/outer/{b}_extrapolation_n{n}.npz"
    if not os.path.exists(f):
        continue
    z = np.load(f, allow_pickle=True)
    N = data.load(b)[0].shape[1]
    truth = z["truth"]
    rex = configs.random_rmse_analytic(truth, N, n)
    for t in range(len(truth)):
        r = dict(bench=b, model=str(z["models"][t]), family=data.family(str(z["models"][t])), N=N, n=n, truth=truth[t],
                 gap_to_best_source=truth[t] - float(z["best_src"]), rmse_random_exact=rex[t])
        for m in M:
            r[f"rmse_{m}"] = float(z[f"{m}/rmse"][t]); r[f"bias_{m}"] = float(z[f"{m}/bias"][t]); r[f"cov_{m}"] = float(z[f"{m}/cov"][t])
            r[f"width_{m}"] = float(z[f"{m}/width"][t])
            r[f"neff_{m}"] = float(configs.n_eff(np.array([r[f"rmse_{m}"] ** 2]), np.array([truth[t]]), N)[0])
        rows.append(r)
with open("results/per_target_extrapolation_n50.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "rows")
