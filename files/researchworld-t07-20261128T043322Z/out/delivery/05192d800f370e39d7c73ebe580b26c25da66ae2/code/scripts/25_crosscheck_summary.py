"""Compare the package cross-check (24_crosscheck_benchpred.py output) with the main-grid cells.
usage: 25_crosscheck_summary.py <cell_summary.csv> <out csv> <crosscheck csv>...
Package RMSE is pooled over targets, splits and seeds; the main-grid RMSE is the pooled RMSE of the corresponding cell (param ALL), n as in the cross-check.
Pairing: RandomSampling ~ srs|mean; AnchorPointsWeightedPred ~ anchor_det|anchor_w; AIPWPred (ridge alpha=10 on source answers, fitted on the sample) is
shown next to srs|ridge, srs|diff_src, srs|diff_lr and srs|mean, it has no identical counterpart."""
import sys, numpy as np, pandas as pd
cs = pd.read_csv(sys.argv[1]); cs = cs[cs.param == "ALL"]
cc = pd.concat([pd.read_csv(f) for f in sys.argv[3:]])
pk = cc.groupby(["bench", "regime", "n", "method"]).apply(lambda x: pd.Series(dict(rmse_package=np.sqrt((x.mse * x.n_targets).sum() / x.n_targets.sum()), runs=len(x))), include_groups=False).reset_index()
MAP = {"random_mean": [("srs", "mean")], "anchor_weighted": [("anchor_det", "anchor_w")],
       "aipw_ridge10": [("srs", "ridge"), ("srs", "diff_src"), ("srs", "diff_lr"), ("srs", "mean")]}
rows = []
for _, r in pk.iterrows():
    for sel, est in MAP[r.method]:
        g = cs[(cs.bench == r.bench) & (cs.regime == r.regime) & (cs.n == r.n) & (cs.sel == sel) & (cs.est == est)]
        if len(g):
            rows.append(dict(bench=r.bench, regime=r.regime, n=r.n, package_method=r.method, rmse_package=r.rmse_package, ours=f"{sel}|{est}", rmse_ours=g.rmse.iloc[0],
                             ratio_package_over_ours=r.rmse_package / g.rmse.iloc[0], package_runs=r.runs))
out = pd.DataFrame(rows)
base = cs[(cs.sel == "srs") & (cs.est == "mean")].set_index(["bench", "regime", "n"]).rmse.rename("rmse_srs_mean")
out = out.join(base, on=["bench", "regime", "n"])
out["ratio_package_over_srs_mean"] = out.rmse_package / out.rmse_srs_mean
# pooled over benchmarks: geometric mean of the per-benchmark ratios, bootstrap over benchmarks (B=2000); k_bench = benchmarks with the cell
rng = np.random.default_rng(0)
pooled = []
for (regime, n, pm, ours), g in out.groupby(["regime", "n", "package_method", "ours"]):
    for col in ("ratio_package_over_ours", "ratio_package_over_srs_mean"):
        v = np.log(g[col].values)
        if len(v) < 3:
            continue
        bs = np.array([v[rng.integers(0, len(v), len(v))].mean() for _ in range(2000)])
        pooled.append(dict(bench="ALL", regime=regime, n=n, package_method=pm, ours=ours, quantity=col, geo_mean_ratio=np.exp(v.mean()), lo=np.exp(np.percentile(bs, 2.5)),
                           hi=np.exp(np.percentile(bs, 97.5)), k_bench=len(v), n_above_1=int((v > 0).sum())))
pooled = pd.DataFrame(pooled)
out.to_csv(sys.argv[2], index=False); pooled.to_csv(sys.argv[2].replace(".csv", "_pooled.csv"), index=False)
print(pooled.round(3).to_string())
sys.exit(0)
pd.set_option("display.width", 200); print(out.round(4).to_string())
