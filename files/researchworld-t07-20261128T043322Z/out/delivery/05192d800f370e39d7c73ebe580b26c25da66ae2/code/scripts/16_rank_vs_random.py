"""Ranking metrics relative to the random mean, with benchmark-level uncertainty.
usage: 16_rank_vs_random.py <rank_by_split.csv> <out csv> [B]
Per (bench, regime, n, method): mean over splits of metric(method) - metric(srs|mean) for spearman_within, kendall_within, spearman_pooled, topk_hit.
Row bench == 'ALL': mean over benchmarks of the per-benchmark difference, 95% CI from a bootstrap over benchmarks, number of benchmarks with a positive
difference, and the leave-one-benchmark-out range of the mean. Positive = better ranking than the random mean.
Pairwise accuracy by gap bin is differenced the same way, using counts pooled over splits."""
import sys, numpy as np, pandas as pd
B = int(sys.argv[3]) if len(sys.argv) > 3 else 2000
rng = np.random.default_rng(0)
rk = pd.read_csv(sys.argv[1])
rk["method"] = rk.sel + "|" + rk.est
M = ["spearman_within", "kendall_within", "spearman_pooled", "topk_hit"]
bins = sorted({c[len("pair_correct_"):] for c in rk.columns if c.startswith("pair_correct_")})
for b in bins:
    rk[f"pair_acc_{b}"] = rk[f"pair_correct_{b}"] / rk[f"pair_total_{b}"].where(rk[f"pair_total_{b}"] > 0)
M += [f"pair_acc_{b}" for b in bins]
key = ["bench", "regime", "n"]
base = rk[rk.method == "srs|mean"].set_index(key + ["split_id"])[M].add_suffix("_rand")
x = rk[rk.method != "srs|mean"].join(base, on=key + ["split_id"], how="inner")
for m in M:
    x[m + "_d"] = x[m] - x[m + "_rand"]
D = [m + "_d" for m in M]
pb = x.groupby(key + ["method"])[D].mean().reset_index()
pb["k_bench"] = 1
rows = [pb]
for (regime, n, method), g in pb.groupby(["regime", "n", "method"]):
    r = dict(bench="ALL", regime=regime, n=n, method=method, k_bench=len(g))
    for m in D:
        v = g[m].dropna().values
        if len(v) < 2:
            continue
        bs = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(B)])
        loo = [np.delete(v, i).mean() for i in range(len(v))]
        r[m] = v.mean(); r[m + "_lo"] = np.percentile(bs, 2.5); r[m + "_hi"] = np.percentile(bs, 97.5)
        r[m + "_pos"] = int((v > 0).sum()); r[m + "_loo_min"] = min(loo); r[m + "_loo_max"] = max(loo)
    rows.append(pd.DataFrame([r]))
out = pd.concat(rows, ignore_index=True)
out["is_oracle"] = out.method.str.split("|").str[1].str.startswith("oracle").astype(int)
out["B"] = B
out.to_csv(sys.argv[2], index=False)
print(len(out), "rows")
