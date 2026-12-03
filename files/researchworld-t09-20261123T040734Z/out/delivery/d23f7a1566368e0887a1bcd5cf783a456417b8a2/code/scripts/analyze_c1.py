"""C1 / H1c: effective number of independent units n/|ball2| against the accuracy of every standard error (story-repo#6.2).
python3 scripts/analyze_c1.py [e9 e10 e15 e16]  ->  results/summary/c1_effunits.csv (one row per cell, REG-L), c1_effunits_bins.csv (binned by n_indep).
ratio_<se> = mean SE / measured sd of tau_hat over the cell's replicates (sd(tau_hat) includes graph, heterogeneity and noise redraws, except grids e10, e15: assignment only);
cover_<se> = coverage of tau (bias included: only meaningful where the bias is small relative to sd, column `bias_over_sd`)."""
import os
import sys

import numpy as np
import pandas as pd

GRIDS = sys.argv[1:] or ["e9", "e10", "e15", "e16"]
SES = ["iid", "hc2", "hc3", "sand2", "sand2hc", "crve", "rerand", "rerandG"]
rows = []
for g in GRIDS:
    f = f"results/summary/{g}.csv"
    if not os.path.exists(f):
        print("skip", g, "(not run)")
        continue
    s = pd.read_csv(f)
    for est in ("REG-L", "REG-L2"):
        s_ = s[s.est == est]
        for _, r in s_.iterrows():
            o = dict(grid=g, est=est, graph=r["graph.kind"], n=r["n_eff"], d=r["d_mean"], d2_over_n=r["d_mean"] ** 2 / r["n_eff"], ball2=r.get("ball2"),
                     n_indep=r.get("n_indep"), kappa=r["out.kappa"], shape=r.get("out.shape"), w2=r.get("out.w2"), sigma=r["out.sigma"],
                     sigma_alpha=r.get("out.sigma_alpha"), n_rep=r["n"], sd=r["sd"], bias=r["bias"], bias_over_sd=abs(r["bias"]) / r["sd"])
            for se in SES:
                if f"se_mean_{se}" in r and pd.notna(r[f"se_mean_{se}"]):
                    o[f"ratio_{se}"] = r[f"se_mean_{se}"] / r["sd"]
                    o[f"cover_{se}"] = r[f"cover_{se}"]
            rows.append(o)
T = pd.DataFrame(rows)
T.to_csv("results/summary/c1_effunits.csv", index=False)
T["bin"] = pd.cut(T.n_indep, [0, 5, 20, 50, 100, 300, 1000, 1e9])
agg = {c: "median" for c in T.columns if c.startswith("ratio_")}
B = T.groupby(["grid", "bin"], observed=True).agg(n_cells=("sd", "size"), **{c: (c, "median") for c in agg}, **{"cover_" + c[6:]: ("cover_" + c[6:], "median") for c in agg})
B.to_csv("results/summary/c1_effunits_bins.csv")
pd.set_option("display.width", 250, "display.max_columns", 40, "display.max_rows", 300)
print(B.round(2).to_string())
