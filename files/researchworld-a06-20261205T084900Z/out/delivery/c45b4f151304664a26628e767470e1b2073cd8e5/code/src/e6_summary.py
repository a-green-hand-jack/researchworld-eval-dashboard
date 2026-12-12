"""E6 summary: claim rates of decision rules by the true size of the effect, from e6.py outputs (one parquet per pool seed).
  e6_lift.csv   tuned-vs-untuned: P(claim 'tuned beats untuned') by true lift bin, per (n, K, rule). Bin 'le0' = true lift <= 0: its claim rate is the
                false-claim rate; higher bins give power. R2 is scored against the lift of the config it delivers (true_lift_r2).
  e6_ab.csv     A-vs-B (A = KA configs, B = KB): P(claim 'A beats B') by true difference bin, per (n, KA, KB, shared, rule).
  e6_budget.csv reported and fresh value of the best-so-far config by search budget, per n.
  e6_rank.csv   Kendall tau between reported and fresh ranking of 8 systems, by spread of log K (mode K) or log n (mode n).
Intervals: *_mc_* = Wilson/normal over replications (pool seeds pooled); *_pool_* = t interval of the per-pool value across pool seeds.
Real arm (one pool): files ending _s<k>.parquet are runs on the pool itself (point values and MC intervals); files ending _b<k>.parquet are runs on
pool-bootstrap pools (e6.py --boot-w; flag boot=True) and give ONLY the pool interval, a t interval over the per-bootstrap-pool values (it contains the
within-pool Monte-Carlo noise of each bootstrap pool, so it is conservative). Synthetic arm: all files are _s<k> (pool seeds), as before.
Usage: e6_summary.py OUTDIR FILE.parquet [FILE.parquet ...]"""
import sys, os, re, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy.stats import t as tdist
from loadres import wilson

out = sys.argv[1]; files = sys.argv[2:]; PFX = os.environ.get("E6_PREFIX", "e6")   # output file prefix (real arm: e6_real_comp / e6_real_tb)
D = []
for f in files:
    d = pd.read_parquet(f); d["pool_seed"] = int(re.search(r"_[sb](\d+)\.parquet$", f).group(1))
    if "boot" not in d: d["boot"] = False
    D.append(d)
D = pd.concat(D, ignore_index=True)
GK = ["gen"] if D.gen.nunique() > 1 else []   # real arm: one block per config generator


def tint(vals, m):
    vals = np.asarray(vals, float)
    if len(vals) < 2: return np.nan, np.nan
    h = tdist.ppf(0.975, len(vals) - 1) * vals.std(ddof=1) / np.sqrt(len(vals)); return m - h, m + h


def pool_groups(g, val):
    """per-pool values of val(frame) for the pool interval: bootstrap pools if the frame has any, else the pool seeds of the main rows"""
    gb = g[g.boot]
    return [val(x) for _, x in (gb if len(gb) else g).groupby("pool_seed")]


def rate_rows(df, flag, keys, extra):
    rows = []
    for k, g in df.groupby(keys, observed=True, dropna=False):
        if len(g) == 0: continue
        pg = g
        g = g[~g.boot]
        if len(g) == 0: continue
        c = g[flag].astype(float); m = c.mean(); lo, hi = wilson(c.sum(), len(c))
        plo, phi = tint(pool_groups(pg, lambda x: x[flag].astype(float).mean()), m)
        rows.append(dict(zip(keys, k if isinstance(k, tuple) else (k,)), **extra, n_reps=len(c), n_pool_seeds=pg.pool_seed.nunique(), claim_rate=m,
                         rate_mc_lo=max(lo, 0.0), rate_mc_hi=min(hi, 1.0), rate_pool_lo=float(np.clip(plo, 0, 1)), rate_pool_hi=float(np.clip(phi, 0, 1))))   # rates live in [0, 1]
    return rows


L = D[D.fam == "lift"].copy()
bins = [-np.inf, 0, 0.01, 0.02, 0.04, np.inf]; names = ["le0", "0-0.01", "0.01-0.02", "0.02-0.04", "gt0.04"]
rows = []
for rule, flag, tcol in [("naive_paired_ci", "ci_excl0_naive", "true_lift"), ("bonferroni_paired_ci", "ci_excl0_bonf", "true_lift"),
                         ("R2_disjoint_report_half", "ci_excl0_r2", "true_lift_r2")]:
    L["bin"] = pd.cut(L[tcol], bins, labels=names); rows += rate_rows(L, flag, GK + ["n", "K", "bin"], dict(rule=rule))
