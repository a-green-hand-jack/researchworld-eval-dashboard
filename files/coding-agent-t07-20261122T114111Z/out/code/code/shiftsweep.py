"""Shift sweep: targets = top 10%, top 50% or bottom 25% of models by accuracy (sources: random 80% of the rest).
Monkey-patches bp.make_split (scheme name 'top' is reused internally); all estimators as in the main grid."""
import os, sys, time
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "/work/code")
import numpy as np, pandas as pd, multiprocessing as mp
import bp, run_grid
OUT = "/work/results/shift"
VARS = {"top10": ("top", 0.10), "top50": ("top", 0.50), "bottom25": ("bottom", 0.25)}

def make_split_q(Y, names, split_idx, bid, side, q, tag):
    M = Y.shape[0]
    rng = np.random.default_rng(np.random.SeedSequence([bid, 3, split_idx, 7, sum(map(ord, tag))]))
    nt = int(round(q * M))
    order = np.argsort(-Y.mean(1), kind="stable")
    if side == "bottom": order = order[::-1]
    tgt = np.sort(order[:nt]); rest = order[nt:]
    src = np.sort(rng.choice(rest, size=int(round(0.8 * len(rest))), replace=False))
    return src, tgt

def job(a):
    bench, tag, sp = a
    fn = f"{OUT}/raw/{bench}_{tag}_{sp}.csv.gz"
    if os.path.exists(fn): return fn
    side, q = VARS[tag]
    run_grid.make_split = lambda Y, names, scheme, split_idx, bid: make_split_q(Y, names, split_idx, bid, side, q, tag)
    df, info = run_grid.run_split(bench, "top", sp, dict(bp.CFG), 5)
    df["scheme"] = tag; df["rev"] = run_grid.code_rev()
    df.to_csv(fn + ".tmp", index=False, compression="gzip"); os.replace(fn + ".tmp", fn)
    return fn

if __name__ == "__main__":
    os.makedirs(OUT + "/raw", exist_ok=True)
    big = {"mmlu_pro": 0, "bbh": 1, "openllm_math": 2, "gpqa": 3}
    jobs = sorted([(b, t, sp) for b in bp.BENCHES for t in VARS for sp in range(10)], key=lambda j: big.get(j[0], 9))
    t0 = time.time()
    with mp.Pool(4) as p:
        for k, f in enumerate(p.imap_unordered(job, jobs)):
            if k % 20 == 0: print(k, len(jobs), time.time() - t0, flush=True)
