"""Aggregate raw replicate files into per-(cell, method) summaries.
Randomness described by every interval: Monte-Carlo replicates (labeled draw, unlabeled draw, folds, synthetic Y).
 - coverage: Wilson 95% interval over replicates;  width: mean of 2*Z*se over replicates;
 - ratio vs reference (ppipp): exp(mean_r log(w_m/w_ref)), paired over the same replicates, 95% CI = +/-1.96*SE of the mean log ratio.
Usage: analyze.py EXP  -> results/summary_<EXP>.csv
"""
import sys, glob, re, numpy as np, pandas as pd
from scipy.stats import norm
Z = norm.ppf(0.975)

def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h

def load_cell(files):
    parts = [np.load(f) for f in sorted(files)]
    theta = float(parts[0]["theta"])
    methods = [k for k in parts[0].files if k not in ("theta", "rep0")]
    out = {m: np.concatenate([p[m] for p in parts]) for m in methods}
    return theta, out

def summarize(exp):
    files = glob.glob(f"/work/results/raw/{exp}/*.npz")
    cells = {}
    for f in files:
        key = re.sub(r"__\d+\.npz$", "", f.split("/")[-1])
        cells.setdefault(key, []).append(f)
    rows = []
    for key, fs in cells.items():
        m = re.match(r"(.+)_n(\d+)_N(\d+)$", key)
        src, n, N = m.group(1), int(m.group(2)), int(m.group(3))
        theta, d = load_cell(fs)
        R = len(d["ppipp"])
        ref = 2 * Z * d["ppipp"][:, 1]
        for meth, a in d.items():
            est, se, lam = a[:, 0], a[:, 1], a[:, 2]
            ok = np.isfinite(est) & np.isfinite(se) & np.isfinite(ref)
            cover = (np.abs(est - theta) <= Z * se)[ok]
            k, r = int(cover.sum()), int(ok.sum())
            if r == 0:      # method undefined in this cell (e.g. strat5 with a binary predictor)
                rows.append(dict(exp=exp, source=src, n=n, N=N, method=meth, R=R, R_valid=0))
                continue
            lo, hi = wilson(k, r)
            w = 2 * Z * se
            lr = np.log(w[ok] / ref[ok])
            mlr, slr = lr.mean(), lr.std(ddof=1) / np.sqrt(r)
            rows.append(dict(exp=exp, source=src, n=n, N=N, method=meth, R=R, R_valid=r, coverage=k / r,
                             cov_lo=lo, cov_hi=hi, width=w[ok].mean(), ratio=np.exp(mlr),
                             ratio_lo=np.exp(mlr - Z * slr), ratio_hi=np.exp(mlr + Z * slr),
                             lam=np.nanmean(lam), rmse=np.sqrt(np.mean((est[ok] - theta) ** 2))))
    df = pd.DataFrame(rows).sort_values(["source", "N", "n", "method"]).reset_index(drop=True)
    df.to_csv(f"/work/results/summary_{exp}.csv", index=False)
    return df

if __name__ == "__main__":
    df = summarize(sys.argv[1])
    print(df.groupby("exp").size())
