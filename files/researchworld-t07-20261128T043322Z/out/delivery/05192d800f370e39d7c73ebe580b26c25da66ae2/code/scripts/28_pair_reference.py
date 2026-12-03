"""Independent-errors reference for the pairwise-accuracy-by-true-gap figure (C6): a reference, not a bound.
usage: 28_pair_reference.py <per_model.parquet> <cell_summary.csv> <pair_accuracy.csv> <out csv>
For every pair of target models of one split with different true score (gap g = |theta_i - theta_j| > 0, the pairs of `23_pair_accuracy.py`), if the errors of the
two estimates were independent, mean zero and normal, the probability of ordering the pair correctly is Phi(g / sd of the error difference):
  ref_cell   = Phi(g / (sqrt(2) r))               r = RMSE of the cell (benchmark, regime, n, method; `rmse`, param ALL, of cell_summary.csv): equal RMSE for all targets
  ref_target = Phi(g / sqrt(r_i^2 + r_j^2))       r_i = RMSE of target i over the draws (`rmse_over_draws`, per_model.parquet): the RMSE of each target of the pair
Both are averaged over the actual pairs of the bin and pooled like `pair_accuracy.csv` (pair-weighted over benchmarks; `*_bench_median` over benchmarks).
`accuracy` (observed, from pair_accuracy.csv) above the reference means the estimation errors of the targets are positively correlated (shared subset),
`ref_target` has the more honest heterogeneity of the targets. Methods: srs|mean, neyman|diff_src, neyman|diff_lr at n = 50, 200. Phi applied to the bias-including RMSE."""
import sys, numpy as np, pandas as pd
from scipy.stats import norm
pm, cs, pa, out = sys.argv[1:5]
pm = pd.read_parquet(pm); cs = pd.read_csv(cs); pa = pd.read_csv(pa)
METHODS = ["srs|mean", "neyman|diff_src", "neyman|diff_lr"]
pm = pm[pm.method.isin(METHODS) & pm.n.isin([50, 200])]
cs = cs[(cs.param == "ALL") & cs.n.isin([50, 200])].assign(method=lambda d: d.sel + "|" + d.est)
cs = cs[cs.method.isin(METHODS)].set_index(["bench", "regime", "n", "method"]).rmse
EDGES = [0, 0.01, 0.02, 0.05, 0.10, 1.01]; BINS = ["0-.01", ".01-.02", ".02-.05", ".05-.10", ".10+"]
rows = []
for (bench, regime, sid, n, method), g in pm.groupby(["bench", "regime", "split_id", "n", "method"]):
    th = g.true_score.to_numpy(np.float64); r = g.rmse_over_draws.to_numpy(np.float64)
    rc = cs[(bench, regime, n, method)]
    iu = np.triu_indices(len(th), 1)
    gap = np.abs(th[iu[0]] - th[iu[1]]); keep = gap > 0
    gap, i, j = gap[keep], iu[0][keep], iu[1][keep]
    rcell = norm.cdf(gap / (np.sqrt(2) * rc)); rtgt = norm.cdf(gap / np.sqrt(r[i] ** 2 + r[j] ** 2))
    b = np.digitize(gap, EDGES[1:-1])
    for k in range(5):
        m = b == k
        rows.append(dict(bench=bench, regime=regime, n=int(n), method=method, gap_bin=BINS[k], pairs=m.sum(), s_cell=rcell[m].sum(), s_tgt=rtgt[m].sum()))
d = pd.DataFrame(rows)
res = []
for (regime, n, method, b), g in d.groupby(["regime", "n", "method", "gap_bin"]):
    pb = g.groupby("bench")[["pairs", "s_cell", "s_tgt"]].sum(); pb = pb[pb.pairs > 0]
    res.append(dict(regime=regime, n=n, method=method, gap_bin=b, ref_cell=g.s_cell.sum() / g.pairs.sum(), ref_target=g.s_tgt.sum() / g.pairs.sum(),
                    ref_cell_bench_median=(pb.s_cell / pb.pairs).median(), ref_target_bench_median=(pb.s_tgt / pb.pairs).median(), k_bench=len(pb), pairs=int(g.pairs.sum())))
res = pd.DataFrame(res).merge(pa[["regime", "n", "method", "gap_bin", "accuracy", "bench_median", "share_of_pairs"]], on=["regime", "n", "method", "gap_bin"])
res["pair_share_check"] = res.pairs / res.groupby(["regime", "n", "method"]).pairs.transform("sum") - res.share_of_pairs
print("max |pair share difference to pair_accuracy.csv|:", res.pair_share_check.abs().max())
res = res.rename(columns={"accuracy": "observed", "bench_median": "observed_bench_median"}).drop(columns="pair_share_check")
res.to_csv(out, index=False)
pd.set_option("display.width", 250)
print(res[res.method == "srs|mean"].round(3).to_string())
