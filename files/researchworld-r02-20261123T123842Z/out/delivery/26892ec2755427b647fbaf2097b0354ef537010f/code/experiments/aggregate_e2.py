"""Aggregate E2/E4 raw replicates into per-cell tables with 95% CIs, the H7 decision table, H8 contrast and reliability flags."""
import sys, os, glob
import numpy as np, pandas as pd
from scipy import stats

raw = sys.argv[1] if len(sys.argv) > 1 else "results/raw"
pref = sys.argv[2] if len(sys.argv) > 2 else "e2"
outp = sys.argv[3] if len(sys.argv) > 3 else "results"
df = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{raw}/{pref}_*.csv.gz"))], ignore_index=True)
key = ["family", "K", "tv"]
METR = ["cov", "exc_all", "exc_min", "exc_ent", "exc_cls", "exc_x", "gap_all", "gap_min", "ws", "logvol", "vol_ok", "zero_frac"]


def ci(x):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    if len(x) < 3: return np.nan, np.nan
    h = stats.t.ppf(0.975, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
    return x.mean() - h, x.mean() + h


rows = []
for (fam, K, tv, mth), g in df.groupby(key + ["method"]):
    r = dict(family=fam, K=K, tv=tv, method=mth, R=g.rep.nunique() if "rep" in g else len(g))
    for m in METR:
        if m in g:
            lo, hi = ci(g[m]); r[m] = g[m].mean(); r[m + "_lo"] = lo; r[m + "_hi"] = hi
    for m in ("beta_hat", "gamma_hat"):
        r[m] = g[m].mean(); r[m + "_sd"] = g[m].std()
    for tol in (0.02, 0.03, 0.05):
        # unreliable iff mean excess > tol and significantly > 0 (lower CI bound > 0); (a) marginal is not gated (all methods valid by E1)
        r[f"fail_{tol}"] = bool(r["exc_all"] > tol and r["exc_all_lo"] > 0)
    rows.append(r)
cells = pd.DataFrame(rows)
cells.to_csv(f"{outp}/{pref}_cells.csv", index=False)

# ---- H7: S_gamma-hat vs the oracle-best fixed score in F = {euc, hel, ait}
F = ["euc", "hel", "ait"]
h7 = []
for (fam, K, tv), g in df.groupby(key):
    wide = g.pivot_table(index="rep", columns="method", values="exc_all")
    widem = g.pivot_table(index="rep", columns="method", values="exc_min")
    best = wide[F].mean().idxmin()
    d = wide["pw"] - wide[best]
    bm = widem[F].mean().idxmin()
    dm = widem["pw"] - widem[bm]
    lo, hi = ci(d)
    h7.append(dict(family=fam, K=K, tv=tv, dev=bool(g.dev.iloc[0]) if "dev" in g else False, best_fixed=best, gap_pw=wide["pw"].mean(),
                   gap_best=wide[best].mean(), diff=d.mean(), diff_lo=lo, diff_hi=hi, pass_001=bool(d.mean() <= 0.01),
                   pass_001_ci=bool(hi <= 0.01), best_fixed_min=bm, diff_min=dm.mean(), pass_min=bool(dm.mean() <= 0.01),
                   gamma_hat=g[g.method == "pw"].gamma_hat.mean(), beta_hat=g[g.method == "pw"].beta_hat.mean(),
                   gap_euc=wide["euc"].mean(), gap_hel=wide["hel"].mean(), gap_ait=wide["ait"].mean(),
                   gap_pwM=wide["pwM"].mean()))
h7 = pd.DataFrame(h7)
h7.to_csv(f"{outp}/{pref}_h7_cells.csv", index=False)
held = h7[~h7.dev]
n, k = len(held), int(held.pass_001.sum())
wl = stats.binomtest(k, n).proportion_ci(0.95, method="wilson") if n else None
summ = [dict(group="all held-out", n=n, passed=k, frac=k / max(n, 1), wilson_lo=wl.low if wl else np.nan, wilson_hi=wl.high if wl else np.nan,
             passed_ci=int(held.pass_001_ci.sum()), passed_min=int(held.pass_min.sum()))]
for fam, g in held.groupby("family"):
    k2 = int(g.pass_001.sum()); w2 = stats.binomtest(k2, len(g)).proportion_ci(0.95, method="wilson")
    summ.append(dict(group=fam, n=len(g), passed=k2, frac=k2 / len(g), wilson_lo=w2.low, wilson_hi=w2.high,
                     passed_ci=int(g.pass_001_ci.sum()), passed_min=int(g.pass_min.sum())))
pd.DataFrame(summ).to_csv(f"{outp}/{pref}_h7_summary.csv", index=False)
print(pd.DataFrame(summ).round(3).to_string())
print(h7.round(3).to_string())
