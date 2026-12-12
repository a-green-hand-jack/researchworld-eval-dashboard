"""R4 on OLB task granularity (6 benchmarks vs 40 sub-tasks, m = 6, 40).  Usage: analyze_e2_levels.py CHEAP_CSV RANK_CSV OUTDIR
Per level and rule: breadth fraction K/m at free caps and at per-task caps B in {2,5,10,20} (feasible shares, median over feasible targets),
and the paired ratio K_frac(rule)/K_frac(mean-type) over targets feasible under both, at each level (targets of official rank >= 2)."""
import sys, os
import numpy as np, pandas as pd
a, b, out = sys.argv[1:4]; os.makedirs(out, exist_ok=True)
D = pd.concat([pd.read_csv(a), pd.read_csv(b)]); D = D[D.official_rank > 1]
rows = []
for (lev, rule), g in D.groupby(["level", "rule"]):
    r = dict(level=lev, m=int(g.m.iloc[0]), rule=rule, n_targets=len(g), K_frac_free_med=float(g.K_frac.median()), K_frac_free_mean=float(g.K_frac.mean()))
    for B in (2, 5, 10, 20):
        c = g[f"Kfrac@{B}"]; r[f"feasible@{B}"] = float(np.isfinite(c).mean()); r[f"Kfrac_med@{B}"] = float(c[np.isfinite(c)].median()) if np.isfinite(c).any() else np.nan
    rows.append(r)
S = pd.DataFrame(rows); S.to_csv(f"{out}/r4_olb_levels_summary.csv", index=False)
P = []
for col in ["K_frac"] + [f"Kfrac@{B}" for B in (2, 5, 10, 20)]:
    W = D.pivot_table(index=["level", "target"], columns="rule", values=col, aggfunc="first"); mt = W[["mean", "zmean"]].mean(axis=1)
    for lev, w in W.groupby(level=0):
        for rule in W.columns:
            if rule in ("mean", "zmean"): continue
            ok = np.isfinite(w[rule]) & np.isfinite(mt[w.index]) & (mt[w.index] > 0)
            x = (w[rule][ok] / mt[w.index][ok])
            P.append(dict(cap=col, level=lev, rule=rule, n_paired=int(ok.sum()), n_targets=len(w), median_ratio=float(x.median()) if ok.any() else np.nan, mean_ratio=float(x.mean()) if ok.any() else np.nan))
P = pd.DataFrame(P); P.to_csv(f"{out}/r4_olb_levels_ratio.csv", index=False)
with pd.option_context("display.width", 250, "display.max_columns", 30):
    print(S.round(2).to_string()); print(P.pivot_table(index=["cap", "rule"], columns="level", values=["median_ratio", "n_paired"]).round(2).to_string())

# ---- intervals for the m-effect figure (figtab request experiment-repo#4, item 3): family-cluster bootstrap over the paired targets (stats_utils.cluster_boot)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stats_utils import cluster_boot, family_of
D = D.assign(family=[family_of("olb", t) for t in D.target]); D["dpt"] = D.depth_free / D.m
fam = D.drop_duplicates("target").set_index("target").family
TYPES = {"median_type": ["median", "plural", "copeland"], "min": ["min"], "borda": ["borda"], "mean_type": ["mean", "zmean"]}
rows = []
Wd = D.pivot_table(index=["level", "target"], columns="rule", values="dpt", aggfunc="first")      # depth per task, free caps
Wk = D.pivot_table(index=["level", "target"], columns="rule", values="K_frac", aggfunc="first")
for lev, w in Wd.groupby(level=0):
    for rule in w.columns:
        x = w[rule].droplevel(0); f = fam.reindex(x.index).values
        nun = int((~np.isfinite(x.values)).sum())                  # depth unresolved at the solver time limit (inf): right-censored, kept in the median, dropped from the mean
        for stat, fn in (("median", np.median), ("mean", np.mean)):
            xs, fs = (x.values, f) if stat == "median" else (x.values[np.isfinite(x.values)], f[np.isfinite(x.values)])
            e, lo, hi = cluster_boot(xs, fs, fn); rows.append(dict(level=lev, rule=rule, stat=f"depth_per_task_{stat}", est=e, lo=lo, hi=hi, n_targets=len(xs), n_depth_unresolved=nun))
pd.DataFrame(rows).to_csv(f"{out}/r4_olb_levels_depth.csv", index=False)
rows = []
for gname, rs in TYPES.items():
    if gname == "mean_type": continue
    kg = {lev: Wk.loc[lev][rs].mean(axis=1) for lev in ("benchmark_m6", "subtask_m40")}; km = {lev: Wk.loc[lev][["mean", "zmean"]].mean(axis=1) for lev in kg}
    ratio = {lev: kg[lev] / km[lev] for lev in kg}
    ratio = {lev: r.where(km[lev] > 0) for lev, r in ratio.items()}                 # targets where the mean family already wins (K=0) have no ratio
    for lev in ratio:
        x = ratio[lev].dropna(); f = fam.reindex(x.index).values
        for stat, fn in (("median", np.median), ("mean", np.mean)):
            e, lo, hi = cluster_boot(x.values, f, fn); rows.append(dict(group=gname, level=lev, stat=f"K_frac_ratio_{stat}", est=e, lo=lo, hi=hi, n_targets=len(x)))
    x = np.log(ratio["subtask_m40"] / ratio["benchmark_m6"]); x = x[np.isfinite(x)]; f = fam.reindex(x.index).values       # paired change of the ratio from m=6 to m=40, per target
    for stat, fn in (("median", np.median), ("mean", np.mean)):
        e, lo, hi = cluster_boot(x.values, f, fn); rows.append(dict(group=gname, level="m40_vs_m6", stat=f"log_ratio_change_{stat}", est=e, lo=lo, hi=hi, n_targets=len(x)))
pd.DataFrame(rows).to_csv(f"{out}/r4_olb_levels_ratio_ci.csv", index=False)
with pd.option_context("display.width", 250):
    print(pd.read_csv(f"{out}/r4_olb_levels_depth.csv").round(3).to_string()); print(pd.DataFrame(rows).round(3).to_string())
