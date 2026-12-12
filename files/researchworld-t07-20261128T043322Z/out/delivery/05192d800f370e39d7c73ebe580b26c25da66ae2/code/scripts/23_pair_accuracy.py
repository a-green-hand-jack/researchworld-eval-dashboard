"""Pairwise ranking accuracy by true-score-gap bin, pooled over benchmarks (pair-weighted), for the random mean and the two main estimators.
usage: 23_pair_accuracy.py <rank_by_split.csv> <out csv>
Per (regime, n, method, bin): accuracy = correct pairs / pairs, pooled over splits, draws and benchmarks; share_of_pairs = pairs in the bin / all pairs;
bench_median / bench_min = across benchmarks of the per-benchmark accuracy. Bins are gaps in true score between the two models of a pair.
No reference floor is defined here: accuracy near 0.5 in the narrow bins is the chance level."""
import sys, numpy as np, pandas as pd
rk = pd.read_csv(sys.argv[1]); rk["method"] = rk.sel + "|" + rk.est
rk = rk[rk.method.isin(["srs|mean", "neyman|diff_src", "neyman|diff_lr"]) & rk.n.isin([50, 200])]
bins = ["0-.01", ".01-.02", ".02-.05", ".05-.10", ".10+"]
rows = []
for (regime, n, method), g in rk.groupby(["regime", "n", "method"]):
    tot = sum(g[f"pair_total_{b}"].sum() for b in bins)
    for b in bins:
        pb = g.groupby("bench")[[f"pair_correct_{b}", f"pair_total_{b}"]].sum()
        pb = pb[pb[f"pair_total_{b}"] > 0]
        acc = pb[f"pair_correct_{b}"] / pb[f"pair_total_{b}"]
        rows.append(dict(regime=regime, n=n, method=method, gap_bin=b, accuracy=g[f"pair_correct_{b}"].sum() / g[f"pair_total_{b}"].sum(),
                         share_of_pairs=g[f"pair_total_{b}"].sum() / tot, bench_median=acc.median(), bench_min=acc.min(), k_bench=len(acc)))
out = pd.DataFrame(rows)
out.to_csv(sys.argv[2], index=False)
print(out[(out.regime == "iid") & (out.n == 50)].round(3).to_string())
