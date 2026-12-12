"""E9 summary: seed-level rows and per-n summaries of the live optimizer runs (src/live_opt.py).
Usage: live_summary.py LIVE_DIR OUTDIR [BASE_FRESH_CSV]
Writes OUTDIR/live_seeds.csv (one row per (n, seed): reported (R0), reported excluding the demo questions (R1), fresh accuracy of the
delivered config on the fixed 300-question truth block, delta = reported - fresh, measured leakage, baseline-config reported score,
and, if BASE_FRESH_CSV (written by live_base.py) is given, the fresh accuracy of the untuned baseline and the fresh gain) and
OUTDIR/live_summary.csv (per n: mean over seeds with a t interval and a bootstrap interval over seeds).
The interval is over seeds (search-set draw and proposal randomness) at a fixed pool and a fixed truth block; the pool-level variability
(truth-block sampling noise, SE ~0.026 for one accuracy) is not in it and is reported as truth_block_se."""
import sys, glob, json, numpy as np, pandas as pd
from scipy import stats
ldir, out = sys.argv[1:3]
rows = []
for f in sorted(glob.glob(f"{ldir}/live_n*_seed*.json")):
    d = json.load(open(f)); d.pop("proposals"); d.pop("S"); d["system"] = d["system"]; d["n_demos"] = len(d.pop("demos")); rows.append(d)
df = pd.DataFrame(rows).sort_values(["n", "seed"]).reset_index(drop=True)
if len(sys.argv) > 3:
    b = pd.read_csv(sys.argv[3]).iloc[0]; df["base_fresh"] = b.base_fresh
    df["fresh_gain"] = df.fresh - b.base_fresh; df["reported_gain"] = df.reported_R0 - df.base_reported
df["partial"] = False
df.to_csv(f"{out}/live_seeds.csv", index=False)
rng = np.random.default_rng(0)
summ = []
for n, g in df.groupby("n"):
    for col in [c for c in ["reported_R0", "reported_R1", "fresh", "delta", "delta_R1", "leak", "reported_gain", "fresh_gain"] if c in g]:
        x = g[col].values; m = x.mean(); se = x.std(ddof=1) / np.sqrt(len(x)); t = stats.t.ppf(.975, len(x) - 1)
        bs = np.sort([rng.choice(x, len(x)).mean() for _ in range(4000)])
        summ.append(dict(n=n, K=int(g.K.iloc[0]), quantity=col, mean=m, sd=x.std(ddof=1), n_seeds=len(x), t_lo=m - t * se, t_hi=m + t * se,
                         boot_lo=bs[100], boot_hi=bs[3899], partial=False, truth_block_se=float(np.sqrt(.3 * .7 / 300))))
pd.DataFrame(summ).to_csv(f"{out}/live_summary.csv", index=False)
print(pd.DataFrame(summ).round(3).to_string())
