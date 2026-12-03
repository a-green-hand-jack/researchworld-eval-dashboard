"""Calibrated per-task caps (OLB normalised board): task j may be raised by at most c * p90_j, where p90_j is the 90th percentile of the observed
gains of fine-tune/base pairs on task j (calibration_gains.csv) in the parent-size bucket; c in {0.5, 1, 2}.  K and depth of every rule, own/common.
Usage: run_calcap.py OUTDIR"""
import sys, os, math, time
import numpy as np, pandas as pd
from multiprocessing import Pool
import boards, prices, invest as iv

outdir = sys.argv[1]; os.makedirs(outdir, exist_ok=True)
RULES = ["mean", "zmean", "geo", "median", "min", "plural", "borda", "copeland"]
Bd = boards.olb(True); Bd = boards.restrict(Bd, Bd["eligible"]); S = Bd["S"]
order = np.argsort(-Bd["official"], kind="stable"); targets = order[:30]; INC = order[:30]
G = pd.read_csv("/hutian/repo/results/calibration_gains.csv")
CAPS = {(bk, c): np.maximum(G[G.bucket == bk].set_index("task").loc[Bd["tasks"], "p90"].values, 0.0) * c for bk in ("all", ">30B") for c in (0.5, 1.0, 2.0)}

def one(a):
    rule_name, t, mode, bk, c = a
    rule, w = prices.rule_spec(rule_name, S); cap = CAPS[(bk, c)]
    if mode == "common": idx = np.r_[[i for i in INC if i != t], t].astype(int); Sx, tx = S[idx], len(idx) - 1
    else: Sx, tx = S, t
    u = prices.ceilings(Sx, tx, cap)
    t0 = time.time(); k, st = iv.invest(Sx, tx, u, rule, "K", w, 120)
    d = np.nan
    if math.isfinite(k): d = 100 * iv.invest(Sx, tx, u, rule, "B", w, 120)[0]
    return dict(board="olb_norm", mode=mode, rule=rule_name, target=Bd["models"][t], official_rank=int(np.flatnonzero(order == t)[0]) + 1,
                bucket=bk, cap_mult=c, cap_total=float(cap.sum()), K=k, depth=d, status=st, secs=time.time() - t0)

if __name__ == "__main__":
    jobs = [(r, int(t), m, bk, c) for m in ("own", "common") for bk, c in CAPS for r in RULES for t in targets]
    print(len(jobs), "jobs", flush=True)
    with Pool(int(os.environ.get("NPROC", 2))) as p: rows = p.map(one, jobs, chunksize=2)
    pd.DataFrame(rows).to_csv(f"{outdir}/calcap_olb_norm.csv", index=False); print("done")
