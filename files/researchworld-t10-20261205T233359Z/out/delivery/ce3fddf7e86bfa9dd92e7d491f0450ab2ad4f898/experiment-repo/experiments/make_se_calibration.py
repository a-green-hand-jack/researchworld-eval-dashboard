"""Calibration of the reported standard error of the mean estimators: for every cell and arm, mean reported se / standard deviation of the
estimate over the repetitions (1 = the reported se is right on average; < 1 = the interval is too narrow for the estimator's real spread).
Writes results/se_calibration.csv (mean estimand, every finished cell). Bootstrap 95% interval over repetitions (500 resamples)."""
import sys, glob, re, json, collections, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from calppi.paths import RESULTS
import numpy as np, pandas as pd

METHOD = {"classical": "classical", "ppi": "ppi", "ppipp": "ppi++", "cross1d": "crossppi_1d", "cal_tuned": "calppi_1d_tuned",
          "calppi": "calppi", "calppi_bin": "calppi_bin", "strat": "strat_ppi", "astar": "A_star"}
rng = np.random.default_rng(20261207)
groups = collections.defaultdict(list)
for p in sorted(glob.glob(f"{RESULTS}/cells/*.npz")):
    m = re.match(r".*/(.+)_n(\d+)_N(\d+)_(\w+)_s(\d+)_r(\d+)\.npz", p)
    if m[4] in ("mean", "both"):
        groups[(m[1], int(m[2]), int(m[3]), m[4], int(m[5]))].append((int(m[6]), p))
rows = []
for key, lst in sorted(groups.items()):
    ests, ses, meta = [], [], None
    for r0, p in sorted(lst):
        d = np.load(p, allow_pickle=False); meta = json.loads(str(d["meta"]))
        ests.append(d["mean_est"]); ses.append(d["mean_se"])
    est, se = np.concatenate(ests), np.concatenate(ses)
    R = len(est)
    idx = rng.integers(0, R, (500, R))
    for a, name in enumerate(meta["arms"]):
        if name not in METHOD or not np.isfinite(est[:, a]).all():
            continue
        r = se[:, a].mean() / est[:, a].std(ddof=1)
        rb = se[idx, a].mean(1) / est[idx, a].std(1, ddof=1)
        rows.append(dict(dataset=key[0], n=key[1], N=key[2], method=METHOD[name], se_over_sd=r, se_over_sd_lo=np.quantile(rb, .025),
                         se_over_sd_hi=np.quantile(rb, .975), sd_of_estimate=est[:, a].std(ddof=1), mean_se=se[:, a].mean(), n_reps=R))
pd.DataFrame(rows).to_csv(f"{RESULTS}/se_calibration.csv", index=False)
print(len(rows), "rows")
