"""R9 (post hoc, Brief rev 5, same-rule version): value of granularity on the OLLB sub-task board (m = 39). Paired over the 30 targets and per rule: the price of first place with a free plan (any delta_j, cost sum_b mean_{j in b} delta_j in benchmark-mean points)
against the price with a bundle-constrained plan (every sub-task of a benchmark lifted by the same x_b, clipped at the ceiling; the rule on all 39 tasks; scripts/run_r9b.py, lbprice/bundled.py), at per-task caps B = 5, 10, 20, 100 points, own incumbent.
usage: r9b.py RAWDIR OUTDIR   reads RAWDIR/r9_ollb.csv (free rows) and RAWDIR/r9b_ollb_s*.csv; writes OUTDIR/r9b.csv.
Per rule and B: mean log(cost_bundled / cost_free) over targets feasible under both plan classes and not already first and not a tie-break only (cost above 1e-4 points), with a 95% cluster-bootstrap interval over target families (2000 draws), computed for the nominal bundled cost (sum_b x_b) and the realised cost (the free unit);
the share of those targets where the bundled plan is strictly dearer (relative tolerance 1e-9); targets feasible only free; targets feasible only bundled (must be 0: a bundled plan is a free plan); targets feasible under neither; violations (bundled realised < free, must be 0, a check of the solvers)."""
import sys, os, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd
from stats import cluster_mean_ci
from families import fam_map
RAW, OUT = sys.argv[1:3]; NB = int(os.environ.get("NBOOT", 2000))
LABEL = "exploratory, not pre-registered at first look (post hoc formulation)"
free = pd.read_csv(f"{RAW}/r9_ollb.csv"); free = free[free.granularity == "free"].set_index(["target", "rule", "B"])
bun = pd.concat([pd.read_csv(f) for f in sorted(glob.glob(f"{RAW}/r9b_ollb_s*.csv"))]).set_index(["target", "rule", "B"])
fam = fam_map("m39")[1]
rows = []
for (rule, B), _ in bun.reset_index().groupby(["rule", "B"]):
    t = sorted(bun.index.get_level_values(0).unique())
    t = [i for i in t if (i, rule, B) in bun.index and (i, rule, B) in free.index]
    F = free.loc[[(i, rule, B) for i in t]]; Bn = bun.loc[[(i, rule, B) for i in t]]
    ff = F.feasible.values.astype(bool); fb = Bn.feasible.values.astype(bool); gap = F.gap0.values
    cf = F.cost_bm_points.values; cn = Bn.cost_bundle_nominal.values; cr = Bn.cost_bundle_realised.values
    tie = ff & (cf <= 1e-4)     # a twin model with identical scores: first place costs a tie-break of 1e-6 points, the ratio is meaningless
    ok = ff & fb & (gap > 0) & (cf > 1e-4)
    famv = np.array([fam[F.model.iloc[k]] for k in range(len(t))])
    row = dict(rule=rule, B=B, n_paired=int(ok.sum()), n_feasible_free_only=int((ff & ~fb & (gap > 0)).sum()), n_feasible_bundled_only=int((~ff & fb).sum()),
               n_neither=int((~ff & ~fb).sum()), n_already_first=int((gap <= 0).sum()), n_tie_break_only=int(tie.sum()), violations_realised_below_free=int((ok & (cr < cf * (1 - 1e-7))).sum()), label=LABEL)
    if ok.sum() >= 4:
        for nm, c in (("nominal", cn), ("realised", cr)):
            e = cluster_mean_ci(np.log(c[ok] / cf[ok]), [famv[ok]], nboot=NB, seed=94); row.update({f"mean_log_ratio_{nm}": e[0], f"ci_lo_{nm}": e[1], f"ci_hi_{nm}": e[2], f"ratio_{nm}": float(np.exp(e[0]))})
        sh = cluster_mean_ci((cr[ok] > cf[ok] * (1 + 1e-9)).astype(float), [famv[ok]], nboot=NB, seed=95)
        row.update(share_bundled_dearer=sh[0], share_ci_lo=sh[1], share_ci_hi=sh[2], n_clusters=sh[3])
    rows.append(row)
R = pd.DataFrame(rows); order = ["mean", "meanh", "zmean", "median", "min", "plurality", "copeland", "borda"]
R["o"] = R.rule.map(order.index); R = R.sort_values(["B", "o"]).drop(columns="o"); R.to_csv(f"{OUT}/r9b.csv", index=False)
print(R.round(3).drop(columns=["label"]).to_string())
