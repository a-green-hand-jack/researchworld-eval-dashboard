"""C5a (DESIGN.md addendum C): leak fraction of the lambda = 1/2 and lambda = 1 regions, per cell.
leak = 1 - vol_{m_lam}(C ∩ Δ) / vol_{m_lam}(ball), mean over the first 50 test x of a replication (own measure; stored only for
lambda in {1/2, 1}; lambda = 0 never leaves Δ; lambda = 1/4, 3/4 and hell are not measured).
Interval: 95% t-interval over replications (the replication re-draws mean function, training, calibration and test sets).
Paired difference leak(1) - leak(1/2) per replication. 'negligible' = mean < 0.01; 'substantial' = mean >= 0.10 (pre-specified).
usage: python3 code/analysis/c5_leak.py results/tidy results/c5_leak.csv [results/tidy_k10]"""
import sys
import numpy as np, pandas as pd
from scipy import stats


def ci(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    n = len(x)
    m = x.mean(); h = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
    return n, m, m - h, m + h


def table(cases):
    c = cases[cases.leak_fraction.notna() & (cases.score_scale == "raw")]
    c = c.assign(lam=c.score_family.str.replace("alpha_power_lam", "").astype(float))
    rows = []
    keys = ["generator", "regime", "K", "n_cal", "b_target"]
    for k, g in c.groupby(keys):
        p = g.pivot_table(index="rep", columns="lam", values="leak_fraction")
        d = (p[1.0] - p[0.5]).values
        row = dict(zip(keys, k), b_real_mean=g.b_real.mean())
        for lam in (0.5, 1.0):
            n, m, lo, hi = ci(p[lam])
            row.update({"n_rep": n, f"leak_lam{lam:g}": m, f"leak_lam{lam:g}_lo": lo, f"leak_lam{lam:g}_hi": hi,
                        f"share_rep_ge0.10_lam{lam:g}": float((p[lam] >= 0.10).mean())})
        n, m, lo, hi = ci(d)
        row.update(diff_1_minus_half=m, diff_lo=lo, diff_hi=hi, diff_excludes_0=bool(lo > 0 or hi < 0))
        for lam in (0.5, 1.0):
            v = row[f"leak_lam{lam:g}"]
            row[f"class_lam{lam:g}"] = "negligible" if v < 0.01 else ("substantial" if v >= 0.10 else "between")
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    out = [table(pd.read_parquet(f"{p}/cases.parquet")) for p in [sys.argv[1]] + sys.argv[3:]]
    t = pd.concat(out, ignore_index=True)
    assert not t.duplicated(["generator", "regime", "K", "n_cal"]).any()
    t.to_csv(sys.argv[2], index=False)
    print(t.groupby(["K", "generator", "b_target"])[["leak_lam0.5", "leak_lam1"]].mean().round(3).to_string())
    print(t.filter(like="class").apply(pd.Series.value_counts))
    print("cells where leak >= 0.10 for some lambda and the lambdas differ:", int(((t["leak_lam0.5"] >= .1) | (t["leak_lam1"] >= .1))[t.diff_excludes_0].sum()))
