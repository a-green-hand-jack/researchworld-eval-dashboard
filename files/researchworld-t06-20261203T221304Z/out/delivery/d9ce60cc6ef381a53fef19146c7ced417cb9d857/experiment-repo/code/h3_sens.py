"""H3 as a function of the k/N_eff,m threshold (not only the pilot threshold of hyp.py): share of out-of-sample claims with k_best/k_lin in [1/1.5, 1.5]
among claims with k_best/N_eff,m <= t, with the dataset-level bootstrap interval of hyp.h3 (1000 draws). usage: h3_sens.py -> results/h3_threshold.csv"""
import numpy as np, pandas as pd
import analysis_load as L, hyp

rng = np.random.default_rng(20261204)
d = hyp.select(L.load()); d = d[~d.censored].copy()
d["ratio"] = d.k_best / d.k_lin
d["ok"] = ((d.ratio >= 1 / 1.5) & (d.ratio <= 1.5)).astype(float)
d["kN"] = d.k_best / d.Neff_model
pil = d.dataset.isin(["mtbench_human", "nba_2015"])
grid = [0.02, 0.05, 0.1, 0.2, 0.218, 0.3, 0.5, 0.887, 1.0, 1.5, 2.0, 3.0, 5.0, 1e9]
rows = []
for fam in hyp.FAMS:
    for t in grid:
        for scope, sub in (("out_of_sample", d[~pil]), ("pilot", d[pil])):
            b = sub[(sub.family == fam) & (sub.kN <= t)]
            if len(b) == 0: continue
            lo = hi = np.nan
            if scope == "out_of_sample":
                ids = b.dataset.unique(); byds = {k: v.ok.values for k, v in b.groupby("dataset")}
                bs = [np.concatenate([byds[s][rng.integers(0, len(byds[s]), len(byds[s]))] for s in rng.choice(ids, len(ids))]).mean() for _ in range(1000)]
                lo, hi = np.percentile(bs, [2.5, 97.5])
            share_total = len(b) / len(sub[sub.family == fam])
            rows.append(dict(family=fam, k_over_Neff_threshold=t if t < 1e8 else np.inf, scope=scope, n_below=len(b), n_datasets=b.dataset.nunique(), share_of_claims_below=share_total,
                             frac_ok=b.ok.mean(), lo=lo, hi=hi, median_ratio_k_best_over_k_lin=float(np.nanmedian(b.ratio)), frac_k_lin_undefined=float(b.k_lin.isna().mean()),
                             **{f"n_{g}": int((b.design == g).sum()) for g in ("arena55k", "mtbench_human", "mtbench_gpt4", "nba")}))
out = pd.DataFrame(rows); out.to_csv("/hutian/repo/results/h3_threshold.csv", index=False)
print(out.round(3).to_string())
