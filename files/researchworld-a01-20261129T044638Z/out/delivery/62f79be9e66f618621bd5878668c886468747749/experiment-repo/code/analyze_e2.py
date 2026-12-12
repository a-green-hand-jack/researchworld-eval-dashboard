"""E2 summaries + R4 (m-effect).  Usage: analyze_e2.py E2CSV OUTDIR  (HELM random subject subsets).
R4: ratio (median-type breadth fraction / mean-type breadth fraction) per random subset draw; slope of log ratio on log m, bootstrap over draws within m.
median-type = median, plural, copeland (R1 set); also reported for {min} and {borda}; mean-type = mean, zmean.  Targets: official rank 2..10 within each draw."""
import sys, os
import numpy as np, pandas as pd

f, outdir = sys.argv[1], sys.argv[2]; os.makedirs(outdir, exist_ok=True)
D = pd.read_csv(f); D = D[D.official_rank > 1].copy()
MEANT = ["mean", "zmean"]; GROUPS = {"median_type": ["median", "plural", "copeland"], "min": ["min"], "borda": ["borda"], "rank_all": ["median", "plural", "copeland", "borda", "min"]}
PRESENT = set(D.rule.unique())
GROUPS = {g: [r for r in rs if r in PRESENT] for g, rs in GROUPS.items()}; GROUPS = {g: rs for g, rs in GROUPS.items() if rs}
D["K_frac_c"] = D.K_frac.replace(np.inf, 1.0)                  # infeasible counted as full breadth (no infeasible cases occur at free caps)

# per-draw group means
per = D.groupby(["m", "draw", "rule"]).agg(Kf=("K_frac_c", "mean"), dpt=("depth_per_task", "mean"), Bs=("Bstar_sigma", "mean")).reset_index()
per.to_csv(f"{outdir}/e2_per_draw.csv", index=False)
W = per.pivot_table(index=["m", "draw"], columns="rule", values="Kf")
rows = []
for g, rs in GROUPS.items():
    num = W[rs].mean(axis=1); den = W[MEANT].mean(axis=1)
    R = pd.DataFrame({"ratio": num / den}).reset_index()
    R["group"] = g; rows.append(R)
R = pd.concat(rows); R.to_csv(f"{outdir}/r4_ratios.csv", index=False)
rng = np.random.default_rng(20261129); out = []
for g in GROUPS:
    r = R[R.group == g]; ms = sorted(r.m.unique())
    def slope(sample):
        x = np.log(np.concatenate([[m] * len(v) for m, v in sample.items()])); y = np.log(np.concatenate(list(sample.values())))
        return np.polyfit(x, y, 1)[0]
    base = {m: r[r.m == m].ratio.values for m in ms}
    s0 = slope(base)
    bs = np.array([slope({m: rng.choice(v, len(v)) for m, v in base.items()}) for _ in range(2000)])
    lo, hi = np.percentile(bs, [2.5, 97.5])
    out.append(dict(group=g, slope_logratio_per_logm=s0, lo=lo, hi=hi, verdict="supported (ratio rises with m)" if lo > 0 else "refuted (CI includes 0 or negative)",
                    **{f"ratio_m{m}": float(np.mean(base[m])) for m in ms}))
pd.DataFrame(out).to_csv(f"{outdir}/r4_slope.csv", index=False)
print(pd.DataFrame(out).round(3).to_string())
# price vs m, paired by (draw, target): mean-type / rule log depth-per-task ratio
t = D.pivot_table(index=["m", "draw", "target"], columns="rule", values="depth_per_task")
rows = []
for m, g in t.groupby(level=0):
    for r in [x for x in ["zmean", "median", "min", "plural", "borda", "copeland"] if x in PRESENT]:
        lr = np.log(g["mean"] / g[r]).replace([np.inf, -np.inf], np.nan).dropna()
        draws = g.index.get_level_values(1)
        bm = [np.mean(rng.choice(lr.groupby(level=1).mean().values, lr.groupby(level=1).ngroups)) for _ in range(1000)]
        rows.append(dict(m=m, rule=r, mean_log_depth_ratio_mean_over_rule=lr.mean(), lo=np.percentile(bm, 2.5), hi=np.percentile(bm, 97.5), share_rule_cheaper=float((g[r] < g["mean"]).mean())))
pd.DataFrame(rows).to_csv(f"{outdir}/e2_depth_ratio_by_m.csv", index=False)
print(pd.DataFrame(rows).pivot(index="m", columns="rule", values="mean_log_depth_ratio_mean_over_rule").round(2).to_string())