for rule, col in [("estimate_gt0_naive", "rep_lift"), ("estimate_gt0_ob_corrected", "lift_ob"), ("estimate_gt0_eb_corrected", "lift_eb")]:
    L["flag"] = L[col] > 0; L["bin"] = pd.cut(L.true_lift, bins, labels=names); rows += rate_rows(L, "flag", GK + ["n", "K", "bin"], dict(rule=rule))
pd.DataFrame(rows).to_csv(f"{out}/{PFX}_lift.csv", index=False)

A = D[D.fam == "ab"].copy()
bins2 = [-np.inf, -0.02, 0, 0.02, np.inf]; names2 = ["lt-0.02", "-0.02-0", "0-0.02", "gt0.02"]
A["bin"] = pd.cut(A.true_diff, bins2, labels=names2); rows = []
for rule, col in [("estimate_gt0_naive", "rep_diff"), ("estimate_gt0_ob_corrected", "diff_ob"), ("estimate_gt0_eb_corrected", "diff_eb")]:
    A["flag"] = A[col] > 0
    sub = A if rule == "estimate_gt0_naive" else A[A.shared]
    rows += rate_rows(sub, "flag", GK + ["n", "KA", "KB", "shared", "bin"], dict(rule=rule))
rows += rate_rows(A[A.shared], "ci_excl0_naive", GK + ["n", "KA", "KB", "shared", "bin"], dict(rule="naive_paired_ci"))
pd.DataFrame(rows).to_csv(f"{out}/{PFX}_ab.csv", index=False)

B = D[D.fam == "budget"]; rows = []
for key, pg in B.groupby(GK + ["n", "budget"]):
    g = pg[~pg.boot]
    r = dict(zip(GK + ["n", "budget"], key), n_reps=len(g), n_pool_seeds=pg.pool_seed.nunique())
    for c in ["reported", "fresh"]:
        m = g[c].mean(); se = g[c].std() / np.sqrt(len(g)); r[c] = m; r[c + "_mc_lo"] = m - 1.96 * se; r[c + "_mc_hi"] = m + 1.96 * se
        r[c + "_pool_lo"], r[c + "_pool_hi"] = tint(pool_groups(pg, lambda x: x[c].mean()), m)
    gap = g.reported - g.fresh; r["gap"] = gap.mean(); r["gap_mc_lo"] = gap.mean() - 1.96 * gap.std() / np.sqrt(len(g)); r["gap_mc_hi"] = gap.mean() + 1.96 * gap.std() / np.sqrt(len(g))
    r["gap_pool_lo"], r["gap_pool_hi"] = tint(pool_groups(pg, lambda x: (x.reported - x.fresh).mean()), gap.mean())
    rows.append(r)
pd.DataFrame(rows).to_csv(f"{out}/{PFX}_budget.csv", index=False)

Rk = D[D.fam == "rank"].copy(); rows = []
for mode, col in [("K", "sd_logK"), ("n", "sd_logn")]:
    g0 = Rk[Rk["mode"] == mode].copy()
    g0["spread_bin"] = pd.cut(g0[col], [-0.001, 0.25, 0.5, 1.0, 10], labels=["<=0.25", "0.25-0.5", "0.5-1", ">1"])
    for key, pg in g0.groupby(GK + ["spread_bin"], observed=True):
        g = pg[~pg.boot]
        m = g.tau.mean(); se = g.tau.std() / np.sqrt(len(g)); plo, phi = tint(pool_groups(pg, lambda x: x.tau.mean()), m)
        rows.append(dict(zip(GK + ["spread_bin"], key if isinstance(key, tuple) else (key,)), mode=mode, spread_of=f"log {mode}", n_reps=len(g), n_pool_seeds=pg.pool_seed.nunique(), tau_mean=m, tau_mc_lo=m - 1.96 * se, tau_mc_hi=m + 1.96 * se,
                         tau_pool_lo=plo, tau_pool_hi=phi))
pd.DataFrame(rows).to_csv(f"{out}/{PFX}_rank.csv", index=False)
print("e6 summary", len(D), "rows from", D.pool_seed.nunique(), "pool seeds")
