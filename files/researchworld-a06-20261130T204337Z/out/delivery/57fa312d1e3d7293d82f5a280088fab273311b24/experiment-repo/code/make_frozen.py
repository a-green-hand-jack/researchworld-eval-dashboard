"""Fit the pre-registered choices on the development design set (PROTOCOL v2.5) and write results/frozen.json.
usage: make_frozen.py DEV_DIR OUT_JSON [B400_METHODS_CSV]      (DEV_DIR holds gap.csv methods.csv reserve.csv of the dev22 replay)
Rules (PROTOCOL.md, 'Choice criteria on dev22'):
  K_eff variant per search = smaller RMSE of (G_pred - G_mean) over all (n, K, pool) cells of the gap replay
  B and m-out-of-n size kept unless the corrected coverage of the bootstrap method (R3, R3m) is off 0.95 by more than
    its Monte-Carlo half-width, then the next value of {100, 200, 400}
  hybrid weight = share of the budget given to the reserve with the smallest RMSE at the operating point
    (n + m = 100, K = 20, random search, random pools), separately for Hyb and HybCF
"""
import sys, json, numpy as np, pandas as pd

DEV, OUT = sys.argv[1], sys.argv[2]
B400 = sys.argv[3] if len(sys.argv) > 3 else None
gap = pd.read_csv(f"{DEV}/gap.csv")
res = pd.read_csv(f"{DEV}/reserve.csv")
met = pd.read_csv(f"{DEV}/methods.csv")
out = {"design_set": "dev22", "n_rep_dev": int(gap.n_rep.iloc[0])}

# K_eff variant
ke = {}
for s, g in gap.groupby("search"):
    r = {c: float(np.sqrt(np.mean((g[c] - g.G_mean) ** 2))) for c in ("G_pred", "G_pred_pr", "G_triv", "G_triv_shr")}
    r["n_cells"] = int(len(g))
    r["chosen"] = "count" if r["G_pred"] <= r["G_pred_pr"] else "participation_ratio"
    ke[s] = r
out["keff"] = ke

# bootstrap size and m-out-of-n size
boot = {}
for m in ("R3", "R3m"):
    d = met[met.method == m]
    nrep = float(d.R.iloc[0])
    cell = d.cover.values
    hw_pool = 1.959964 * np.sqrt(0.95 * 0.05 / (nrep * len(d)))      # half-width of the pooled mean over independent cells
    hw_cell = 1.959964 * np.sqrt(0.95 * 0.05 / nrep)                 # half-width of one cell
    boot[m] = dict(cells=int(len(d)), mean_cover=float(cell.mean()), mc_halfwidth_pooled=float(hw_pool),
                   mc_halfwidth_cell=float(hw_cell), share_cells_outside_cell_halfwidth=float(np.mean(np.abs(cell - 0.95) > hw_cell)),
                   off_by_more_than_pooled_halfwidth=bool(abs(cell.mean() - 0.95) > hw_pool),
                   off_by_more_than_cell_halfwidth=bool(abs(cell.mean() - 0.95) > hw_cell))
out["bootstrap_check"] = boot
# paired check at B = 400 (same pools, K = 20, N = 100, random search, 300 reps): does a larger B move the corrected coverage?
b_chosen = 200
if B400:
    b4 = pd.read_csv(B400)
    key = ["method", "pool", "N", "search", "n_search"]
    a = met[(met.K == 20) & (met.N == 100) & (met.search == "random")]
    mm = a.merge(b4, on=key, suffixes=("_200", "_400"))
    chk = {}
    for m in ("R3", "R3m", "R4cf", "HybCF"):
        x = mm[mm.method == m]
        chk[m] = {c: float(x[c].mean()) for c in ("cover_200", "cover_400", "rmse_200", "rmse_400")}
    out["bootstrap_B400_check"] = dict(rows=int(len(mm)), methods=chk)
    # coverage of R3 pooled is below 0.95 by more than the pooled half-width: the rule asks for the next B; it is taken
    # only if B = 400 brings the coverage towards 0.95; otherwise B is not the cause and 200 stays
    moved = chk["R3"]["cover_400"] - chk["R3"]["cover_200"]
    if boot["R3"]["off_by_more_than_pooled_halfwidth"] and moved > 0:
        b_chosen = 400
out["B"] = b_chosen
out["m_out_of_n"] = "max(10, ceil(n^(2/3)))" + ("" if not boot["R3m"]["off_by_more_than_pooled_halfwidth"] else "  (off: next size to be fitted)")

# hybrid weight
op = res[(res.K == 20) & (res.N == 100) & (res.search == "random") & (res.regime == "random")]
hw = {}
for m in ("Hyb", "HybCF"):
    t = op[op.method == m].groupby("frac").rmse.mean()
    hw[m] = dict(rmse_by_share={f"{k:.1f}": float(v) for k, v in t.items()}, chosen=float(t.idxmin()))
out["hybrid"] = hw
g = gap[(gap.K == 20) & (gap.n == 100) & (gap.regime == "random")]
out["dev22_operating_point_gap"] = {s_: dict(G_mean=float(d.G_mean.mean()), G_pred=float(d.G_pred.mean()), G_triv=float(d.G_triv.mean()), pools=int(len(d)))
                                    for s_, d in g.groupby("search")}
out["dev22_sigma_theta_pools_median"] = float(gap.sigma_theta.median())
out["operating_point"] = dict(n=100, K=20, search="random", split="confirm")
json.dump(out, open(OUT, "w"), indent=1)
print(json.dumps(out, indent=1))
