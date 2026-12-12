"""R5: do the rule comparisons survive a change of investment unit?  Per target (top-30, ranks 2..30) and rule, the free depth and the minimum
per-task cap B* in four units:
  points      cost = score points (delta_j in 0-100), cap B points                 (the default unit of E1)
  sigma       cost = delta_j / sigma_j, cap B sigma-units (sigma_j = sd of task j over the board)
  headroom    cost = delta_j / (1 - s_tj), cap B = fraction of the target's headroom
  points_g2   cost = (delta_j in points)^2  (convex: each further point is dearer), cap in points
Usage: run_r5.py BOARD OUTDIR [rules]."""
import sys, os, time, math
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv

board_name, outdir = sys.argv[1], sys.argv[2]
RULES = sys.argv[3:] or ["mean", "zmean", "median", "min", "plural", "borda", "copeland"]
os.makedirs(outdir, exist_ok=True)
if board_name == "helm": Bd = boards.helm()
elif board_name == "olb_sub": Bd = boards.olb_sub()
else: Bd = boards.olb(True); Bd = boards.restrict(Bd, Bd["eligible"])
S = Bd["S"]; n, m = S.shape; order = np.argsort(-Bd["official"], kind="stable"); targets = order[1:30]
SIG = S.std(0, ddof=1)

def scale(unit, t):
    if unit in ("points", "points_g2"): return np.full(m, 0.01)
    if unit == "sigma": return SIG.copy()
    if unit == "headroom": return np.maximum(1.0 - S[t], 1e-6)

def one(a):
    name, t, unit = a
    t0 = time.time(); rule, w = prices.rule_spec(name, S)
    sc = scale(unit, t); g = 2 if unit.endswith("g2") else 1
    cfg = (1.0 / sc, g)
    u1 = np.minimum(1.0, S[t] + 1.0)
    d, st = iv.invest(S, t, u1, rule, "B", w, 120, cost_cfg=cfg)
    def feas(B): return math.isfinite(iv.invest(S, t, np.minimum(1.0, S[t] + B * sc), rule, "K", w, 120)[0])
    hi = 1.0 / sc.min() if unit != "headroom" else 1.0
    Bs = math.inf
    if feas(hi):
        lo = 0.0
        if iv.is_first(S, t, rule, w): Bs = 0.0
        else:
            for _ in range(40):
                mid = 0.5 * (lo + hi)
                if feas(mid): hi = mid
                else: lo = mid
            Bs = hi
    return dict(board=board_name, rule=name, unit=unit, target=Bd["models"][t], target_idx=int(t), official_rank=int(np.flatnonzero(order == t)[0]) + 1,
                depth=d, status=st, Bstar=Bs, secs=time.time() - t0)

if __name__ == "__main__":
    jobs = [(r, int(t), u) for r in RULES for u in ("points", "sigma", "headroom", "points_g2") for t in targets]
    print(board_name, len(jobs), "jobs", flush=True)
    with Pool(int(os.environ.get("NPROC", 2))) as p: rows = p.map(one, jobs, chunksize=1)
    pd.DataFrame(rows).to_csv(f"{outdir}/r5_{board_name}.csv", index=False); print("done")
