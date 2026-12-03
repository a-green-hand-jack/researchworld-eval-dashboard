"""Does the measured cross-target error correlation account for the excess of the observed pairwise accuracy over the independent-errors reference?
usage: 30_pair_reference_corr.py <per_model.parquet> <error_correlation_split.csv> <pair_accuracy.csv> <out csv>
For every pair (i, j) of one split with true gap g > 0 (the pairs of `23_pair_accuracy.py`), with r_i the RMSE of target i over the draws (`rmse_over_draws`) and rho
the measured correlation of the draw-to-draw errors of the split (`rho_c` of `29_error_correlation.py`, one value per split, n and method), if the errors of the pair were
jointly normal and mean zero with that correlation the probability of ordering the pair correctly is
  ref_corr = Phi(g / sqrt(r_i^2 + r_j^2 - 2 rho r_i r_j))        (ref_target of `28_pair_reference.py` is the case rho = 0)
Averaged over the pairs of each gap bin and pooled like `pair_accuracy.csv` (pair-weighted over benchmarks; `*_bench_median` over benchmarks). A reference, not a bound:
a single rho per split stands for every pair of it, and the errors are not normal."""
import sys, numpy as np, pandas as pd
from scipy.stats import norm
pm, ec, pa, out = sys.argv[1:5]
pm = pd.read_parquet(pm); ec = pd.read_csv(ec); pa = pd.read_csv(pa)
METHODS = ["srs|mean", "neyman|diff_src", "neyman|diff_lr"]
pm = pm[pm.method.isin(METHODS) & pm.n.isin([50, 200])]
ec = ec.set_index(["bench", "regime", "split", "n", "method"]).rho_c
EDGES = [0, 0.01, 0.02, 0.05, 0.10, 1.01]; BINS = ["0-.01", ".01-.02", ".02-.05", ".05-.10", ".10+"]
rows = []
for (bench, regime, sid, n, method), g in pm.groupby(["bench", "regime", "split_id", "n", "method"]):
    if (bench, regime, sid, n, method) not in ec.index:
        continue
    rho = ec[(bench, regime, sid, n, method)]
    th = g.true_score.to_numpy(np.float64); r = g.rmse_over_draws.to_numpy(np.float64)
    iu = np.triu_indices(len(th), 1)
    gap = np.abs(th[iu[0]] - th[iu[1]]); keep = gap > 0
    gap, i, j = gap[keep], iu[0][keep], iu[1][keep]
    sd0 = np.sqrt(r[i] ** 2 + r[j] ** 2); sdc = np.sqrt(np.maximum(r[i] ** 2 + r[j] ** 2 - 2 * rho * r[i] * r[j], 1e-12))
    b = np.digitize(gap, EDGES[1:-1])
    for k in range(5):
        m = b == k
        rows.append(dict(bench=bench, regime=regime, n=int(n), method=method, gap_bin=BINS[k], pairs=m.sum(), s0=norm.cdf(gap[m] / sd0[m]).sum(), sc=norm.cdf(gap[m] / sdc[m]).sum()))
d = pd.DataFrame(rows)
res = []
for (regime, n, method, b), g in d.groupby(["regime", "n", "method", "gap_bin"]):
    pb = g.groupby("bench")[["pairs", "s0", "sc"]].sum(); pb = pb[pb.pairs > 0]
    res.append(dict(regime=regime, n=n, method=method, gap_bin=b, ref_target=g.s0.sum() / g.pairs.sum(), ref_corr=g.sc.sum() / g.pairs.sum(),
                    ref_corr_bench_median=(pb.sc / pb.pairs).median(), k_bench=len(pb), pairs=int(g.pairs.sum())))
res = pd.DataFrame(res).merge(pa[["regime", "n", "method", "gap_bin", "accuracy", "bench_median"]], on=["regime", "n", "method", "gap_bin"])
res = res.rename(columns={"accuracy": "observed", "bench_median": "observed_bench_median"})
res["observed_minus_ref_target"] = res.observed - res.ref_target; res["observed_minus_ref_corr"] = res.observed - res.ref_corr
res.to_csv(out, index=False)
pd.set_option("display.width", 250)
x = res[(res.n == 50) & res.gap_bin.isin([".02-.05", ".05-.10"])]
print(x[["regime", "method", "gap_bin", "observed", "ref_target", "ref_corr", "observed_minus_ref_target", "observed_minus_ref_corr"]].round(3).to_string())
