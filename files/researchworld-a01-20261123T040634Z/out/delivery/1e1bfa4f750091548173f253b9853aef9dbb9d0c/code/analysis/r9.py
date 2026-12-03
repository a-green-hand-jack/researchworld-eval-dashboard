"""R9 (post hoc, Brief rev 5): value of granularity on OLLB. Paired over the 30 targets: price of first place under the same rule on the sub-task board (m = 39, free plans) and on the benchmark board
(m = 6 raw benchmark means, bundled plans), in benchmark-mean points (see scripts/run_r9.py), at per-task caps B = 5, 10, 20, 100 points, own incumbent.
usage: r9.py RAWDIR OUTDIR   reads RAWDIR/r9_ollb.csv; writes OUTDIR/r9.csv.
Statistics per rule and B: mean log(cost_free / cost_bundled) over targets feasible on both boards and not already first on either (a cost of at most 1e-4 points, a tie-break against a twin model with identical scores, is excluded) (cluster bootstrap over target families, 2000 draws; negative = free cheaper);
share of those targets with cost_free < cost_bundled (strictly, relative tolerance 1e-9); targets feasible only when free; targets feasible on neither.
Free <= bundled holds exactly only for rules that are functions of the benchmark means (mean = meanh), where it is a check of the solvers; for the other rules the two boards apply the rule to different task sets.
`rule_vs_mean`: difference of the mean log ratio of a rule and of the mean-family reference (meanh), paired by target (the gap differs by rule)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from stats import cluster_mean_ci
from families import fam_map
RAW, OUT = sys.argv[1:3]; NB = int(os.environ.get("NBOOT", 2000))
LABEL = "exploratory, not pre-registered at first look (post hoc formulation)"
d = pd.read_csv(f"{RAW}/r9_ollb.csv"); fam = fam_map("m39")[1]; d["family"] = d.model.map(fam)
PAIRS = [("mean", "mean", "mean (flat, 39 sub-tasks) vs mean (6 benchmarks)"), ("meanh", "mean", "meanh (free) vs mean (bundled)")] + [(r, r, r) for r in ("zmean", "median", "min", "borda", "plurality", "copeland")]
rows = []; per = {}
for B, g in d.groupby("B"):
    F = g[g.granularity == "free"].set_index(["target", "rule"]); Bn = g[g.granularity == "bundled"].set_index(["target", "rule"])
    for rf, rb, label in PAIRS:
        t = sorted(set(F.index.get_level_values(0)))
        x = pd.DataFrame({"cf": [F.loc[(i, rf), "cost_bm_points"] for i in t], "cb": [Bn.loc[(i, rb), "cost_bm_points"] for i in t], "gf": [F.loc[(i, rf), "gap0"] for i in t], "gb": [Bn.loc[(i, rb), "gap0"] for i in t],
                          "ff": [bool(F.loc[(i, rf), "feasible"]) for i in t], "fb": [bool(Bn.loc[(i, rb), "feasible"]) for i in t], "family": [fam[F.loc[(i, rf), "model"]] for i in t]}, index=t)
        ok = x.ff & x.fb & (x.gf > 0) & (x.gb > 0) & (x.cf > 1e-4) & (x.cb > 1e-4)
        lr = np.log(x.cf[ok] / x.cb[ok]); per[(B, label)] = lr
        e = cluster_mean_ci(lr.values, [x.family[ok].values], nboot=NB, seed=91)
        less = (x.cf[ok] < x.cb[ok] * (1 - 1e-9)).values; sh = cluster_mean_ci(less.astype(float), [x.family[ok].values], nboot=NB, seed=92)
        rows.append(dict(B=B, rule=label, statistic="mean_log_cost_free_over_bundled", value=e[0], ci_lo=e[1], ci_hi=e[2], ratio=float(np.exp(e[0])), share_free_cheaper=sh[0], share_ci_lo=sh[1], share_ci_hi=sh[2],
                         n_paired=int(ok.sum()), n_feasible_free_only=int((x.ff & ~x.fb).sum()), n_feasible_bundled_only=int((~x.ff & x.fb).sum()), n_neither=int((~x.ff & ~x.fb).sum()), n_clusters=e[3], label=LABEL))
R = pd.DataFrame(rows)
# rule differs: paired difference to the mean-family reference
extra = []
for B in sorted(d.B.unique()):
    ref = per[(B, "meanh (free) vs mean (bundled)")]
    for label in [p[2] for p in PAIRS if p[2] != "meanh (free) vs mean (bundled)"]:
        x = pd.concat([per[(B, label)].rename("a"), ref.rename("r")], axis=1).dropna()
        if len(x) < 4: continue
        fm = [fam[d[(d.target == i) & (d.granularity == "free")].model.iloc[0]] for i in x.index]
        e = cluster_mean_ci((x.a - x.r).values, [fm], nboot=NB, seed=93)
        extra.append(dict(B=B, rule=label, statistic="rule_vs_meanh_difference_in_mean_log_ratio", value=e[0], ci_lo=e[1], ci_hi=e[2], n_paired=len(x), n_clusters=e[3], label=LABEL))
R = pd.concat([R, pd.DataFrame(extra)], ignore_index=True); R.to_csv(f"{OUT}/r9.csv", index=False)
print(R[R.statistic == "mean_log_cost_free_over_bundled"].round(3).drop(columns=["label", "statistic"]).to_string()); print(pd.DataFrame(extra).round(3).drop(columns=["label"]).to_string())
