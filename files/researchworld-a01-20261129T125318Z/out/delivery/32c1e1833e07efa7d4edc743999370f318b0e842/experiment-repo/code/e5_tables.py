"""Tables from results/e5_<dataset>.csv: E5 (naive developers vs the exact plan) and the targeting multiplier.
   python code/e5_tables.py   -> results/tables/E5_naive_vs_optimal.csv, results/tables/T8_targeting_multiplier.csv
Plans are compared only on (target, rule, cap) where the exact solver says first place is feasible (finite k_opt)."""
import numpy as np, pandas as pd
DS = ["helm57", "ollfine", "ollbbh24", "oll6raw", "oll6norm"]
D = pd.concat([pd.read_csv(f"results/e5_{d}.csv") for d in DS])
F = D[np.isfinite(D.k_opt) & (D.k_opt > 0)].copy()
rows = []
for (ds, rule, cap), g in F.groupby(["dataset", "rule", "cap"]):
    r = dict(dataset=ds, rule=rule, cap=cap, n_feasible=len(g), k_opt_median=g.k_opt.median())
    for c in ["k_random", "k_weakest", "k_greedy"]:
        ok = np.isfinite(g[c])
        r[c + "_success"] = ok.mean()
        r[c + "_median_ratio_to_opt"] = (g[c][ok] / g.k_opt[ok]).median() if ok.any() else np.nan
    rows.append(r)
pd.DataFrame(rows).to_csv("results/tables/E5_naive_vs_optimal.csv", index=False)
M = D[D.cap == "('rel', 0.1)"].drop_duplicates(["dataset", "target", "rule"])
M = M[np.isfinite(M.multiplier)]
out = M.groupby(["dataset", "rule"]).multiplier.agg(n="size", median="median", q25=lambda s: s.quantile(.25), q75=lambda s: s.quantile(.75), maximum="max").reset_index()
out.to_csv("results/tables/T8_targeting_multiplier.csv", index=False)
print(out.pivot(index="rule", columns="dataset", values="median").round(2))