# ---- R4 at fixed per-task caps B (points): ratios over targets feasible under every rule of both groups; feasible shares reported
rows = []; slopes = []
for B in (2, 5, 10, 20):
    col = f"Kfrac@{B}"
    if col not in D: continue
    Wd = D.pivot_table(index=["m", "draw", "target"], columns="rule", values=col, aggfunc="first")
    for g, rs in {k: v for k, v in GROUPS.items() if k != "rank_all"}.items():
        need = rs + MEANT
        feas_all = np.isfinite(Wd[need]).all(axis=1)
        for m, sub in Wd.groupby(level=0):
            ok = feas_all[sub.index]
            rows.append(dict(B=B, group=g, m=m, n_targets=len(sub), share_all_feasible=float(ok.mean()), **{f"feas_{r}": float(np.isfinite(sub[r]).mean()) for r in need}))
        X = Wd[feas_all].reset_index()
        pr = X.groupby(["m", "draw"]).apply(lambda z: z[rs].mean(axis=1).mean() / z[MEANT].mean(axis=1).mean(), include_groups=False).rename("ratio").reset_index()
        pr = pr[np.isfinite(pr.ratio) & (pr.ratio > 0)]
        ms = sorted(pr.m.unique())
        if len(ms) < 3: continue
        base = {m: pr[pr.m == m].ratio.values for m in ms}
        def slope(sample):
            x = np.log(np.concatenate([[m] * len(v) for m, v in sample.items()])); y = np.log(np.concatenate(list(sample.values())))
            return np.polyfit(x, y, 1)[0]
        s0 = slope(base); bs = np.array([slope({m: rng.choice(v, len(v)) for m, v in base.items()}) for _ in range(1000)])
        lo, hi = np.percentile(bs, [2.5, 97.5])
        slopes.append(dict(B=B, group=g, slope=s0, lo=lo, hi=hi, m_values=",".join(map(str, ms)), **{f"ratio_m{m}": float(np.mean(base[m])) for m in ms}))
pd.DataFrame(rows).to_csv(f"{outdir}/r4_feasible_shares.csv", index=False)
SL = pd.DataFrame(slopes); SL.to_csv(f"{outdir}/r4_slope_at_B.csv", index=False)
print(SL.round(3).to_string())

# ---- per-m numbers with intervals for the m-effect figure (figtab request experiment-repo#4)
# r4_ratio_by_m_B.csv: per (B, group, m) mean over draws of the ratio group breadth fraction / mean-family breadth fraction, percentile bootstrap over draws within m
# (the resampling that gives the slope CI); capped B: targets feasible under every rule of the group and the mean family; B=free uses K_frac (all feasible).
# depth_per_task_by_m.csv: per (rule, B, m) median over (draw, target) of depth/m among targets feasible at B; bootstrap over draws within m.
NB = 2000; rng2 = np.random.default_rng(20261203)
SING = {r: [r] for r in ["median", "plural", "copeland"] if r in PRESENT}
RG = {**{k: v for k, v in GROUPS.items() if k != "rank_all"}, **SING}
rows = []
for B, col in [("free", "K_frac")] + [(str(b), f"Kfrac@{b}") for b in (2, 5, 10, 20)]:
    if col not in D: continue
    Wd = D.pivot_table(index=["m", "draw", "target"], columns="rule", values=col, aggfunc="first")
    for g, rs in RG.items():
        need = rs + MEANT; ok = np.isfinite(Wd[need]).all(axis=1)
        X = Wd[ok].reset_index()
        pr = X.groupby(["m", "draw"]).apply(lambda z: z[rs].mean(axis=1).mean() / z[MEANT].mean(axis=1).mean(), include_groups=False).rename("ratio").reset_index()
        pr = pr[np.isfinite(pr.ratio) & (pr.ratio > 0)]
        for m, sub in Wd.groupby(level=0):
            v = pr[pr.m == m].ratio.values; n = len(v)
            if n == 0: continue
            bs = rng2.choice(v, (NB, n)).mean(axis=1) if n > 1 else np.array([np.nan])
            rows.append(dict(B=B, group=g, m=m, ratio=float(v.mean()), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)),
                             n_draws=n, n_draws_all=int(sub.index.get_level_values(1).nunique()), share_all_feasible=float(ok[sub.index].mean()), n_targets=len(sub)))
RB = pd.DataFrame(rows); RB.to_csv(f"{outdir}/r4_ratio_by_m_B.csv", index=False)
print(RB[RB.group.isin(["median_type", "min", "borda"])].pivot_table(index=["B", "group"], columns="m", values="ratio").round(2).to_string())

rows = []
for B in ["free", "2", "5", "10", "20"]:
    dcol = "depth_free" if B == "free" else f"depth@{B}"
    if dcol not in D: continue
    for r in sorted(PRESENT):
        for m, z in D[D.rule == r].groupby("m"):
            z = z.assign(dpt=z[dcol] / m); tot = len(z)
            per = [g.dpt.values[np.isfinite(g.dpt.values)] for _, g in z.groupby("draw")]
            allv = np.concatenate(per)
            if len(allv) == 0: rows.append(dict(rule=r, m=m, B=B, median_dpt=np.nan, lo=np.nan, hi=np.nan, share_feasible=0.0, n_draws=len(per), n_pairs=0)); continue
            nd = len(per)
            if nd > 1:
                bs = np.array([np.median(np.concatenate([per[i] for i in rng2.integers(0, nd, nd)] or [[np.nan]])) for _ in range(NB)])
                lo, hi = np.nanpercentile(bs, [2.5, 97.5])
            else: lo = hi = np.nan
            rows.append(dict(rule=r, m=m, B=B, median_dpt=float(np.median(allv)), lo=lo, hi=hi, share_feasible=len(allv) / tot, n_draws=nd, n_pairs=len(allv)))
DP = pd.DataFrame(rows); DP.to_csv(f"{outdir}/depth_per_task_by_m.csv", index=False)
print(DP[DP.B == "free"].pivot_table(index="rule", columns="m", values="median_dpt").round(2).to_string())
