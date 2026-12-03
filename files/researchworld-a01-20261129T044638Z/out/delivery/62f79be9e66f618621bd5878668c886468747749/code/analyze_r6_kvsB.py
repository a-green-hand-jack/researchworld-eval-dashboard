"""R6 follow-up: does a count rule's breadth depend on the cap B?  Usage: analyze_r6_kvsB.py R6DIR OUTDIR   (R6DIR/**/r6_*.csv grid; R6DIR_bplaus/**/r6_*.csv has all rules at the two B_plaus budgets)
r6d_K_vs_B_by_rule.csv: per board x mode x rule, share of targets whose K takes more than one finite value over the B grid (change beyond feasibility), and the ratio of K at the first feasible B to K at free caps (B=inf).
r6e_count_vs_mean_at_Bplaus.csv: per board x mode x count rule x bucket, the share of targets where the count rule needs strictly fewer tasks than the mean *at B_plaus* (K_count(B_plaus) < K_mean(B_plaus); an infeasible mean loses to a feasible count rule),
next to the share with B_x > B_plaus of r6c_Bx_vs_Bplaus.csv (which compares the mean's K(B) with the free-cap K of the count rule) and the share of targets where K_count(B_plaus) exceeds K_count(free)."""
import sys, os, glob
import numpy as np, pandas as pd
from stats_utils import cluster_boot, family_of

r6dir, outdir = sys.argv[1:3]; os.makedirs(outdir, exist_ok=True)
rd = lambda pat: pd.concat([pd.read_csv(f) for f in sorted(glob.glob(pat, recursive=True))], ignore_index=True)
D = rd(f"{r6dir}/**/r6_*.csv"); D = D[D.official_rank > 1].copy()
rows = []
for (b, mode, rule), g in D.groupby(["board", "mode", "rule"]):
    W = g.pivot_table(index="target", columns="B", values="K", aggfunc="first"); fin = W.where(np.isfinite(W))
    feas = fin.notna().any(axis=1); Wf = fin[feas]
    varies = (Wf.max(axis=1) > Wf.min(axis=1)); first = Wf.apply(lambda r: r.dropna().iloc[0], axis=1); free = Wf[np.inf]
    ratio = (first / free)[free > 0]
    rows.append(dict(board=b, mode=mode, rule=rule, n_targets=len(W), n_feasible_somewhere=int(feas.sum()), share_K_varies_with_B=float(varies.mean()),
                     ratio_firstfeasible_over_free_median=float(ratio.median()), ratio_q90=float(ratio.quantile(.9)), ratio_max=float(ratio.max()),
                     share_ratio_gt_1_5=float((ratio > 1.5).mean()), median_K_free=float(free.median())))
V = pd.DataFrame(rows); V.to_csv(f"{outdir}/r6d_K_vs_B_by_rule.csv", index=False)
Q = rd(f"{r6dir}_bplaus/**/r6_*.csv"); Q = Q[Q.official_rank > 1].copy(); Q["family"] = [family_of(b, t) for b, t in zip(Q.board, Q.target)]
X = pd.read_csv(f"{outdir}/r6c_Bx_vs_Bplaus.csv"); rows = []
for (b, mode), g in Q.groupby(["board", "mode"]):
    for bk, Bv in zip(["all", ">30B"], sorted(g.B.unique())):
        K = g[g.B == Bv].pivot_table(index=["target", "family"], columns="rule", values="K", aggfunc="first")
        Kf = D[(D.board == b) & (D["mode"] == mode) & (D.B == np.inf)].pivot_table(index="target", columns="rule", values="K", aggfunc="first")
        for r in ["median", "min", "plural", "copeland"]:
            kc, km = K[r], K["mean"]; kfree = Kf[r].reindex(K.index.get_level_values(0)).values
            fewer = ((kc < km) | (np.isfinite(kc) & ~np.isfinite(km))).astype(float)
            e, lo, hi = cluster_boot(fewer.values, K.index.get_level_values(1).values, np.mean, B=1000)
            x = X[(X.board == b) & (X["mode"] == mode) & (X.count_rule == r) & (X.bucket == bk)]
            rows.append(dict(board=b, mode=mode, count_rule=r, bucket=bk, B_plaus_points=Bv, n_targets=len(K), share_count_fewer_at_Bplaus=e, ci_lo=lo, ci_hi=hi,
                             share_count_feasible_at_Bplaus=float(np.isfinite(kc).mean()), share_mean_feasible_at_Bplaus=float(np.isfinite(km).mean()),
                             share_Kcount_at_Bplaus_gt_free=float((kc.values > kfree).mean()), share_Bx_gt_Bplaus_freeK=float(x.share_Bx_gt_Bplaus.iloc[0]) if len(x) else np.nan))
O = pd.DataFrame(rows); O.to_csv(f"{outdir}/r6e_count_vs_mean_at_Bplaus.csv", index=False)
pd.set_option("display.width", 250); print(V.round(2).to_string()); print(O.round(2).to_string())

# crossover B_x with the free-cap K of the count rule (exact, r6_Bx_per_target.Bx) vs with K_count(B) on the grid (Bx_grid: smallest grid B where both are feasible and K_mean(B) <= K_count(B))
T = pd.read_csv(f"{outdir}/r6_Bx_per_target.csv"); T["B0"] = T.Bx / T.Bx_over_B0; T["B0"] = T.groupby(["board", "mode"]).B0.transform(lambda x: x.replace(np.inf, np.nan).dropna().iloc[0])
T["Bxg_over_B0"] = T.Bx_grid / T.B0; rows = []
for (b, mode, r), g in T.groupby(["board", "mode", "count_rule"]):
    rows.append(dict(board=b, mode=mode, count_rule=r, n_targets=len(g), share_Bx_exact_never=float(np.isinf(g.Bx).mean()), median_Bx_over_B0_exact_freeK=float(g.Bx_over_B0.replace(np.inf, np.nan).median()),
                     share_Bx_grid_none=float(g.Bx_grid.isna().mean()), median_Bx_over_B0_grid_Kc_of_B=float(g.Bxg_over_B0.median()),
                     share_Bx_grid_gt_B0=float((g.Bx_grid > g.B0).mean())))
pd.DataFrame(rows).to_csv(f"{outdir}/r6f_Bx_freeK_vs_grid.csv", index=False); print(pd.DataFrame(rows).round(2).to_string())
