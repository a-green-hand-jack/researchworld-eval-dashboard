"""Hyper-parameter tuning on dev splits (rand scheme, split ids 100-102, disjoint from eval split ids 0-19)."""
import os, sys, itertools, time, json
os.environ["OMP_NUM_THREADS"]="1"
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd, multiprocessing as mp
import bp, run_grid

GRID = list(itertools.product([1, 2, 3, 5], [0.5]))  # d, lam_a  (lam_t looped inside)
LAMT = [0.1, 0.5, 2.0]
MIX = [0, 0.25, 0.5, 0.75, 1]
def job(a):
    bench, sp, d, lam_a = a
    fn = f"/work/results/dev/{bench}_{sp}_{d}_{lam_a}.csv.gz"
    if os.path.exists(fn): return fn
    cfg = dict(bp.CFG); cfg.update(d=d, lam_a=lam_a)
    df, info = run_grid.run_split(bench, "rand", sp, cfg, 3, mix_grid=MIX, light=True, lam_ts=LAMT)
    df["d"], df["lam_a"] = d, lam_a
    df = df[df.method.isin(["random-mean","random-irt","anchor-irt","anchor-wmean","random-cvdiff","random-cvreg"]+[f"anchor-mix{l:g}" for l in MIX])]
    df.to_csv(fn, index=False, compression="gzip"); return fn
if __name__ == "__main__":
    jobs = [(b, sp, *g) for b in bp.BENCHES for sp in (100, 101) for g in GRID]
    big = {"mmlu_pro": 0, "bbh": 1, "openllm_math": 2, "gpqa": 3}
    jobs.sort(key=lambda j: big.get(j[0], 9))
    t0 = time.time()
    with mp.Pool(4) as p:
        for k, f in enumerate(p.imap_unordered(job, jobs)):
            if k % 50 == 0: print(k, len(jobs), time.time() - t0, flush=True)
