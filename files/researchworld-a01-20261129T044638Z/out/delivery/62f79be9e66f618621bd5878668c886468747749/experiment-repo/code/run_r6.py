"""R6 data: breadth K (and, for the cheap rules, depth) of every target under every rule on one grid of per-task budgets B (points), own-leader or
common-incumbent (MODE env).  Also the closed-form check of the mean rule: k_cf(B) = fewest tasks whose capped headroom min(B, 1-s_tj) sums
above the total gap D_t = m (max rival mean - target mean).
Usage: run_r6.py BOARD OUTDIR   Writes OUTDIR/r6_<board>[_common].csv  (rule, target, B, K, depth, status, k_cf for the mean).
Targets: ranks 2..30 by the board's official rule (HELM common: ranks 11..30)."""
import sys, os, time, math
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv

board_name, outdir = sys.argv[1], sys.argv[2]
MODE = os.environ.get("MODE", "own")
RULES = os.environ.get("RULES", "mean,zmean,geo,median,min,plural,borda,copeland").split(",")
DEPTH_RULES = set(os.environ.get("DEPTH_RULES", "mean,zmean,geo,median,min").split(","))
BGRID = [0.5, 1, 1.5, 2, 3, 4, 5, 6, 8, 10, 12, 15, 20, 30, 50, math.inf]       # points; inf = free (ceiling 1)
os.makedirs(outdir, exist_ok=True)

if board_name == "helm": Bd = boards.helm()
elif board_name == "olb_sub": Bd = boards.olb_sub()
else:
    Bd = boards.olb(board_name != "olb_raw"); Bd = boards.restrict(Bd, Bd["eligible"])
S = Bd["S"]
if os.environ.get("BGRID") == "bplaus":      # B_plaus of the calibration (all pairs / parent > 30B), in points of this board: OLB normalised directly, other boards via sigma units x mean task sigma
    BP = pd.read_csv("/hutian/repo/results/summary/calibration_bplaus.csv")
    BGRID = []
    for bk in ("all", ">30B"):
        if board_name == "olb_norm": BGRID.append(float(BP[(BP.bucket == bk) & (BP.unit == "points")].p90_base_weighted.iloc[0]))
        else: BGRID.append(float(BP[(BP.bucket == bk) & (BP.unit == "sigma")].p90_base_weighted.iloc[0]) * float(S.std(0, ddof=1).mean() * 100))
    print("B_plaus grid (points):", BGRID, flush=True)
order = np.argsort(-Bd["official"], kind="stable"); targets = order[:30]
INCUMB = order[:10] if board_name == "helm" else order[:30]

def closed_form_mean(Sx, tx, B):
    """independent of invest.py: sort capped headrooms, accumulate until the target's mean exceeds every rival's mean"""
    m = Sx.shape[1]; s = Sx[tx]; riv = np.delete(Sx, tx, axis=0)
    D = m * (riv.mean(1).max() - s.mean())
    if D < 0: return 0, 0
    cap = (1.0 if math.isinf(B) else None)
    head = (1.0 - s) if cap else np.minimum(B / 100.0, 1.0 - s)
    cs = np.cumsum(np.sort(head)[::-1])
    weak = int(np.searchsorted(cs, D - 1e-12, side="left")) + 1       # sum >= D  (a tie would not be first)
    strict = int(np.searchsorted(cs, D + 1e-9, side="right")) + 1      # sum > D + eps
    return (weak if weak <= m else math.inf), (strict if strict <= m else math.inf)

def one(a):
    name, t, B = a
    rule, w = prices.rule_spec(name, S)
    if MODE == "common":
        idx = np.r_[[i for i in INCUMB if i != t], t].astype(int); Sx, tx = S[idx], len(idx) - 1
    else: Sx, tx = S, t
    t0 = time.time()
    u = prices.ceilings(Sx, tx, 100.0 if math.isinf(B) else B)
    k, st = iv.invest(Sx, tx, u, rule, "K", w, 120)
    row = dict(board=board_name, mode=MODE, rule=name, target=Bd["models"][t], target_idx=int(t),
               official_rank=int(np.flatnonzero(order == t)[0]) + 1, B=B, K=k, status=st, depth=np.nan)
    if name in DEPTH_RULES and math.isfinite(k):
        d, _ = iv.invest(Sx, tx, u, rule, "B", w, 120); row["depth"] = 100 * d
    if name == "mean": row["k_cf_weak"], row["k_cf_strict"] = closed_form_mean(Sx, tx, B)
    row["secs"] = time.time() - t0
    return row

if __name__ == "__main__":
    tg = [t for t in targets if not (MODE == "common" and board_name == "helm" and t in INCUMB)]
    jobs = [(r, int(t), B) for r in RULES for B in BGRID for t in tg]
    print(board_name, MODE, len(jobs), "jobs", flush=True)
    with Pool(int(os.environ.get("NPROC", 2))) as p:
        rows = p.map(one, jobs, chunksize=1)
    pd.DataFrame(rows).to_csv(f"{outdir}/r6_{board_name}{'' if MODE == 'own' else '_common'}.csv", index=False)
    print("done")
