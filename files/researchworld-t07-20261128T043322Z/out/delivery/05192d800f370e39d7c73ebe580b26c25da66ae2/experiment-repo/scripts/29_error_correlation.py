"""Correlation of the signed estimation errors of two targets of one split in the same draw (cross-target error correlation).
usage: 29_error_correlation.py <raw dir of the errcorr run> <out csv> [<per-split out csv>]
Per split, (n, method) and draw d, e_i = estimate_i - truth_i over the T targets; the same item subset is used for all targets of the draw. From the stored sums
(err_sum_sq = sum_d (sum_i e_i)^2, mse_i, bias_i, number of draws R):
  rho     = sum_d sum_{i!=j} e_i e_j / ((T-1) sum_d sum_i e_i^2)                         (second-moment correlation: the average product of two targets' errors over the average squared error)
  rho_c   = the same with every target's mean error over the draws (its seed-level bias) removed from e_i: the correlation of the draw-to-draw fluctuation
Pooled per (regime, n, method): pair-weighted (T(T-1)) mean over splits and benchmarks (`rho`, `rho_c`), and the median over benchmarks of the per-benchmark values (`*_bench_median`).
Under independent errors with equal variance the variance of the error of a pair difference is 2 r^2 (1 - rho): `var_factor` = 1 - rho_c is its ratio to the independent case.
Methods: srs|mean, neyman|diff_src, neyman|diff_lr, plus neyman|ht for context."""
import sys, glob, os, numpy as np, pandas as pd
raw, out = sys.argv[1:3]
out_split = sys.argv[3] if len(sys.argv) > 3 else None
METHODS = ["srs|mean", "neyman|diff_src", "neyman|diff_lr", "neyman|ht"]
rows = []
for f in sorted(glob.glob(os.path.join(raw, "*.npz"))):
    z = np.load(f, allow_pickle=False)
    T = len(z["theta"])
    if T < 3:
        continue
    bench, regime, sid = str(z["bench"]), str(z["regime"]), str(z["split_id"])
    for i, key in enumerate(map(str, z["keys"])):
        n, sel, est = key.split("|")
        if f"{sel}|{est}" not in METHODS:
            continue
        R = int(z["ndraw"][i]); S1 = float(z["err_sum_sq"][i])
        b = z["bias"][i].astype(np.float64); S2 = R * z["mse"][i].astype(np.float64).sum()
        rho = (S1 - S2) / ((T - 1) * S2)
        S1c = S1 - R * b.sum() ** 2; S2c = S2 - R * (b ** 2).sum()
        rows.append(dict(bench=bench, regime=regime, split=sid, n=int(n), method=f"{sel}|{est}", T=T, w=T * (T - 1), rho=rho, rho_c=(S1c - S2c) / ((T - 1) * S2c)))
d = pd.DataFrame(rows)
if out_split:
    d.drop(columns="w").to_csv(out_split, index=False)
res = []
for (regime, n, method), g in d.groupby(["regime", "n", "method"]):
    pb = g.groupby("bench").apply(lambda x: pd.Series(dict(rho=np.average(x.rho, weights=x.w), rho_c=np.average(x.rho_c, weights=x.w))), include_groups=False)
    res.append(dict(regime=regime, n=n, method=method, rho=np.average(g.rho, weights=g.w), rho_c=np.average(g.rho_c, weights=g.w),
                    rho_bench_median=pb.rho.median(), rho_c_bench_median=pb.rho_c.median(), var_factor=1 - np.average(g.rho_c, weights=g.w),
                    k_bench=len(pb), n_splits=len(g)))
res = pd.DataFrame(res); res.to_csv(out, index=False)
pd.set_option("display.width", 250); print(res.round(3).to_string())
