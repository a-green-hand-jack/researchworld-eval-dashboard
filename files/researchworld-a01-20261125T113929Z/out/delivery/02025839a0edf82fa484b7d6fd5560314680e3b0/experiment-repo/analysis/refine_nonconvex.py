"""Tighten the non-convex rows (p=2 power mean; logit-space means) with the budget-grid dynamic programme.
The Lagrangian hull solver gives a feasible upper bound and a dual lower bound; their gap can be large when the problem
is not convex. The DP solves the same separable problem on a (task x value) grid with the cost rounded up (feasible upper
bound) and down (lower bound of the grid problem). A row keeps the cheaper of the two verified solutions.
Usage: refine_nonconvex.py <tag> <board> [shard-of-files k N] ; rewrites parquet and pkl in place (.orig kept).
New columns: cost_grid_lo (DP lower bound of the grid problem), refined (True if the DP solution replaced the hull one)."""
import glob, os, pickle, shutil, sys, time
import numpy as np, pandas as pd
from common import *
from src import solvers as V
from src.arena import breadth, Arena

tag, only = sys.argv[1], sys.argv[2]
k, N = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 1)
GAP = 1e-3
files = sorted(glob.glob(f"{ROOT}/results/raw/{tag}_{only}_s*.parquet"))[k::N]
for f in files:
    d = pd.read_parquet(f)
    if "refined" not in d.columns:
        d["refined"] = False
        d["cost_grid_lo"] = np.nan
    else:
        d["refined"] = d.refined.astype(bool)
    sel = d.index[np.isfinite(d.cost) & (d.mip_gap > GAP) & d.rule.isin(["pm2", "mean", "official"]) &
                  ((d.rule == "pm2") | (d.space == "logit")) & ~d.refined]
    if len(sel) == 0:
        continue
    pk = f.replace(".parquet", ".pkl")
    dl = pickle.load(open(pk, "rb")) if os.path.exists(pk) else {}
    shutil.copy(f, f + ".orig")
    if os.path.exists(pk):
        shutil.copy(pk, pk + ".orig")
    key = BOARD_KEY[d.board.iloc[0]]
    gcap = None
    if (d.ceiling == "c").any():  # ceiling (c): per-target cap from the plausibility scale, as in run_arena.py
        from src import plausibility as P
        bd = board(key)
        gcap = P.gain_quantile(P.gains(bd, P.gain_pairs(bd)))
    t0 = time.time(); nrep = 0
    for n_done, i in enumerate(sel):
        r = d.loc[i]
        ar = arena(key, topN=int(r.topN), sigma_def=r.sigma_def, ceiling=r.ceiling) if gcap is None else \
            Arena(bd, topN=int(r.topN), sigma_def=r.sigma_def, ceiling=r.ceiling, gcap=gcap)
        inst = ar.inst(int(r.target), float(r.gamma), r.space, int(r.r))
        rule = ar.rules[r.rule]
        p = rule[1] if rule[0] == "pm" else 1.0
        res = V.solve_separable_dp(inst, p, rule=rule)
        d.loc[i, "cost_grid_lo"] = res.get("cost_lo", np.nan)
        if res["feasible"] and res["cost"] < r.cost:
            ok, rk = V.verify(inst, rule, res)
            if ok:
                delta = res["x"] - inst.s
                dd = V.phi(res["x"], "logit") - inst.ph_s if r.space == "logit" else delta
                tch, neff, k80 = breadth(dd, inst.sigma, r.gamma)
                lo = r.cost_lo
                d.loc[i, ["cost", "rank_after", "sum_delta", "max_delta", "touched", "n_eff", "k80", "refined"]] = [
                    res["cost"], rk, float(delta.sum()), float(delta.max()), tch, neff, k80, True]
                d.loc[i, "mip_gap"] = (res["cost"] - lo) / max(lo, 1e-12)
                kk = (int(r.target), r.rule, float(r.gamma), r.space, int(r.r))
                if kk in dl:
                    dl[kk] = delta.astype(np.float32)
                nrep += 1
        if n_done % 50 == 0:
            print(f"{os.path.basename(f)} {n_done}/{len(sel)} replaced {nrep} {time.time()-t0:.0f}s", flush=True)
    d.to_parquet(f)
    if dl:
        pickle.dump(dl, open(pk, "wb"))
    print(os.path.basename(f), "rows", len(sel), "replaced", nrep, f"{time.time()-t0:.0f}s", flush=True)
