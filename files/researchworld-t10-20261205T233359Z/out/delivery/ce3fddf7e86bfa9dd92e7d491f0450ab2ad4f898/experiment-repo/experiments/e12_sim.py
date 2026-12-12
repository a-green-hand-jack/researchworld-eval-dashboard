"""E12 simulation (exploratory, semi-synthetic; experiment-repo#11 (c)): the score f of a pool is replaced by a fixed monotone transform T(f) (see e12_scale.py) and the
usual arms are run on repeated draws (n, N), all arms on the same draws. Writes results/e12_sim.csv, one row per (dataset, transform, estimand, level): coverage with Wilson
interval of CalPPI, PPI++ and A*, mean width, CalPPI/PPI++ and CalPPI/A* width ratios over the same draws (bootstrap 95%), and for the mean the ratio of the SDs of the estimates.
Quantile arms use the rearranged-CDF + null-variance rule.   usage: e12_sim.py <dataset> <transform> <n> <N> <reps> <mean|quant|both>"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from calppi.paths import RESULTS
from calppi.pools import get_source, PoolSource
from calppi.sim import run_cell
from calppi.summarize import wilson
from calppi.data import pool
from calppi.estimators import CGRID

TRANS = {
    "identity": lambda f: f,
    "cube": lambda f: ((f - f.mean()) / f.std()) ** 3,
    "logistic": lambda f: 1 / (1 + np.exp(-(f - f.mean()) / f.std())),
    "cube_s": lambda f: f.mean() + f.std() * (lambda z: (z - z.mean()) / z.std())(((f - f.mean()) / f.std()) ** 3),  # cube, rescaled to the mean and sd of f (score stays on its own scale)
    "logistic_s": lambda f: f.mean() + f.std() * (lambda z: (z - z.mean()) / z.std())(1 / (1 + np.exp(-(f - f.mean()) / f.std()))),
    "logit": lambda f: np.log(np.clip(f, 1e-3, 1 - 1e-3) / (1 - np.clip(f, 1e-3, 1 - 1e-3))),
}
name, tn, n, N, reps, what = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]), sys.argv[6]
base = get_source(name)
src = PoolSource(f"{name}__{tn}", base.Y, TRANS[tn](base.f))
QL = np.array([0.25, 0.75])
out, meta = run_cell(src, n, N, reps, seed=0, mean=what in ("mean", "both"), quant=what in ("quant", "both"), qs=QL)
arms = meta["arms"]; rng = np.random.default_rng(1)
idx = rng.integers(0, reps, (1000, reps))
iC = int(np.argmin(abs(CGRID - 1.96)))


def cmp_row(lo, hi, t, tag, extra):
    row = dict(dataset=name, transform=tn, n=n, N=N, reps=reps, **extra)
    W = {}
    for a, nm in tag.items():
        cov = (lo[nm] <= t) & (t <= hi[nm]); w = hi[nm] - lo[nm]; W[a] = w
        cl, ch = wilson(int(cov.sum()), reps)
        row.update({f"{a}_coverage": cov.mean(), f"{a}_cov_lo": cl, f"{a}_cov_hi": ch, f"{a}_width": w.mean()})
    for a, b in (("calppi", "ppipp"), ("calppi", "astar")):
        rb = W[a][idx].mean(1) / W[b][idx].mean(1)
        row.update({f"width_ratio_{a}_over_{b}": W[a].mean() / W[b].mean(), f"ratio_{b}_lo": np.quantile(rb, .025), f"ratio_{b}_hi": np.quantile(rb, .975)})
    return row


rows = []
if what in ("mean", "both"):
    tm = meta["truth_mean"]; e, s = out["mean_est"], out["mean_se"]
    lo = {nm: e[:, arms.index(nm)] - 1.959964 * s[:, arms.index(nm)] for nm in ("calppi", "ppipp", "astar")}
    hi = {nm: e[:, arms.index(nm)] + 1.959964 * s[:, arms.index(nm)] for nm in ("calppi", "ppipp", "astar")}
    r = cmp_row(lo, hi, tm, {"calppi": "calppi", "ppipp": "ppipp", "astar": "astar"}, dict(estimand="mean", q=np.nan))
    sdr = e[:, arms.index("calppi")].std(ddof=1) / e[:, arms.index("ppipp")].std(ddof=1)
    r["realised_sd_ratio_calppi_over_ppipp"] = sdr
    r["se_over_sd_calppi"] = s[:, arms.index("calppi")].mean() / e[:, arms.index("calppi")].std(ddof=1)
    r["se_over_sd_ppipp"] = s[:, arms.index("ppipp")].mean() / e[:, arms.index("ppipp")].std(ddof=1)
    rows.append(r)
if what in ("quant", "both"):
    for iq, q in enumerate(meta["qs"]):
        if not meta["q_valid"][iq]:
            continue
        tq = meta["truth_q"][iq]
        lo = {nm: out["q_lo"][:, arms.index(nm + "_rn"), iq, iC].astype(float) for nm in ("calppi", "ppipp", "astar")}
        hi = {nm: out["q_hi"][:, arms.index(nm + "_rn"), iq, iC].astype(float) for nm in ("calppi", "ppipp", "astar")}
        rows.append(cmp_row(lo, hi, tq, {"calppi": "calppi", "ppipp": "ppipp", "astar": "astar"}, dict(estimand="quantile", q=q)))
df = pd.DataFrame(rows)
path = os.path.join(RESULTS, "e12_sim.csv")
import fcntl
with open(path + ".lock", "w") as lk:  # concurrent jobs merge into the same file one at a time
    fcntl.flock(lk, fcntl.LOCK_EX)
    new = df
    if os.path.exists(path):
        old = pd.read_csv(path)
        keep = ~((old.dataset == name) & (old["transform"] == tn) & (old.n == n) & (old.N == N) & old.estimand.isin(new.estimand.unique()))
        df = pd.concat([old[keep], new], ignore_index=True)
    df.to_csv(path, index=False)
print(df[(df.dataset == name) & (df["transform"] == tn)].round(3).T.to_string())
